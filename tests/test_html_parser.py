import json
from unittest.mock import MagicMock, patch

import pytest

from doc2mcp.ir import AuthType, ParamLocation
from doc2mcp.parsers import html as html_parser


MOCK_RESPONSE = {
    "title": "Mock API",
    "description": "A mocked API",
    "version": "1.0.0",
    "base_url": "https://api.mock.com",
    "auth": "bearer",
    "endpoints": [
        {
            "name": "list_items",
            "method": "GET",
            "path": "/items",
            "description": "List all items",
            "params": [
                {"name": "page", "location": "query", "required": False, "description": "Page", "type": "number"}
            ],
        },
        {
            "name": "create_item",
            "method": "POST",
            "path": "/items",
            "description": "Create an item",
            "params": [
                {"name": "body", "location": "body", "required": True, "description": "Item data", "type": "object"}
            ],
        },
        {
            "name": "get_item",
            "method": "GET",
            "path": "/items/{id}",
            "description": "Get item by ID",
            "params": [
                {"name": "id", "location": "path", "required": True, "description": "Item ID", "type": "string"}
            ],
        },
    ],
}

SAMPLE_HTML = """
<html>
<head><title>Mock API Docs</title></head>
<body>
  <nav>Navigation</nav>
  <h1>Mock API</h1>
  <p>Base URL: https://api.mock.com</p>
  <h2>GET /items — List all items</h2>
  <h2>POST /items — Create an item</h2>
  <h2>GET /items/{id} — Get item by ID</h2>
  <footer>Footer</footer>
</body>
</html>
"""


def make_mock_client(response_json: dict):
    """Create a mocked OpenAI client that returns response_json."""
    mock_message = MagicMock()
    mock_message.content = json.dumps(response_json)
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_completion
    return mock_client


class TestHtmlParser:
    def _parse(self, html=SAMPLE_HTML, response=MOCK_RESPONSE):
        with patch("doc2mcp.parsers.html.OpenAI") as MockOpenAI, \
             patch("doc2mcp.parsers.html.httpx.get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.text = html
            mock_resp.raise_for_status = MagicMock()
            mock_get.return_value = mock_resp
            MockOpenAI.return_value = make_mock_client(response)
            return html_parser.parse("https://api.mock.com/docs", api_key="test-key")

    def test_title(self):
        spec = self._parse()
        assert spec.title == "Mock API"

    def test_base_url(self):
        spec = self._parse()
        assert spec.base_url == "https://api.mock.com"

    def test_auth_bearer(self):
        spec = self._parse()
        assert spec.auth == AuthType.bearer

    def test_endpoint_count(self):
        spec = self._parse()
        assert len(spec.endpoints) == 3

    def test_endpoint_names(self):
        spec = self._parse()
        names = {ep.name for ep in spec.endpoints}
        assert "list_items" in names
        assert "create_item" in names
        assert "get_item" in names

    def test_params_parsed(self):
        spec = self._parse()
        list_ep = next(e for e in spec.endpoints if e.name == "list_items")
        assert len(list_ep.params) == 1
        assert list_ep.params[0].name == "page"
        assert list_ep.params[0].location == ParamLocation.query

    def test_deduplication(self):
        doubled = dict(MOCK_RESPONSE)
        doubled["endpoints"] = MOCK_RESPONSE["endpoints"] * 2
        spec = self._parse(response=doubled)
        assert len(spec.endpoints) == 3

    def test_no_api_key_raises(self):
        import os
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("DEEPSEEK_API_KEY", None)
            with pytest.raises(ValueError, match="API key"):
                html_parser.parse("https://example.com", api_key=None)

    def test_parse_from_html_string(self):
        with patch("doc2mcp.parsers.html.OpenAI") as MockOpenAI:
            MockOpenAI.return_value = make_mock_client(MOCK_RESPONSE)
            spec = html_parser.parse(SAMPLE_HTML, api_key="test-key")
        assert spec.title == "Mock API"


class TestFetchAndClean:
    def test_strips_nav_footer(self):
        cleaned = html_parser._fetch_and_clean(SAMPLE_HTML)
        assert "Navigation" not in cleaned
        assert "Footer" not in cleaned
        assert "Mock API" in cleaned

    def test_strips_script_tags(self):
        html = "<html><body><script>alert(1)</script><p>content</p></body></html>"
        cleaned = html_parser._fetch_and_clean(html)
        assert "alert" not in cleaned
        assert "content" in cleaned


class TestSplitChunks:
    def test_short_text_single_chunk(self):
        text = "short text"
        chunks = html_parser._split_chunks(text)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_long_text_split(self):
        text = "x" * 30_000
        chunks = html_parser._split_chunks(text)
        assert len(chunks) > 1
        assert all(len(c) <= html_parser.MAX_CHUNK_CHARS for c in chunks)


class TestSafeParseJson:
    def test_valid_json(self):
        result = html_parser._safe_parse_json('{"key": "value"}')
        assert result == {"key": "value"}

    def test_json_with_markdown_fences(self):
        raw = '```json\n{"key": "value"}\n```'
        result = html_parser._safe_parse_json(raw)
        assert result == {"key": "value"}

    def test_json_embedded_in_text(self):
        raw = 'Here is the result: {"key": "value"} done.'
        result = html_parser._safe_parse_json(raw)
        assert result == {"key": "value"}

    def test_invalid_returns_none(self):
        result = html_parser._safe_parse_json("not json at all")
        assert result is None


class TestDetectAuth:
    def test_bearer(self):
        assert html_parser._detect_auth("bearer") == AuthType.bearer

    def test_api_key(self):
        assert html_parser._detect_auth("api_key") == AuthType.api_key
        assert html_parser._detect_auth("apikey") == AuthType.api_key

    def test_none(self):
        assert html_parser._detect_auth("none") == AuthType.none
        assert html_parser._detect_auth("unknown") == AuthType.none
