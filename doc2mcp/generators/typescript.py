import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from doc2mcp.ir import APISpec

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


def generate(spec: APISpec, output_dir: Path, server_name: str | None = None) -> Path:
    """Generate TypeScript MCP server into output_dir. Returns output path."""
    if not server_name:
        server_name = _name_from_title(spec.title)

    out = output_dir / server_name
    out.mkdir(parents=True, exist_ok=True)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape([]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["tojson"] = _to_json_string

    ctx = {"spec": spec, "server_name": server_name}

    _render(env, "index.ts.j2", out / "index.ts", ctx)
    _render(env, "package.json.j2", out / "package.json", ctx)
    _render(env, "tsconfig.json.j2", out / "tsconfig.json", ctx)
    _render(env, "README.md.j2", out / "README.md", ctx)

    return out


def _render(env: Environment, template_name: str, dest: Path, ctx: dict) -> None:
    tmpl = env.get_template(template_name)
    dest.write_text(tmpl.render(**ctx), encoding="utf-8")


def _name_from_title(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-")
    return f"{slug}-mcp" if slug else "api-mcp"


def _to_json_string(value: str) -> str:
    import json
    return json.dumps(str(value))
