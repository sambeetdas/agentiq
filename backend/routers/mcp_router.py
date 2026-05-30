"""MCP Servers introspection and management endpoint."""

import ast
import base64
import json
import os
import re
import shutil
from typing import List, Optional

import uuid

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend import models
from backend.auth import get_current_user
from backend.database import get_db

router = APIRouter(prefix="/api/mcp", tags=["mcp"])

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MCP_DIR = os.path.join(_BASE_DIR, "mcp_servers")


# ── Pydantic models ──────────────────────────────────────────────────────────

class McpArg(BaseModel):
    name: str
    description: str


class McpTool(BaseModel):
    name: str
    description: str
    method: str
    args: List[McpArg]


class McpServer(BaseModel):
    name: str
    display_name: str
    description: str
    tool_count: int
    tools: List[McpTool]


class McpServerCreate(BaseModel):
    name: str
    display_name: str
    description: str = ""


class McpServerUpdate(BaseModel):
    display_name: str
    description: str = ""


class SwaggerImportRequest(BaseModel):
    url: Optional[str] = None
    spec: Optional[str] = None
    name: str
    display_name: str
    description: str = ""
    auth_type: str = "none"          # none | bearer | apikey | basic
    auth_token: Optional[str] = None          # bearer token
    auth_header_name: Optional[str] = None    # apikey: header name
    auth_header_value: Optional[str] = None   # apikey: header value
    auth_username: Optional[str] = None       # basic: username
    auth_password: Optional[str] = None       # basic: password


class SwaggerPreviewResponse(BaseModel):
    source_code: str
    tool_count: int
    tool_names: List[str]
    detected_auth_type: str = "none"
    detected_auth_header_name: Optional[str] = None
    detected_auth_message: str = ""
    generation_method: str = "engineering"   # "engineering+llm" | "llm-fallback" | "engineering"
    llm_notes: Optional[str] = None


class DetectAuthResponse(BaseModel):
    auth_type: str                          # none | bearer | apikey | basic | oauth2
    header_name: Optional[str] = None      # populated for apikey
    message: str                            # human-readable summary


class SwaggerDetectRequest(BaseModel):
    url: Optional[str] = None
    spec: Optional[str] = None


# ── Helpers ──────────────────────────────────────────────────────────────────

def _parse_method(doc: str) -> str:
    m = re.search(r"\[(GET|POST|PUT|PATCH|DELETE)\]", doc)
    return m.group(1) if m else "GET"


def _parse_description(doc: str) -> str:
    first_line = doc.strip().split("\n")[0]
    return re.sub(r"\[(?:GET|POST|PUT|PATCH|DELETE)\]\s*", "", first_line).strip()


def _parse_args(doc: str) -> List[McpArg]:
    args: List[McpArg] = []
    section = re.search(r"Args:\s*\n(.*?)(?:\nReturns:|\Z)", doc, re.DOTALL)
    if not section:
        return args
    for line in section.group(1).split("\n"):
        m = re.match(r"\s+(\w+):\s+(.*)", line)
        if m:
            args.append(McpArg(name=m.group(1), description=m.group(2).strip()))
    return args


def _display_name(snake: str) -> str:
    return " ".join(w.capitalize() for w in snake.split("_"))


def _load_metadata(server_dir: str) -> Optional[dict]:
    path = os.path.join(server_dir, "metadata.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _parse_server_file(path: str) -> Optional[dict]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            source = f.read()
        tree = ast.parse(source)
    except Exception:
        return None

    module_doc = ast.get_docstring(tree) or ""
    server_name = ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "FastMCP":
                if node.args and isinstance(node.args[0], ast.Constant):
                    server_name = str(node.args[0].value)

    tools: List[dict] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        is_tool = any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr == "tool"
            for d in node.decorator_list
        )
        if not is_tool:
            continue
        doc = ast.get_docstring(node) or ""

        # Detect the real HTTP method from the actual httpx call in the body.
        # This is the ground truth — docstring parsing is only a fallback so
        # that LLM-enhanced code (which may reword docstrings) still works.
        method = _parse_method(doc)
        try:
            func_src = ast.get_source_segment(source, node) or ""
            m = re.search(
                r"await\s+\w+\.(get|post|put|patch|delete)\s*\(",
                func_src,
                re.IGNORECASE,
            )
            if m:
                method = m.group(1).upper()
        except Exception:
            pass

        tools.append({
            "name": node.name,
            "description": _parse_description(doc),
            "method": method,
            "args": _parse_args(doc),
        })

    return {"server_name": server_name, "module_doc": module_doc, "tools": tools}


def _build_server(entry: str, parsed: dict, meta: Optional[dict]) -> McpServer:
    name = parsed["server_name"] or entry
    if meta:
        display_name = meta.get("display_name") or _display_name(name)
        description = meta.get("description") or ""
    else:
        first_line = parsed["module_doc"].split("\n")[0] if parsed["module_doc"] else ""
        description = re.sub(r"^MCP Server:\s*", "", first_line).strip() or ""
        display_name = _display_name(name)
    return McpServer(
        name=name,
        display_name=display_name,
        description=description,
        tool_count=len(parsed["tools"]),
        tools=[McpTool(**t) for t in parsed["tools"]],
    )


def _server_template(name: str, display_name: str, description: str) -> str:
    return f'''"""MCP Server: {display_name}
{description}
"""
from mcp.server.fastmcp import FastMCP
import httpx
import os

mcp = FastMCP("{name}")

# Add tools below using @mcp.tool()
# Example:
# @mcp.tool()
# async def my_tool(param: str) -> str:
#     """[GET] Brief description.
#     Args:
#         param: Parameter description
#     Returns:
#         Result description
#     """
#     return "result"

if __name__ == "__main__":
    mcp.run(transport="stdio")
'''


# ── OpenAPI → MCP generator ──────────────────────────────────────────────────

def _oapi_type(schema) -> str:
    if not schema or not isinstance(schema, dict):
        return "str"
    if "$ref" in schema:
        return "dict"
    return {"string": "str", "integer": "int", "number": "float",
            "boolean": "bool", "array": "list", "object": "dict"}.get(
        schema.get("type", "string"), "str")


def _func_name(method: str, path: str, op_id) -> str:
    if op_id:
        name = re.sub(r'[^a-zA-Z0-9]', '_', str(op_id))
        name = re.sub(r'([A-Z])', lambda m: '_' + m.group(1).lower(), name)
        return re.sub(r'_+', '_', name).strip('_').lower()[:60] or "op"
    parts = [method] + [seg for seg in path.split('/') if seg and not seg.startswith('{')]
    return '_'.join(parts[:6])[:60] or "op"


def _detect_auth_from_spec(spec: dict) -> DetectAuthResponse:
    """Infer the primary auth mechanism from OpenAPI security schemes."""
    # OAS 3.x → components.securitySchemes; OAS 2.0 → securityDefinitions
    schemes: dict = (
        spec.get("components", {}).get("securitySchemes", {})
        or spec.get("securityDefinitions", {})
    )
    if not schemes:
        return DetectAuthResponse(auth_type="none", message="No authentication required")

    # Priority: bearer > apikey (header) > basic > oauth2/openidconnect
    bearer = apikey = basic = oauth2 = None
    for name, scheme in schemes.items():
        s_type = (scheme.get("type") or "").lower()
        if s_type == "http":
            http_scheme = (scheme.get("scheme") or "").lower()
            if http_scheme == "bearer" and not bearer:
                bearer = name
            elif http_scheme == "basic" and not basic:
                basic = name
        elif s_type == "apikey":
            if (scheme.get("in") or "").lower() == "header" and not apikey:
                apikey = name
        elif s_type in ("oauth2", "openidconnect") and not oauth2:
            oauth2 = name

    if bearer:
        return DetectAuthResponse(auth_type="bearer", message="Bearer token authentication (from spec)")
    if apikey:
        hdr = schemes[apikey].get("name") or "X-API-Key"
        return DetectAuthResponse(auth_type="apikey", header_name=hdr,
                                  message=f"API key authentication, header: {hdr} (from spec)")
    if basic:
        return DetectAuthResponse(auth_type="basic", message="Basic authentication (from spec)")
    if oauth2:
        return DetectAuthResponse(auth_type="bearer",
                                  message="OAuth2 detected, uses Bearer token (from spec)")
    return DetectAuthResponse(auth_type="none", message="No recognised authentication scheme found")


def _generate_from_openapi(spec: dict, server_name: str, display_name: str, description: str,
                            detected_auth: "DetectAuthResponse | None" = None) -> str:
    info = spec.get("info", {})
    title = display_name or info.get("title", server_name)
    desc = (description or info.get("description", "")).replace('"""', "'''").replace('\n', ' ')

    svrs = spec.get("servers", [])
    base_url = svrs[0].get("url", "") if svrs else ""

    tool_blocks: list = []

    for path, path_item in spec.get("paths", {}).items():
        if not isinstance(path_item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete"):
            op = path_item.get(method)
            if not isinstance(op, dict) or op.get("deprecated"):
                continue

            summary = (op.get("summary") or op.get("description") or path).strip().replace('\n', ' ')
            func = _func_name(method, path, op.get("operationId"))

            raw_params = list(path_item.get("parameters", [])) + list(op.get("parameters", []))
            # (safe_name, orig_name, type, required, location, desc)
            params_norm = []
            for p in raw_params:
                if not isinstance(p, dict) or "$ref" in p:
                    continue
                orig = p.get("name", "param")
                safe = re.sub(r'[^a-zA-Z0-9_]', '_', orig)
                p_in = p.get("in", "query")
                required = p.get("required", p_in == "path")
                p_desc = (p.get("description") or "").replace('\n', ' ')
                params_norm.append((safe, orig, _oapi_type(p.get("schema")), required, p_in, p_desc))

            has_body = False
            body_desc = "Request payload"
            if method in ("post", "put", "patch"):
                rb = op.get("requestBody", {})
                if isinstance(rb, dict) and rb:
                    has_body = True
                    body_desc = (rb.get("description") or body_desc).replace('\n', ' ')

            # Build unified arg list: (safe_name, type, required, description)
            arg_list = [(s, t, r, d) for s, o, t, r, loc, d in params_norm]
            if has_body:
                rb = op.get("requestBody", {})
                body_req = isinstance(rb, dict) and rb.get("required", True)
                arg_list.append(("body", "dict", body_req, body_desc))

            req_args = [(n, t, d) for n, t, r, d in arg_list if r]
            opt_args = [(n, t, d) for n, t, r, d in arg_list if not r]
            sig = ", ".join(
                [f"{n}: {t}" for n, t, _ in req_args] +
                [f"{n}: {t} = None" for n, t, _ in opt_args]
            )

            # Build URL, replacing {param} with sanitized variable names
            def _replace_param(m):
                return "{" + re.sub(r'[^a-zA-Z0-9_]', '_', m.group(1)) + "}"

            url_clean = re.sub(r'\{([^}]+)\}', _replace_param, path)
            call_url = f'f"{{API_BASE}}{url_clean}"'

            qp = [(safe, orig) for safe, orig, t, r, loc, d in params_norm if loc == "query"]

            if arg_list:
                args_lines = "\n".join(f"        {n}: {d or n}" for n, t, r, d in arg_list)
                docstring = f'    """[{method.upper()}] {summary}\n\n    Args:\n{args_lines}\n\n    Returns:\n        API response.\n    """'
            else:
                docstring = f'    """[{method.upper()}] {summary}\n\n    Returns:\n        API response.\n    """'

            body_lines = ["    async with httpx.AsyncClient() as client:"]
            if qp:
                items = ", ".join(f'"{orig}": {safe}' for safe, orig in qp)
                body_lines.append(f"        params = {{{items}}}")
                body_lines.append("        params = {k: v for k, v in params.items() if v is not None}")

            kw_parts = ["headers=_headers()"]
            if qp:
                kw_parts.append("params=params")
            if has_body:
                kw_parts.append("json=body")
            kw = ", ".join(kw_parts)

            body_lines += [
                f"        resp = await client.{method}({call_url}, {kw})",
                "        resp.raise_for_status()",
                "        return resp.json()",
            ]

            tool_blocks.append(
                f"@mcp.tool()\nasync def {func}({sig}) -> dict:\n{docstring}\n" + "\n".join(body_lines)
            )

    env_line = (
        f'API_BASE = os.getenv("API_BASE", "{base_url}")'
        if base_url else
        'API_BASE = os.getenv("API_BASE", "")  # TODO: set your API base URL'
    )

    a = detected_auth
    auth_type = a.auth_type if a else "bearer"
    if auth_type == "apikey":
        hdr = (a.header_name if a else None) or "X-API-Key"
        token_comment = f'# Set API_TOKEN to the {hdr} key value'
        headers_body = f'    return {{"{hdr}": API_TOKEN, "Content-Type": "application/json"}}'
    elif auth_type == "basic":
        token_comment = '# Set API_TOKEN to base64-encoded "username:password"'
        headers_body = '    return {"Authorization": f"Basic {API_TOKEN}", "Content-Type": "application/json"}'
    elif auth_type == "none":
        token_comment = '# No authentication required by this API'
        headers_body = '    return {"Content-Type": "application/json"}'
    else:  # bearer (default)
        token_comment = '# Set API_TOKEN to your Bearer token value'
        headers_body = '    return {"Authorization": f"Bearer {API_TOKEN}", "Content-Type": "application/json"}'

    lines = [
        f'"""MCP Server: {title}',
        desc,
        '"""',
        "from mcp.server.fastmcp import FastMCP",
        "import httpx",
        "import os",
        "",
        f'mcp = FastMCP("{server_name}")',
        "",
        env_line,
        token_comment,
        'API_TOKEN = os.getenv("API_TOKEN", "")',
        "",
        "",
        "def _headers() -> dict:",
        headers_body,
        "",
        "",
    ]
    for block in tool_blocks:
        lines.append(block)
        lines.append("")
    lines += [
        'if __name__ == "__main__":',
        '    mcp.run(transport="stdio")',
        "",
    ]
    return "\n".join(lines)


# ── LLM helpers (via swagger_converter agent) ────────────────────────────────

def _verify_generated_code(code: str) -> tuple[bool, str]:
    """Syntax check + MCP pattern validation. Returns (ok, reason)."""
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return False, f"Syntax error: {exc}"
    required = ["FastMCP(", "@mcp.tool()", "mcp.run("]
    for pat in required:
        if pat not in code:
            return False, f"Missing required pattern: {pat!r}"
    return True, ""


def _spec_summary(spec: dict, max_bytes: int = 8192) -> str:
    """Return a condensed JSON summary of the spec (paths + summaries only)."""
    paths = spec.get("paths", {})
    summary: dict = {"info": spec.get("info", {}), "paths": {}}
    for path, item in paths.items():
        summary["paths"][path] = {}
        for method in ("get", "post", "put", "patch", "delete"):
            op = item.get(method)
            if isinstance(op, dict):
                summary["paths"][path][method] = {
                    "summary": op.get("summary") or op.get("description") or "",
                    "operationId": op.get("operationId"),
                    "parameters": [
                        {"name": p.get("name"), "in": p.get("in"), "required": p.get("required")}
                        for p in op.get("parameters", []) if isinstance(p, dict)
                    ],
                }
    raw = json.dumps(summary, indent=2)
    if len(raw.encode()) > max_bytes:
        raw = raw.encode()[:max_bytes].decode(errors="ignore") + "\n... (truncated)"
    return raw


def _extract_code_from_response(text: str) -> str:
    """Strip markdown code fences from an agent response, leaving only Python code."""
    cleaned = re.sub(r"^```(?:python)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned.strip())
    return cleaned.strip()


def _is_connection_error(exc: Exception) -> bool:
    """True when the exception is a transient network / connection failure (not worth retrying)."""
    msg = str(exc).lower()
    return any(k in msg for k in (
        "apiconnectionerror", "connectionerror", "connection error",
        "timeout", "timed out", "network error", "connection refused",
        "connect timeout", "read timeout", "remotedisconnected",
        "connectionreset", "connection reset",
    ))


async def _invoke_converter_agent(
    query: str,
    db: Session,
    user: models.User,
) -> str:
    """Invoke the swagger_converter LLM agent directly and return the raw text response."""
    from backend.services.invoke_service import run_invoke

    resp = await run_invoke(
        query=query,
        session_id=str(uuid.uuid4()),   # fresh session — one-shot code generation
        feature_id=None,
        user=user,
        db=db,
        target_agent="swagger_converter",
    )
    return _extract_code_from_response(resp.response)


async def _llm_enhance_mcp(
    spec: dict,
    generated_code: str,
    server_name: str,
    db: Session,
    user: models.User,
) -> str:
    """Ask the swagger_converter agent to improve the engineering-generated code."""
    spec_text = _spec_summary(spec)
    query = (
        f"TASK A — ENHANCE\n"
        f"Server name: {server_name}\n\n"
        f"OpenAPI spec summary:\n```json\n{spec_text}\n```\n\n"
        f"Generated MCP server code to enhance:\n```python\n{generated_code}\n```\n\n"
        "Return ONLY the enhanced Python code."
    )
    return await _invoke_converter_agent(query, db, user)


async def _llm_generate_mcp(
    spec: dict,
    server_name: str,
    display_name: str,
    description: str,
    db: Session,
    user: models.User,
) -> str:
    """Ask the swagger_converter agent to generate a full MCP server from the spec."""
    spec_text = json.dumps(spec, indent=2)
    if len(spec_text.encode()) > 12288:
        spec_text = spec_text.encode()[:12288].decode(errors="ignore") + "\n... (truncated)"
    query = (
        f"TASK B — GENERATE\n"
        f"Server name: {server_name}\n"
        f"Display name: {display_name or server_name}\n"
        f"Description: {description}\n\n"
        f"OpenAPI spec:\n```json\n{spec_text}\n```\n\n"
        "Return ONLY the Python code."
    )
    return await _invoke_converter_agent(query, db, user)


# ── 2-agent pipeline ─────────────────────────────────────────────────────────

def _parse_verifier_response(response: str) -> tuple[str, list[str]]:
    """Parse swagger_verifier output. Returns ("VERIFIED", [code]) or ("ISSUES", [issue, ...])."""
    text = response.strip()
    if text.upper().startswith("VERIFIED"):
        code = text[len("VERIFIED"):].lstrip("\n").strip()
        return "VERIFIED", [code] if code else []
    issues: list[str] = []
    in_issues = False
    for line in text.split("\n"):
        s = line.strip()
        if re.match(r"^ISSUES", s, re.IGNORECASE):
            in_issues = True
            continue
        if in_issues and re.match(r"^REGENERATE", s, re.IGNORECASE):
            break
        if in_issues and (s.startswith("-") or s.startswith("*")):
            issue = s.lstrip("-*•").strip()
            if issue:
                issues.append(issue)
    if not issues:
        issues = [f"Verifier response unparseable: {text[:300]}"]
    return "ISSUES", issues


async def _invoke_converter_agent_enhance(
    spec: dict,
    eng_code: str,
    server_name: str,
    issues_context: Optional[str],
    db: Session,
    user: models.User,
) -> str:
    """Call swagger_converter (TASK A) with optional retry-issue context. Always uses the
    original engineering code as the baseline — never the previous flawed LLM output."""
    spec_text = _spec_summary(spec)
    retry_block = (
        f"\n\nPREVIOUS ATTEMPT HAD ISSUES — fix all before returning:\n{issues_context}\n"
    ) if issues_context else ""
    query = (
        f"TASK A — ENHANCE\nServer name: {server_name}\n\n"
        f"OpenAPI spec summary:\n```json\n{spec_text}\n```\n\n"
        f"Generated MCP server code to enhance:\n```python\n{eng_code}\n```\n"
        f"{retry_block}"
        "Return ONLY the enhanced Python code."
    )
    return await _invoke_converter_agent(query, db, user)


async def _invoke_converter_agent_generate(
    spec: dict,
    server_name: str,
    display_name: str,
    description: str,
    issues_context: Optional[str],
    db: Session,
    user: models.User,
) -> str:
    """Call swagger_converter (TASK B — full generation from spec) with optional retry context."""
    spec_text = json.dumps(spec, indent=2)
    if len(spec_text.encode()) > 12288:
        spec_text = spec_text.encode()[:12288].decode(errors="ignore") + "\n... (truncated)"
    retry_block = (
        f"\n\nPREVIOUS ATTEMPT HAD ISSUES — fix all before returning:\n{issues_context}\n"
    ) if issues_context else ""
    query = (
        f"TASK B — GENERATE\nServer name: {server_name}\n"
        f"Display name: {display_name or server_name}\nDescription: {description}\n\n"
        f"OpenAPI spec:\n```json\n{spec_text}\n```\n{retry_block}"
        "Return ONLY the Python code."
    )
    return await _invoke_converter_agent(query, db, user)


async def _invoke_verifier_agent(
    code: str,
    db: Session,
    user: models.User,
) -> str:
    """Invoke the swagger_verifier LLM agent directly and return its raw response."""
    from backend.services.invoke_service import run_invoke

    query = f"TASK V — VERIFY\nReview the following FastMCP server code:\n\n{code}"
    resp = await run_invoke(
        query=query,
        session_id=str(uuid.uuid4()),
        feature_id=None,
        user=user,
        db=db,
        target_agent="swagger_verifier",
    )
    return resp.response


async def _two_agent_generate_mcp(
    spec: dict,
    server_name: str,
    display_name: str,
    description: str,
    db: Session,
    user: models.User,
    detected_auth: "DetectAuthResponse | None" = None,
    max_retries: int = 2,
) -> tuple[str, str, Optional[str]]:
    """
    2-agent pipeline: engineering baseline → Agent1 enhance → Agent2 verify (with retry).

    Returns (source_code, generation_method, llm_notes).
    generation_method values:
      engineering | engineering+llm | engineering+llm+retry{n} | engineering+llm+unverified
      llm-fallback | llm-fallback+retry{n} | llm-fallback+unverified
    """
    eng_source: Optional[str] = None
    eng_error: Optional[str] = None

    # ── Phase 1: Engineering baseline ────────────────────────────────────────
    try:
        eng_source = _generate_from_openapi(spec, server_name, display_name, description, detected_auth)
    except Exception as exc:
        eng_error = str(exc)

    # ── Phase 2: Agent 1 enhance + Agent 2 verify (engineering path) ─────────
    if eng_source is not None:
        issues_context: Optional[str] = None
        best_valid: Optional[str] = None
        retries_done = 0

        _conn_error_note: Optional[str] = None

        for attempt in range(max_retries + 1):
            try:
                candidate = await _invoke_converter_agent_enhance(
                    spec, eng_source, server_name, issues_context, db, user
                )
            except Exception as exc:
                if _is_connection_error(exc):
                    _conn_error_note = (
                        "LLM enhancement skipped — could not reach the AI gateway "
                        "(connection error). Engineering-only MCP code generated successfully."
                    )
                    break  # no point retrying a connection failure
                issues_context = f"LLM enhancement attempt {attempt + 1} failed: {exc}"
                retries_done = attempt + 1
                continue

            ok, reason = _verify_generated_code(candidate)
            if not ok:
                issues_context = f"Syntax/structure check failed: {reason}"
                retries_done = attempt + 1
                continue

            best_valid = candidate

            try:
                verifier_raw = await _invoke_verifier_agent(candidate, db, user)
                verdict, payload = _parse_verifier_response(verifier_raw)
            except Exception as exc:
                if _is_connection_error(exc):
                    # Verifier unreachable — accept syntactically valid candidate as-is
                    suffix = f"+retry{retries_done}" if retries_done > 0 else ""
                    return candidate, f"engineering+llm{suffix}", (
                        "Verifier skipped — could not reach the AI gateway (connection error)."
                    )
                verdict, payload = "ISSUES", [f"Verifier call failed: {exc}"]

            if verdict == "VERIFIED":
                source = payload[0] if payload and payload[0] else candidate
                ok2, _ = _verify_generated_code(source)
                if not ok2:
                    source = candidate
                suffix = f"+retry{retries_done}" if retries_done > 0 else ""
                return source, f"engineering+llm{suffix}", None

            issues_context = "\n".join(f"- {i}" for i in payload)
            retries_done = attempt + 1

        # Exhausted retries (or broke out on connection error)
        final = best_valid if best_valid else eng_source
        method = "engineering+llm+unverified" if best_valid else "engineering"
        if _conn_error_note:
            note = _conn_error_note
        elif retries_done > 0:
            note = f"LLM verifier could not approve after {retries_done} attempt(s). Last issue: {issues_context}"
        else:
            note = None
        return final, method, note

    # ── Phase 3: LLM fallback (engineering failed) ────────────────────────────
    issues_context = None
    best_valid = None
    retries_done = 0

    for attempt in range(max_retries + 1):
        try:
            candidate = await _invoke_converter_agent_generate(
                spec, server_name, display_name, description, issues_context, db, user
            )
        except Exception as exc:
            if _is_connection_error(exc):
                raise HTTPException(
                    503,
                    f"Could not reach the AI gateway (connection error). "
                    f"Engineering-only code generation also failed: {eng_error}. "
                    f"Please try again later.",
                )
            raise HTTPException(
                500,
                f"Engineering failed ({eng_error}) and LLM generation also failed: {exc}",
            )

        ok, reason = _verify_generated_code(candidate)
        if not ok:
            issues_context = f"Syntax/structure check failed: {reason}"
            retries_done = attempt + 1
            best_valid = candidate
            continue

        best_valid = candidate

        try:
            verifier_raw = await _invoke_verifier_agent(candidate, db, user)
            verdict, payload = _parse_verifier_response(verifier_raw)
        except Exception as exc:
            if _is_connection_error(exc):
                suffix = f"+retry{retries_done}" if retries_done > 0 else ""
                return candidate, f"llm-fallback{suffix}", (
                    "Verifier skipped — could not reach the AI gateway (connection error)."
                )
            verdict, payload = "ISSUES", [f"Verifier call failed: {exc}"]

        if verdict == "VERIFIED":
            source = payload[0] if payload and payload[0] else candidate
            ok2, _ = _verify_generated_code(source)
            if not ok2:
                source = candidate
            suffix = f"+retry{retries_done}" if retries_done > 0 else ""
            return source, f"llm-fallback{suffix}", None

        issues_context = "\n".join(f"- {i}" for i in payload)
        retries_done = attempt + 1

    # Exhausted retries on LLM fallback path
    if best_valid is None:
        raise HTTPException(
            500,
            f"Both engineering and LLM generation failed. Engineering error: {eng_error}",
        )
    ok, _ = _verify_generated_code(best_valid)
    if not ok:
        raise HTTPException(
            500,
            f"Engineering failed ({eng_error}) and all LLM attempts produced syntactically invalid code.",
        )
    note = f"Verifier could not approve after {retries_done} attempt(s). Last issues: {issues_context}"
    return best_valid, "llm-fallback+unverified", note


async def _ai_only_generate_mcp(
    spec: dict,
    server_name: str,
    display_name: str,
    description: str,
    db: Session,
    user: models.User,
    max_retries: int = 2,
) -> tuple[str, str, Optional[str]]:
    """
    Pure AI pipeline (no engineering baseline): Agent1 generates from spec (TASK B),
    Agent2 verifies, retry loop on issues.

    Used by the 'Swagger to MCP' feature (query box / external API).

    Returns (source_code, generation_method, llm_notes).
    generation_method values: llm | llm+retry{n} | llm+unverified
    """
    issues_context: Optional[str] = None
    best_valid: Optional[str] = None
    retries_done = 0

    for attempt in range(max_retries + 1):
        try:
            candidate = await _invoke_converter_agent_generate(
                spec, server_name, display_name, description, issues_context, db, user
            )
        except Exception as exc:
            if _is_connection_error(exc):
                raise HTTPException(
                    503,
                    "Could not reach the AI gateway (connection error). "
                    "Please check your network connection and try again.",
                )
            raise HTTPException(500, f"LLM generation failed: {exc}")

        ok, reason = _verify_generated_code(candidate)
        if not ok:
            issues_context = f"Syntax/structure check failed: {reason}"
            retries_done = attempt + 1
            best_valid = candidate
            continue

        best_valid = candidate

        try:
            verifier_raw = await _invoke_verifier_agent(candidate, db, user)
            verdict, payload = _parse_verifier_response(verifier_raw)
        except Exception as exc:
            if _is_connection_error(exc):
                suffix = f"+retry{retries_done}" if retries_done > 0 else ""
                return candidate, f"llm{suffix}", (
                    "Verifier skipped — could not reach the AI gateway (connection error). "
                    "Code passed syntax checks and is ready to use."
                )
            verdict, payload = "ISSUES", [f"Verifier call failed: {exc}"]

        if verdict == "VERIFIED":
            source = payload[0] if payload and payload[0] else candidate
            ok2, _ = _verify_generated_code(source)
            if not ok2:
                source = candidate
            suffix = f"+retry{retries_done}" if retries_done > 0 else ""
            return source, f"llm{suffix}", None

        issues_context = "\n".join(f"- {i}" for i in payload)
        retries_done = attempt + 1

    # Exhausted retries
    if best_valid is None:
        raise HTTPException(500, "LLM generation failed to produce any output.")
    ok, _ = _verify_generated_code(best_valid)
    if not ok:
        raise HTTPException(500, "All LLM attempts produced syntactically invalid code.")
    note = f"LLM verifier could not approve after {retries_done} attempt(s). Last issue: {issues_context}"
    return best_valid, "llm+unverified", note


# ── Swagger fetch helpers ─────────────────────────────────────────────────────

_SPEC_PATHS = [
    "/swagger/v1/swagger.json",
    "/openapi.json",
    "/swagger.json",
    "/v2/swagger.json",
    "/v3/openapi.json",
    "/api/v3/openapi.json",
    "/api-docs",
    "/v2/api-docs",
    "/v3/api-docs",
    "/swagger/doc.json",
    "/api/swagger.json",
    "/api/openapi.json",
]


def _is_html(text: str) -> bool:
    t = text.lstrip()
    return t.startswith("<!") or t.lower().startswith("<html")


def _extract_spec_url(text: str, base: str) -> Optional[str]:
    """Pull a spec URL out of HTML or JS text."""
    from urllib.parse import urljoin
    # defaultDefinitionUrl = "..." (swagger-initializer.js style)
    m = re.search(r'defaultDefinitionUrl\s*=\s*["\']([^"\']+)["\']', text)
    if m:
        found = m.group(1)
        return found if found.startswith("http") else urljoin(base, found)
    # SwaggerUIBundle({ url: "..." }) or url: '...'
    m = re.search(r'["\s,{(]url\s*:\s*["\']([^"\']+\.(?:json|yaml|yml))["\']', text, re.IGNORECASE)
    if m:
        found = m.group(1)
        return found if found.startswith("http") else urljoin(base, found)
    # <link rel="...swagger..." href="...">
    m = re.search(r'href=["\']([^"\']*(?:swagger|openapi)[^"\']*\.(?:json|yaml|yml))["\']', text, re.IGNORECASE)
    if m:
        found = m.group(1)
        return found if found.startswith("http") else urljoin(base, found)
    return None


def _extract_initializer_url(html: str, base: str) -> Optional[str]:
    """Return the absolute URL of swagger-initializer.js if referenced in HTML."""
    from urllib.parse import urljoin
    m = re.search(r'src=["\']([^"\']*swagger-initializer\.js[^"\']*)["\']', html, re.IGNORECASE)
    if not m:
        return None
    src = m.group(1)
    return src if src.startswith("http") else urljoin(base, src)


def _parse_spec(raw: str) -> dict:
    try:
        result = json.loads(raw)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass
    try:
        import yaml  # type: ignore
        result = yaml.safe_load(raw)
        if isinstance(result, dict):
            return result
    except Exception:
        pass
    raise HTTPException(400, "Could not parse spec as JSON or YAML.")


def _build_auth_headers(data: SwaggerImportRequest) -> dict:
    """Build HTTP headers for the configured auth type."""
    if data.auth_type == "bearer" and data.auth_token:
        return {"Authorization": f"Bearer {data.auth_token}"}
    if data.auth_type == "apikey" and data.auth_header_value:
        name = (data.auth_header_name or "X-API-Key").strip()
        return {name: data.auth_header_value}
    if data.auth_type == "basic" and data.auth_username:
        creds = base64.b64encode(
            f"{data.auth_username}:{data.auth_password or ''}".encode()
        ).decode()
        return {"Authorization": f"Basic {creds}"}
    return {}


_HTTP_CLIENT_KWARGS = {"verify": False, "follow_redirects": True}


async def _fetch_spec_text(url: str, auth_headers: dict | None = None) -> str:
    """Fetch spec text, auto-following Swagger UI HTML pages to their JSON spec."""
    from urllib.parse import urlparse
    headers = auth_headers or {}

    async def _get(u: str) -> Optional[str]:
        """GET u; return text on 2xx non-HTML, else None."""
        try:
            async with httpx.AsyncClient(timeout=15.0, **_HTTP_CLIENT_KWARGS) as client:
                r = await client.get(u, headers=headers)
                if r.status_code == 200 and not _is_html(r.text):
                    return r.text
        except Exception:
            pass
        return None

    try:
        async with httpx.AsyncClient(timeout=15.0, **_HTTP_CLIENT_KWARGS) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            raw = resp.text
    except Exception as exc:
        raise HTTPException(400, f"Failed to fetch URL: {exc}") from exc

    if not _is_html(raw):
        return raw

    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    # 1. Try spec URL embedded directly in the HTML
    spec_url = _extract_spec_url(raw, base)
    if spec_url:
        text = await _get(spec_url)
        if text:
            return text

    # 2. Fetch swagger-initializer.js and extract the URL from there
    init_url = _extract_initializer_url(raw, base)
    if init_url:
        try:
            async with httpx.AsyncClient(timeout=10.0, **_HTTP_CLIENT_KWARGS) as client:
                r = await client.get(init_url)
                if r.status_code == 200:
                    spec_url = _extract_spec_url(r.text, base)
                    if spec_url:
                        text = await _get(spec_url)
                        if text:
                            return text
        except Exception:
            pass

    # 3. Probe common spec paths on the same host
    for path in _SPEC_PATHS:
        text = await _get(base + path)
        if text:
            return text

    raise HTTPException(
        400,
        f"The URL returned a Swagger UI page but the spec could not be located automatically. "
        f"Please provide the direct JSON/YAML spec URL (e.g. {base}/v2/swagger.json)."
    )


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("", response_model=List[McpServer])
async def list_mcp_servers():
    servers: List[McpServer] = []
    if not os.path.isdir(_MCP_DIR):
        return servers
    for entry in sorted(os.listdir(_MCP_DIR)):
        server_dir = os.path.join(_MCP_DIR, entry)
        if not os.path.isdir(server_dir):
            continue
        script = os.path.join(server_dir, "server.py")
        parsed = _parse_server_file(script) if os.path.isfile(script) else None
        if parsed is None:
            parsed = {"server_name": entry, "module_doc": "", "tools": []}
        meta = _load_metadata(server_dir)
        servers.append(_build_server(entry, parsed, meta))
    return servers


@router.post("", response_model=McpServer, status_code=201)
async def create_mcp_server(data: McpServerCreate):
    if not re.match(r"^[a-z][a-z0-9_-]*$", data.name):
        raise HTTPException(400, "Name must start with a letter and use only lowercase letters, digits, underscores, and hyphens.")
    server_dir = os.path.join(_MCP_DIR, data.name)
    if os.path.exists(server_dir):
        raise HTTPException(409, f"Server '{data.name}' already exists.")
    os.makedirs(server_dir, exist_ok=True)
    with open(os.path.join(server_dir, "server.py"), "w", encoding="utf-8") as f:
        f.write(_server_template(data.name, data.display_name, data.description))
    with open(os.path.join(server_dir, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"display_name": data.display_name, "description": data.description}, f, indent=2)
    return McpServer(name=data.name, display_name=data.display_name,
                     description=data.description, tool_count=0, tools=[])


def _extract_tool_names(source: str) -> List[str]:
    """Parse tool function names from generated MCP server source."""
    tool_names: List[str] = []
    try:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                is_tool = any(
                    isinstance(d, ast.Call)
                    and isinstance(d.func, ast.Attribute)
                    and d.func.attr == "tool"
                    for d in node.decorator_list
                )
                if is_tool:
                    tool_names.append(node.name)
    except Exception:
        pass
    return tool_names


@router.post("/preview-from-swagger", response_model=SwaggerPreviewResponse)
async def preview_from_swagger(
    data: SwaggerImportRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if not data.url and not data.spec:
        raise HTTPException(400, "Either 'url' or 'spec' is required.")

    auth_headers = _build_auth_headers(data)
    if data.url:
        raw = await _fetch_spec_text(data.url, auth_headers)
    else:
        raw = data.spec or ""

    spec = _parse_spec(raw)
    if not isinstance(spec, dict) or "paths" not in spec:
        raise HTTPException(400, "Invalid OpenAPI spec: 'paths' object not found.")

    detected = _detect_auth_from_spec(spec)

    # ── 2-agent pipeline: engineering → Agent1 enhance → Agent2 verify ───────
    source, generation_method, llm_notes = await _two_agent_generate_mcp(
        spec=spec,
        server_name=data.name,
        display_name=data.display_name,
        description=data.description,
        db=db,
        user=user,
        detected_auth=detected,
    )

    tool_names = _extract_tool_names(source)

    return SwaggerPreviewResponse(
        source_code=source,
        tool_count=len(tool_names),
        tool_names=tool_names,
        detected_auth_type=detected.auth_type,
        detected_auth_header_name=detected.header_name,
        detected_auth_message=detected.message,
        generation_method=generation_method,
        llm_notes=llm_notes,
    )


@router.post("/detect-swagger-auth", response_model=DetectAuthResponse)
async def detect_swagger_auth(data: SwaggerDetectRequest):
    """Detect authentication scheme from a Swagger/OpenAPI spec without full generation."""
    if not data.url and not data.spec:
        raise HTTPException(400, "Either 'url' or 'spec' is required.")
    if data.url:
        try:
            raw = await _fetch_spec_text(data.url)
        except HTTPException:
            return DetectAuthResponse(auth_type="none", message="Could not fetch spec — check URL or add auth credentials")
    else:
        raw = data.spec or ""
    try:
        spec = _parse_spec(raw)
    except HTTPException:
        return DetectAuthResponse(auth_type="none", message="Could not parse spec")
    return _detect_auth_from_spec(spec)


@router.put("/{name}", response_model=McpServer)
async def update_mcp_server(name: str, data: McpServerUpdate):
    server_dir = os.path.join(_MCP_DIR, name)
    if not os.path.isdir(server_dir):
        raise HTTPException(404, f"Server '{name}' not found.")
    with open(os.path.join(server_dir, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"display_name": data.display_name, "description": data.description}, f, indent=2)
    script = os.path.join(server_dir, "server.py")
    parsed = _parse_server_file(script) if os.path.isfile(script) else None
    if parsed is None:
        parsed = {"server_name": name, "module_doc": "", "tools": []}
    return McpServer(
        name=parsed["server_name"] or name,
        display_name=data.display_name,
        description=data.description,
        tool_count=len(parsed["tools"]),
        tools=[McpTool(**t) for t in parsed["tools"]],
    )


@router.delete("/{name}", status_code=204)
async def delete_mcp_server(name: str):
    server_dir = os.path.join(_MCP_DIR, name)
    if not os.path.isdir(server_dir):
        raise HTTPException(404, f"Server '{name}' not found.")
    shutil.rmtree(server_dir)


class McpSourceContent(BaseModel):
    content: str


@router.get("/{name}/source", response_model=McpSourceContent)
async def get_mcp_source(name: str):
    script = os.path.join(_MCP_DIR, name, "server.py")
    if not os.path.isfile(script):
        raise HTTPException(404, f"server.py not found for '{name}'.")
    with open(script, "r", encoding="utf-8") as f:
        return McpSourceContent(content=f.read())


@router.put("/{name}/source", response_model=McpServer)
async def save_mcp_source(name: str, data: McpSourceContent):
    server_dir = os.path.join(_MCP_DIR, name)
    if not os.path.isdir(server_dir):
        raise HTTPException(404, f"Server '{name}' not found.")
    script = os.path.join(server_dir, "server.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(data.content)
    parsed = _parse_server_file(script) or {"server_name": name, "module_doc": "", "tools": []}
    meta = _load_metadata(server_dir)
    return _build_server(name, parsed, meta)
