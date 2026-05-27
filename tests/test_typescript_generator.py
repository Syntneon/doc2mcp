import json
from pathlib import Path

import pytest

from doc2mcp.generators.typescript import generate, _name_from_title
from doc2mcp.ir import APISpec, AuthType, Endpoint, Param, ParamLocation


def make_spec(auth=AuthType.bearer, endpoints=None) -> APISpec:
    if endpoints is None:
        endpoints = [
            Endpoint(
                name="list_users",
                method="GET",
                path="/users",
                description="List all users",
                params=[
                    Param("page", ParamLocation.query, False, "Page number", "number"),
                    Param("search", ParamLocation.query, False, "Search term", "string"),
                ],
                auth=auth,
                base_url="https://api.example.com",
            ),
            Endpoint(
                name="get_user",
                method="GET",
                path="/users/{id}",
                description="Get user by ID",
                params=[Param("id", ParamLocation.path, True, "User ID", "string")],
                auth=auth,
                base_url="https://api.example.com",
            ),
            Endpoint(
                name="create_user",
                method="POST",
                path="/users",
                description="Create a new user",
                params=[Param("body", ParamLocation.body, True, "User data", "object")],
                auth=auth,
                base_url="https://api.example.com",
            ),
        ]
    return APISpec(
        title="Test API",
        description="API for tests",
        version="1.0.0",
        base_url="https://api.example.com",
        auth=auth,
        endpoints=endpoints,
    )


class TestGeneratedFiles:
    def setup_method(self, tmp_path_factory):
        pass

    def test_output_files_created(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        assert (out / "index.ts").exists()
        assert (out / "package.json").exists()
        assert (out / "tsconfig.json").exists()
        assert (out / "README.md").exists()

    def test_server_name_in_package_json(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="my-api-mcp")
        pkg = json.loads((out / "package.json").read_text())
        assert pkg["name"] == "my-api-mcp"

    def test_auto_server_name_from_title(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path)
        assert out.name == "test-api-mcp"

    def test_index_ts_has_all_tools(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "list_users" in content
        assert "get_user" in content
        assert "create_user" in content

    def test_index_ts_bearer_auth(self, tmp_path):
        spec = make_spec(auth=AuthType.bearer)
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "Authorization" in content
        assert "Bearer" in content

    def test_index_ts_no_auth(self, tmp_path):
        spec = make_spec(auth=AuthType.none)
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "Authorization" not in content

    def test_index_ts_api_key_auth(self, tmp_path):
        spec = make_spec(auth=AuthType.api_key)
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "X-API-Key" in content

    def test_readme_has_tool_table(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        readme = (out / "README.md").read_text()
        assert "list_users" in readme
        assert "get_user" in readme
        assert "create_user" in readme

    def test_tsconfig_valid_json(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        tsconfig = json.loads((out / "tsconfig.json").read_text())
        assert "compilerOptions" in tsconfig

    def test_index_ts_path_params_interpolated(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "args." in content

    def test_index_ts_body_param(self, tmp_path):
        spec = make_spec()
        out = generate(spec, tmp_path, server_name="test-mcp")
        content = (out / "index.ts").read_text()
        assert "JSON.stringify(args?.body)" in content

    def test_empty_endpoints(self, tmp_path):
        spec = make_spec(endpoints=[])
        out = generate(spec, tmp_path, server_name="empty-mcp")
        content = (out / "index.ts").read_text()
        assert "tools: [" in content


class TestHelpers:
    def test_name_from_title(self):
        assert _name_from_title("Stripe API") == "stripe-api-mcp"
        assert _name_from_title("My Cool API v2") == "my-cool-api-v2-mcp"
        assert _name_from_title("") == "api-mcp"
        assert _name_from_title("GitHub REST API") == "github-rest-api-mcp"
