# doc2mcp

**Generate ready-to-use MCP servers from any API documentation in seconds.**

```
doc2mcp https://stripe.com/docs/api
doc2mcp ./openapi.yaml --output ./stripe-mcp
```

> 🎬 GIF demo coming soon

---

## What is this?

[MCP (Model Context Protocol)](https://modelcontextprotocol.io) lets AI agents like Claude connect to external APIs. Writing MCP servers by hand takes hours. **doc2mcp** does it in seconds.

Give it an OpenAPI spec or a URL to HTML docs — get a working TypeScript MCP server.

## Installation

```bash
pip install doc2mcp
```

Requires Python 3.10+

## Quick start

```bash
# From OpenAPI / Swagger file or URL
doc2mcp generate ./openapi.yaml
doc2mcp generate https://petstore3.swagger.io/api/v3/openapi.json

# From HTML documentation (uses DeepSeek API)
export DEEPSEEK_API_KEY=your-key-here
doc2mcp generate https://developers.notion.com/reference

# Preview without writing files
doc2mcp generate ./openapi.yaml --dry-run --verbose

# Custom output directory and server name
doc2mcp generate ./openapi.yaml --output ./my-servers --name stripe-mcp
```

## Supported input formats

| Format | Mode | LLM required |
|---|---|---|
| OpenAPI 3.0 `.json` / `.yaml` | `openapi` | No |
| Swagger 2.0 `.json` / `.yaml` | `openapi` | No |
| OpenAPI URL | `openapi` | No |
| HTML docs (any URL) | `html` | Yes (DeepSeek) |

Mode is auto-detected. Override with `--mode openapi` or `--mode html`.

## Output structure

```
stripe-mcp/
├── index.ts        # MCP server — one tool per API endpoint
├── package.json
├── tsconfig.json
└── README.md       # auto-generated usage docs
```

After generation:

```bash
cd stripe-mcp
npm install
npm run build
```

## Connect to Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "stripe": {
      "command": "node",
      "args": ["/path/to/stripe-mcp/dist/index.js"],
      "env": {
        "API_KEY": "sk-..."
      }
    }
  }
}
```

## CLI reference

```
Usage: doc2mcp generate [OPTIONS] SOURCE

  Generate a TypeScript MCP server from an OpenAPI spec or HTML docs.

Arguments:
  SOURCE  OpenAPI file/URL or HTML docs URL  [required]

Options:
  -o, --output PATH   Output directory  [default: ./mcp-server]
  -n, --name TEXT     MCP server name
  -m, --mode TEXT     Parser mode: openapi | html (auto-detect by default)
  --llm-key TEXT      DeepSeek API key (overrides DEEPSEEK_API_KEY env var)
  --dry-run           Print parsed endpoints without generating files
  -v, --verbose       Show parsed endpoints before generating
```

## DeepSeek API key

Required only for HTML mode. Get one at [platform.deepseek.com](https://platform.deepseek.com).

Set as env variable:
```bash
export DEEPSEEK_API_KEY=sk-...
# or put in .env file
echo "DEEPSEEK_API_KEY=sk-..." > .env
```

## Development

```bash
git clone https://github.com/your-org/doc2mcp
cd doc2mcp
python3 -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Architecture

```
Source (OpenAPI / HTML URL)
        │
        ▼
   ┌─────────────────────────────┐
   │  Mode auto-detect           │
   └──────────┬──────────────────┘
              │
    ┌─────────┴──────────┐
    │                    │
    ▼                    ▼
OpenAPI Parser      HTML Parser
(prance)            (httpx + BS4
                     + DeepSeek)
    │                    │
    └─────────┬──────────┘
              ▼
     Internal Representation (IR)
     APISpec → [Endpoint → [Param]]
              │
              ▼
     TypeScript Generator (Jinja2)
              │
              ▼
     index.ts / package.json
     tsconfig.json / README.md
```

## License

MIT
