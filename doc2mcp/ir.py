from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ParamLocation(str, Enum):
    query = "query"
    path = "path"
    header = "header"
    body = "body"


class AuthType(str, Enum):
    none = "none"
    bearer = "bearer"
    api_key = "api_key"
    basic = "basic"


@dataclass
class Param:
    name: str
    location: ParamLocation
    required: bool
    description: str = ""
    type: str = "string"
    schema: dict[str, Any] = field(default_factory=dict)


@dataclass
class Endpoint:
    name: str          # snake_case имя MCP tool
    method: str        # GET, POST, etc.
    path: str          # /v1/charges
    description: str
    params: list[Param] = field(default_factory=list)
    auth: AuthType = AuthType.none
    base_url: str = ""


@dataclass
class APISpec:
    title: str
    description: str
    version: str
    base_url: str
    auth: AuthType
    endpoints: list[Endpoint] = field(default_factory=list)
