from pathlib import Path

import pytest

from doc2mcp.ir import AuthType, ParamLocation
from doc2mcp.parsers import openapi

FIXTURES = Path(__file__).parent / "fixtures"


class TestSimpleYaml:
    def setup_method(self):
        self.spec = openapi.parse(str(FIXTURES / "simple.yaml"))

    def test_title(self):
        assert self.spec.title == "Simple Test API"

    def test_version(self):
        assert self.spec.version == "2.0.0"

    def test_base_url(self):
        assert self.spec.base_url == "https://api.example.com/v2"

    def test_auth_detected(self):
        assert self.spec.auth == AuthType.bearer

    def test_endpoint_count(self):
        assert len(self.spec.endpoints) == 4

    def test_endpoint_names_snake_case(self):
        names = {ep.name for ep in self.spec.endpoints}
        assert "list_users" in names
        assert "create_user" in names
        assert "get_user" in names
        assert "delete_user" in names

    def test_list_users_query_params(self):
        ep = next(e for e in self.spec.endpoints if e.name == "list_users")
        assert len(ep.params) == 2
        param_names = {p.name for p in ep.params}
        assert "page" in param_names
        assert "limit" in param_names
        for p in ep.params:
            assert p.location == ParamLocation.query
            assert p.required is False

    def test_create_user_body_param(self):
        ep = next(e for e in self.spec.endpoints if e.name == "create_user")
        assert any(p.location == ParamLocation.body for p in ep.params)
        body = next(p for p in ep.params if p.location == ParamLocation.body)
        assert body.required is True

    def test_get_user_path_param(self):
        ep = next(e for e in self.spec.endpoints if e.name == "get_user")
        assert len(ep.params) == 1
        assert ep.params[0].name == "id"
        assert ep.params[0].location == ParamLocation.path
        assert ep.params[0].required is True

    def test_methods(self):
        methods = {ep.method for ep in self.spec.endpoints}
        assert "GET" in methods
        assert "POST" in methods
        assert "DELETE" in methods


class TestSwagger2:
    def setup_method(self):
        self.spec = openapi.parse(str(FIXTURES / "swagger2.yaml"))

    def test_base_url(self):
        assert self.spec.base_url == "https://api.legacy.com/api"

    def test_auth_api_key(self):
        assert self.spec.auth == AuthType.api_key

    def test_endpoint_count(self):
        assert len(self.spec.endpoints) == 2

    def test_endpoint_names(self):
        names = {ep.name for ep in self.spec.endpoints}
        assert "get_items" in names
        assert "get_item_by_id" in names


class TestPetstore:
    def setup_method(self):
        self.spec = openapi.parse(str(FIXTURES / "petstore.json"))

    def test_has_many_endpoints(self):
        assert len(self.spec.endpoints) >= 10

    def test_all_names_snake_case(self):
        for ep in self.spec.endpoints:
            assert ep.name == ep.name.lower()
            assert " " not in ep.name
            assert "-" not in ep.name

    def test_all_methods_uppercase(self):
        valid = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}
        for ep in self.spec.endpoints:
            assert ep.method in valid

    def test_base_url_present(self):
        assert self.spec.base_url != ""


class TestHelpers:
    def test_to_snake_case(self):
        from doc2mcp.parsers.openapi import _to_snake_case
        assert _to_snake_case("createPayment") == "create_payment"
        assert _to_snake_case("GetUserByID") == "get_user_by_id"
        assert _to_snake_case("list-items") == "list_items"

    def test_path_to_name(self):
        from doc2mcp.parsers.openapi import _path_to_name
        assert _path_to_name("GET", "/users/{id}") == "get_users"
        assert _path_to_name("POST", "/v1/charges") == "post_v1_charges"

    def test_resolve_type(self):
        from doc2mcp.parsers.openapi import _resolve_type
        assert _resolve_type({"type": "integer"}) == "number"
        assert _resolve_type({"type": "boolean"}) == "boolean"
        assert _resolve_type({"type": "array"}) == "array"
        assert _resolve_type({}) == "string"
