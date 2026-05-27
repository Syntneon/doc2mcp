from doc2mcp.ir import APISpec, AuthType, Endpoint, Param, ParamLocation


def test_param_defaults():
    p = Param(name="q", location=ParamLocation.query, required=False)
    assert p.type == "string"
    assert p.description == ""
    assert p.schema == {}


def test_endpoint_defaults():
    ep = Endpoint(name="list_users", method="GET", path="/users", description="")
    assert ep.params == []
    assert ep.auth == AuthType.none
    assert ep.base_url == ""


def test_apispec_defaults():
    spec = APISpec(
        title="Test", description="", version="1.0", base_url="", auth=AuthType.none
    )
    assert spec.endpoints == []


def test_auth_enum_values():
    assert AuthType.bearer.value == "bearer"
    assert AuthType.api_key.value == "api_key"
    assert AuthType.none.value == "none"


def test_param_location_enum():
    assert ParamLocation.query.value == "query"
    assert ParamLocation.path.value == "path"
    assert ParamLocation.body.value == "body"
    assert ParamLocation.header.value == "header"
