import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import prance

from doc2mcp.ir import APISpec, AuthType, Endpoint, Param, ParamLocation


def parse(source: str) -> APISpec:
    """Parse OpenAPI/Swagger spec from file path or URL."""
    parser = prance.ResolvingParser(source, lazy=True, strict=False)
    parser.parse()
    spec = parser.specification
    return _build_spec(spec)


def _build_spec(spec: dict[str, Any]) -> APISpec:
    info = spec.get("info", {})
    base_url = _extract_base_url(spec)
    auth = _detect_auth(spec)

    endpoints = []
    for path, path_item in spec.get("paths", {}).items():
        for method, operation in path_item.items():
            if method not in ("get", "post", "put", "patch", "delete", "head"):
                continue
            if not isinstance(operation, dict):
                continue
            endpoint = _build_endpoint(path, method.upper(), operation, base_url, auth)
            endpoints.append(endpoint)

    return APISpec(
        title=info.get("title", "API"),
        description=info.get("description", ""),
        version=info.get("version", "1.0.0"),
        base_url=base_url,
        auth=auth,
        endpoints=endpoints,
    )


def _extract_base_url(spec: dict[str, Any]) -> str:
    # OpenAPI 3.x
    servers = spec.get("servers", [])
    if servers:
        return servers[0].get("url", "").rstrip("/")
    # Swagger 2.0
    host = spec.get("host", "")
    if host:
        scheme = (spec.get("schemes") or ["https"])[0]
        base_path = spec.get("basePath", "")
        return f"{scheme}://{host}{base_path}".rstrip("/")
    return ""


def _detect_auth(spec: dict[str, Any]) -> AuthType:
    # OpenAPI 3.x
    components = spec.get("components", {})
    security_schemes = components.get("securitySchemes", {})
    # Swagger 2.0
    if not security_schemes:
        security_schemes = spec.get("securityDefinitions", {})

    for scheme in security_schemes.values():
        scheme_type = scheme.get("type", "").lower()
        scheme_name = scheme.get("scheme", "").lower()
        if scheme_type == "http" and scheme_name == "bearer":
            return AuthType.bearer
        if scheme_type == "http" and scheme_name == "basic":
            return AuthType.basic
        if scheme_type in ("apikey", "api_key"):
            return AuthType.api_key
        if scheme_type == "oauth2":
            return AuthType.bearer

    return AuthType.none


def _build_endpoint(
    path: str,
    method: str,
    operation: dict[str, Any],
    base_url: str,
    default_auth: AuthType,
) -> Endpoint:
    op_id = operation.get("operationId", "")
    name = _to_snake_case(op_id) if op_id else _path_to_name(method, path)
    description = operation.get("summary") or operation.get("description") or ""

    params: list[Param] = []

    for p in operation.get("parameters", []):
        location_str = p.get("in", "query")
        try:
            location = ParamLocation(location_str)
        except ValueError:
            location = ParamLocation.query

        schema = p.get("schema", {})
        params.append(
            Param(
                name=p.get("name", ""),
                location=location,
                required=p.get("required", location == ParamLocation.path),
                description=p.get("description", ""),
                type=_resolve_type(schema),
                schema=schema,
            )
        )

    # requestBody → body param
    request_body = operation.get("requestBody", {})
    if request_body:
        content = request_body.get("content", {})
        body_schema = {}
        for mime, media in content.items():
            body_schema = media.get("schema", {})
            break
        params.append(
            Param(
                name="body",
                location=ParamLocation.body,
                required=request_body.get("required", False),
                description=request_body.get("description", "Request body"),
                type="object",
                schema=body_schema,
            )
        )

    return Endpoint(
        name=name,
        method=method,
        path=path,
        description=description,
        params=params,
        auth=default_auth,
        base_url=base_url,
    )


def _resolve_type(schema: dict[str, Any]) -> str:
    t = schema.get("type", "string")
    fmt = schema.get("format", "")
    if t == "integer" or t == "number":
        return "number"
    if t == "boolean":
        return "boolean"
    if t == "array":
        return "array"
    if t == "object":
        return "object"
    return "string"


def _to_snake_case(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", name)
    name = re.sub(r"[-\s/]+", "_", name)
    name = re.sub(r"[^a-zA-Z0-9_]", "", name)
    return name.lower()


def _path_to_name(method: str, path: str) -> str:
    parts = [p for p in path.split("/") if p and not p.startswith("{")]
    slug = "_".join(parts) if parts else "root"
    return f"{method.lower()}_{slug}"
