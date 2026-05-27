from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
from typer.testing import CliRunner

from doc2mcp.cli import app
from doc2mcp.ir import APISpec, AuthType

FIXTURES = Path(__file__).parent / "fixtures"

runner = CliRunner()


def make_spec():
    from doc2mcp.ir import Endpoint, Param, ParamLocation
    return APISpec(
        title="Test API",
        description="",
        version="1.0.0",
        base_url="https://api.test.com",
        auth=AuthType.none,
        endpoints=[
            Endpoint("get_users", "GET", "/users", "List users", [], AuthType.none, "https://api.test.com"),
        ],
    )


class TestGenerateCommand:
    def test_openapi_dry_run(self):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "simple.yaml"),
            "--dry-run",
        ])
        assert result.exit_code == 0
        assert "dry-run" in result.output

    def test_openapi_verbose(self):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "simple.yaml"),
            "--dry-run", "--verbose",
        ])
        assert result.exit_code == 0
        assert "Simple Test API" in result.output

    def test_openapi_generates_files(self, tmp_path):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "simple.yaml"),
            "--output", str(tmp_path),
        ])
        assert result.exit_code == 0
        assert "Done!" in result.output
        dirs = list(tmp_path.iterdir())
        assert len(dirs) == 1
        assert (dirs[0] / "index.ts").exists()

    def test_mode_autodetect_json(self):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "petstore.json"),
            "--dry-run",
        ])
        assert result.exit_code == 0
        assert "openapi" in result.output

    def test_mode_autodetect_yaml(self):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "simple.yaml"),
            "--dry-run",
        ])
        assert result.exit_code == 0
        assert "openapi" in result.output

    def test_invalid_source_exits_1(self):
        result = runner.invoke(app, [
            "generate",
            "/nonexistent/path/api.yaml",
        ])
        assert result.exit_code == 1

    def test_custom_server_name(self, tmp_path):
        result = runner.invoke(app, [
            "generate",
            str(FIXTURES / "simple.yaml"),
            "--output", str(tmp_path),
            "--name", "my-custom-mcp",
        ])
        assert result.exit_code == 0
        assert (tmp_path / "my-custom-mcp").exists()

    def test_html_mode_uses_html_parser(self, tmp_path):
        spec = make_spec()
        with patch("doc2mcp.parsers.html.parse", return_value=spec) as mock_parse:
            result = runner.invoke(app, [
                "generate",
                "https://example.com/docs",
                "--mode", "html",
                "--output", str(tmp_path),
                "--llm-key", "test-key",
            ])
        assert result.exit_code == 0
        mock_parse.assert_called_once()

    def test_llm_key_passed_to_html_parser(self, tmp_path):
        spec = make_spec()
        with patch("doc2mcp.parsers.html.parse", return_value=spec) as mock_parse:
            runner.invoke(app, [
                "generate",
                "https://example.com/docs",
                "--mode", "html",
                "--llm-key", "my-secret-key",
                "--output", str(tmp_path),
            ])
        _, kwargs = mock_parse.call_args
        assert kwargs.get("api_key") == "my-secret-key"


class TestVersionCommand:
    def test_version_output(self):
        result = runner.invoke(app, ["version"])
        assert result.exit_code == 0
        assert "doc2mcp" in result.output


class TestDefaultCallback:
    def test_no_args_shows_help(self):
        result = runner.invoke(app, [])
        assert result.exit_code == 0
        assert "generate" in result.output
