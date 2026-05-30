# Swagger → MCP Conversion

The "Add Server" page converts an OpenAPI/Swagger specification into a ready-to-run
FastMCP server Python file using a two-phase pipeline.

---

## Overview

When the user clicks **Generate Tools**, the backend runs:

```
fetch spec → parse spec → detect auth
     │
     ▼
Phase 1 — Engineering + LLM Enhancement
  _generate_from_openapi()     ← deterministic, always runs
     │
     ▼
  _llm_enhance_mcp()           ← LLM via swagger_converter agent
     │
     ▼
  _verify_generated_code()     ← AST parse + pattern checks
     │ pass                    │ fail
     ▼                         ▼
generation_method =       Phase 2 — LLM Fallback
"engineering+llm"           _llm_generate_mcp()
                               │
                               ▼
                            _verify_generated_code()
                               │ pass           │ fail
                               ▼                ▼
                    generation_method =    HTTP 500
                    "llm-fallback"
```

If the LLM is unavailable (e.g. missing env vars), the engineering output is kept as-is
with `generation_method = "engineering"` — no crash.

---

## API

### `POST /api/mcp/preview-from-swagger`

**Auth:** JWT required (prevents unauthorized LLM usage).

**Request body (`SwaggerImportRequest`):**

| Field | Type | Description |
|-------|------|-------------|
| `url` | string (optional) | URL to fetch the OpenAPI spec from |
| `spec` | string (optional) | Raw JSON or YAML spec string |
| `name` | string | Snake-case server name (used as directory and MCP server name) |
| `display_name` | string | Human-readable name |
| `description` | string | Optional description |
| `auth_type` | string | `"none"` / `"bearer"` / `"apikey"` / `"basic"` |
| `auth_token` | string | Bearer token (when `auth_type = "bearer"`) |
| `auth_header_name` | string | Header name (when `auth_type = "apikey"`) |
| `auth_header_value` | string | Header value (when `auth_type = "apikey"`) |
| `auth_username` | string | Username (when `auth_type = "basic"`) |
| `auth_password` | string | Password (when `auth_type = "basic"`) |

Either `url` or `spec` must be provided.

**Response body (`SwaggerPreviewResponse`):**

| Field | Type | Description |
|-------|------|-------------|
| `source_code` | string | Generated Python FastMCP server code |
| `tool_count` | int | Number of `@mcp.tool()` functions |
| `tool_names` | string[] | Function names |
| `detected_auth_type` | string | Auth type detected from spec (`"none"` / `"bearer"` / `"apikey"` / `"basic"`) |
| `detected_auth_header_name` | string | Custom header name if detected |
| `detected_auth_message` | string | Human-readable auth detection note |
| `generation_method` | string | `"engineering+llm"` / `"llm-fallback"` / `"engineering"` |
| `llm_notes` | string | Optional notes from the LLM (rarely populated) |

### `POST /api/mcp/import-from-swagger`

Same request body as preview. On success, writes the generated code to
`mcp_servers/{name}/server.py` and returns the server metadata.

---

## The `swagger_converter` Agent

The LLM steps go through the existing agent/feature infrastructure rather than
calling the LLM directly. This gives free history tracking and external API access.

**Agent:** `swagger_converter` (in `agent_prompts` table)  
**Feature:** `Swagger to MCP` with `feature_code = "swagger_to_mcp"` (in `ai_features` table)  
**Both are seeded with `is_deletable = false` — they cannot be deleted or edited via UI.**

The agent instruction defines two tasks:

**TASK A — ENHANCE** (triggered by `_llm_enhance_mcp`)  
Message contains existing MCP code + condensed spec summary. The LLM is instructed to:
- Add `try/except` error handling around every `httpx` call (return `{"error": str(e)}`)
- Improve docstrings with precise parameter/return descriptions
- Fix type annotations (use `Optional[X] = None` for non-required params)
- Keep `_headers()`, `API_BASE`, `API_TOKEN`, `FastMCP(...)`, `mcp.run()` unchanged
- Keep all function names unchanged

**TASK B — GENERATE** (triggered by `_llm_generate_mcp`)  
Message contains only a spec. The LLM generates a complete FastMCP server from scratch
following the exact template structure.

**Critical constraint in both tasks:**  
Every docstring must start with the HTTP verb in brackets — `[GET]`, `[POST]`, etc. —
and the bracket tag must match the actual `httpx` method call.

---

## HTTP Method Detection

The `_parse_server_file()` function that reads generated MCP servers detects each
tool's HTTP method using two sources in priority order:

1. **Primary:** Regex on the actual function body: `await client.(get|post|put|patch|delete)(`
2. **Fallback:** `[METHOD]` tag at the start of the docstring

This ensures method detection is correct even when the LLM rewrites docstrings without
preserving the `[METHOD]` tag.

---

## Code Verification

`_verify_generated_code(code)` validates generated code **without executing it**:

1. `ast.parse(code)` — catches syntax errors
2. Pattern checks: `FastMCP(`, `@mcp.tool()`, `mcp.run(` must all be present
3. Returns `(True, "")` on pass or `(False, reason)` on fail

If verification fails in Phase 1, the pipeline falls through to Phase 2 (LLM fallback).
If verification fails in Phase 2, an HTTP 500 is returned.

---

## Generated Code Structure

Every generated server follows this template:

```python
"""MCP Server: <name>
<description>
"""
from mcp.server.fastmcp import FastMCP
import httpx
import os

mcp = FastMCP("<server_name>")
API_BASE = os.getenv("API_BASE", "<base_url>")
API_TOKEN = os.getenv("API_TOKEN", "")


def _headers() -> dict:
    return {"Authorization": f"Bearer {API_TOKEN}", "Content-Type": "application/json"}


@mcp.tool()
async def <func_name>(<typed_params>) -> dict:
    """[GET] Short summary.

    Args:
        param: description

    Returns:
        API response.
    """
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(f"{API_BASE}/path/{param}", headers=_headers())
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

---

## UI Flow

1. User opens **Configurations → Add Server** and enters server name, display name, description.
2. User provides a Swagger URL or pastes raw JSON/YAML and optionally configures auth.
3. User clicks **Generate Tools**.
4. The button label cycles through loading messages every 2.5 seconds:
   - `"Fetching & parsing spec…"`
   - `"Running engineering conversion…"`
   - `"LLM enhancing & verifying…"`
   - `"Finalising…"`
5. On success, the preview panel shows:
   - Tool count and list of tool names
   - A generation badge:
     - **Green:** `Engineering + LLM Enhanced` — both phases succeeded
     - **Amber:** `LLM Generated` — engineering failed, LLM fallback used
     - **Grey:** `Engineering` — LLM was unavailable, engineering output used as-is
6. User reviews the generated code (code editor panel) and clicks **Add Server**.

---

## External API Usage

The `swagger_converter` feature can be called from external systems using a long-lived
API token. See [AGENTS_AND_FEATURES.md](AGENTS_AND_FEATURES.md) for token setup.

```bash
curl -X POST http://localhost:8000/api/external/invoke \
  -H "Authorization: Bearer <API_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "feature_code": "swagger_to_mcp",
    "user_input": "Generate a FastMCP server from this OpenAPI spec: { \"openapi\": \"3.0.0\", ... }"
  }'
```

The response `response` field contains the generated Python code as plain text.

---

## Implementation Files

| File | Responsibility |
|------|----------------|
| `backend/routers/mcp_router.py` | Two-phase pipeline, `SwaggerPreviewResponse`, all helpers |
| `backend/seed.py` | Seeds `swagger_converter` agent + `Swagger to MCP` feature |
| `backend/models.py` | `AgentPrompt.is_deletable`, `AIFeature.feature_code` |
| `backend/services/invoke_service.py` | `run_invoke()` — called by `_invoke_converter_agent()` |
| `frontend/.../configurations.component.ts` | Loading step cycling, generation method badge |
| `frontend/.../configurations.component.html` | Badge rendering, loading text |
| `frontend/.../query.service.ts` | `previewFromSwagger()` with updated response type |
