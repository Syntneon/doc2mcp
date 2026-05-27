from __future__ import annotations

import json
import os
import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from openai import OpenAI

from doc2mcp.ir import APISpec, AuthType, Endpoint, Param, ParamLocation

MAX_CHUNK_CHARS = 12_000

EXTRACT_PROMPT = """\
You are an API documentation parser. Extract all HTTP API endpoints from the text below.

Return ONLY valid JSON in this exact format — no markdown, no explanation:
{
  "title": "API name",
  "description": "short description",
  "version": "1.0.0",
  "base_url": "https://api.example.com",
  "auth": "none|bearer|api_key|basic",
  "endpoints": [
    {
      "name": "snake_case_tool_name",
      "method": "GET|POST|PUT|PATCH|DELETE",
      "path": "/path/{param}",
      "description": "what this endpoint does",
      "params": [
        {
          "name": "param_name",
          "location": "query|path|header|body",
          "required": true,
          "description": "what this param does",
          "type": "string|number|boolean|object|array"
        }
      ]
    }
  ]
}

Rules:
- name must be snake_case, unique, descriptive
- Only include real API endpoints (HTTP methods + paths)
- Skip navigation, examples that are not endpoints
- If base_url not found, use empty string

API DOCUMENTATION:
"""


def parse(source: str, api_key: str | None = None) -> APISpec:
    """Parse API docs from a URL or HTML string using DeepSeek."""
    key = api_key or os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        raise ValueError(
            "DeepSeek API key required. Set DEEPSEEK_API_KEY env var or use --llm-key."
        )

    client = OpenAI(
        api_key=key,
        base_url="https://api.deepseek.com",
    )

    text = _fetch_and_clean(source)
    chunks = _split_chunks(text)

    all_endpoints: list[Endpoint] = []
    meta: dict = {}

    for i, chunk in enumerate(chunks):
        raw = _call_llm(client, chunk)
        data = _safe_parse_json(raw)
        if not data:
            continue
        if not meta:
            meta = data
        eps = _build_endpoints(data.get("endpoints", []), data.get("base_url", ""), _detect_auth(data.get("auth", "none")))
        all_endpoints.extend(eps)

    # deduplicate by name
    seen: set[str] = set()
    unique: list[Endpoint] = []
    for ep in all_endpoints:
        if ep.name not in seen:
            seen.add(ep.name)
            unique.append(ep)

    auth = _detect_auth(meta.get("auth", "none"))
    return APISpec(
        title=meta.get("title", _title_from_url(source)),
        description=meta.get("description", ""),
        version=meta.get("version", "1.0.0"),
        base_url=meta.get("base_url", ""),
        auth=auth,
        endpoints=unique,
    )


def _fetch_and_clean(source: str) -> str:
    if source.startswith("http://") or source.startswith("https://"):
        headers = {"User-Agent": "Mozilla/5.0 (doc2mcp bot)"}
        resp = httpx.get(source, headers=headers, follow_redirects=True, timeout=20)
        resp.raise_for_status()
        html = resp.text
    else:
        html = source

    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "meta", "link"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _split_chunks(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]

    chunks = []
    while text:
        chunk = text[:MAX_CHUNK_CHARS]
        # split on paragraph boundary if possible
        boundary = chunk.rfind("\n\n")
        if boundary > MAX_CHUNK_CHARS // 2:
            chunk = text[:boundary]
        chunks.append(chunk)
        text = text[len(chunk):]
    return chunks


def _call_llm(client: OpenAI, text: str) -> str:
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "user", "content": EXTRACT_PROMPT + text},
        ],
        temperature=0,
        max_tokens=4096,
    )
    return response.choices[0].message.content or ""


def _safe_parse_json(raw: str) -> dict | None:
    raw = raw.strip()
    # strip markdown code fences if present
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # try to find JSON object in the response
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    return None


def _build_endpoints(raw: list[dict], base_url: str, auth: AuthType) -> list[Endpoint]:
    endpoints = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        params = [
            Param(
                name=p.get("name", ""),
                location=_parse_location(p.get("location", "query")),
                required=bool(p.get("required", False)),
                description=p.get("description", ""),
                type=p.get("type", "string"),
            )
            for p in item.get("params", [])
            if isinstance(p, dict) and p.get("name")
        ]
        endpoints.append(
            Endpoint(
                name=_to_snake_case(item.get("name", "unknown")),
                method=item.get("method", "GET").upper(),
                path=item.get("path", "/"),
                description=item.get("description", ""),
                params=params,
                auth=auth,
                base_url=base_url,
            )
        )
    return endpoints


def _detect_auth(value: str) -> AuthType:
    mapping = {
        "bearer": AuthType.bearer,
        "api_key": AuthType.api_key,
        "apikey": AuthType.api_key,
        "basic": AuthType.basic,
    }
    return mapping.get(value.lower().replace("-", "_"), AuthType.none)


def _parse_location(value: str) -> ParamLocation:
    try:
        return ParamLocation(value.lower())
    except ValueError:
        return ParamLocation.query


def _to_snake_case(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", name)
    name = re.sub(r"[-\s/]+", "_", name)
    name = re.sub(r"[^a-zA-Z0-9_]", "", name)
    return name.lower()


def _title_from_url(source: str) -> str:
    try:
        return urlparse(source).netloc or "API"
    except Exception:
        return "API"
