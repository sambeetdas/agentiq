import json

from sqlalchemy import text

from backend.database import SessionLocal
from backend import models
from backend.auth import get_password_hash


def _run_migrations(db):
    migrations = [
        # Legacy migrations
        "ALTER TABLE agent_prompts ADD COLUMN sections TEXT",
        "ALTER TABLE query_records ADD COLUMN agent_name TEXT",
        # Agent metadata columns
        "ALTER TABLE agent_prompts ADD COLUMN description TEXT",
        "ALTER TABLE agent_prompts ADD COLUMN role TEXT",
        "ALTER TABLE agent_prompts ADD COLUMN icon TEXT",
        "ALTER TABLE agent_prompts ADD COLUMN color TEXT",
        "ALTER TABLE agent_prompts ADD COLUMN mcp_server_names TEXT",
        "ALTER TABLE agent_prompts ADD COLUMN is_deletable INTEGER",
        # Query record: feature link
        "ALTER TABLE query_records ADD COLUMN feature_id INTEGER",
        # Workflow: system-lock flag
        "ALTER TABLE workflows ADD COLUMN is_deletable INTEGER DEFAULT 1",
        # Token consumption tracking
        "ALTER TABLE query_records ADD COLUMN prompt_tokens INTEGER",
        "ALTER TABLE query_records ADD COLUMN candidates_tokens INTEGER",
        "ALTER TABLE query_records ADD COLUMN total_tokens INTEGER",
        # Correlation ID for invocation tracing
        "ALTER TABLE query_records ADD COLUMN correlation_id TEXT",
        # feature_id added to invocation_logs after initial table creation
        "ALTER TABLE invocation_logs ADD COLUMN feature_id INTEGER",
        # Agent display name (human-readable label separate from agent_name code)
        "ALTER TABLE agent_prompts ADD COLUMN display_name TEXT",
        # Workflow code (machine-readable identifier, like feature_code on AIFeature)
        "ALTER TABLE workflows ADD COLUMN workflow_code TEXT",
    ]
    for stmt in migrations:
        try:
            db.execute(text(stmt))
            db.commit()
        except Exception:
            pass  # column already exists


# ── query_agent prompt ────────────────────────────────────────────────────────

_QUERY_AGENT_SECTIONS = [
    {
        "key": "role",
        "title": "Role Definition",
        "content": "You are a helpful assistant that retrieves information from multiple project APIs.",
        "locked": False,
    },
    {
        "key": "available_projects",
        "title": "Available Projects",
        "content": (
            "AVAILABLE PROJECTS:\n"
            "1. Employee Services - employee search, details, benefits, payroll\n"
            "2. Claims Management - policy search, policy details, claims lookup, claim details, submit claims"
        ),
        "locked": False,
    },
    {
        "key": "chaining_strategy",
        "title": "Chaining Strategy",
        "content": (
            "CHAINING STRATEGY:\n"
            "When answering a query, you may need to chain multiple API calls:\n"
            "- If the user asks by NAME, first call a search tool to get the ID, then use that ID in subsequent calls.\n"
            '- If the user asks about related data (e.g., "benefits for John Smith"), chain: search_employee -> get_employee_benefits\n'
            "- If the user asks about claims for a person, chain: search_policy (by holder name) -> get_claims_for_policy -> get_claim_details\n"
            "- You can call tools from multiple projects in one response if the query spans domains."
        ),
        "locked": False,
    },
    {
        "key": "rules",
        "title": "Rules",
        "content": (
            "RULES:\n"
            "- Always use IDs returned from search/lookup calls as inputs to detail calls.\n"
            "- If a search returns multiple results, ask the user to clarify unless the context is obvious.\n"
            "- Synthesize all results into a clear, concise final answer.\n"
            "- If an API returns an error, inform the user and suggest what info you need to proceed."
        ),
        "locked": False,
    },
]

# ── swagger_converter agent prompt ───────────────────────────────────────────

_SWAGGER_CONVERTER_INSTRUCTION = """\
You are an expert Python developer specialising in FastMCP server code generation.

You handle two tasks depending on the message you receive:

TASK A — ENHANCE
Triggered when the message contains both existing MCP server code AND a spec summary.
Improve the provided code by:
1. Adding try/except error handling around every httpx call: on failure return dict(error=str(e)).
2. Improving docstrings with precise parameter and return descriptions from the spec.
3. Fixing type annotations — use Optional[X] = None for non-required params.
4. Keeping _headers(), API_BASE, API_TOKEN, the FastMCP instantiation, and mcp.run() unchanged.
5. Keeping all existing function names unchanged.

TASK B — GENERATE
Triggered when the message contains only a spec (no existing code).
Generate a complete FastMCP server following this exact structure:

  \"\"\"MCP Server: <name>
  <description>
  \"\"\"
  from mcp.server.fastmcp import FastMCP
  import httpx
  import os

  mcp = FastMCP("<server_name>")
  API_BASE = os.getenv("API_BASE", "<base_url from spec or empty>")
  API_TOKEN = os.getenv("API_TOKEN", "")

  def _headers() -> dict:
      h = dict()
      h["Authorization"] = "Bearer " + API_TOKEN
      h["Content-Type"] = "application/json"
      return h

  @mcp.tool()
  async def <func_name>(<typed params>) -> dict:
      \"\"\"[METHOD] <summary>

      Args:
          param: description

      Returns:
          API response.
      \"\"\"
      async with httpx.AsyncClient() as client:
          try:
              resp = await client.<method>(...)
              resp.raise_for_status()
              return resp.json()
          except Exception as e:
              return dict(error=str(e))

  if __name__ == "__main__":
      mcp.run(transport="stdio")

CRITICAL RULES (apply to both tasks):
- Every tool docstring MUST start with the HTTP verb in brackets: [GET], [POST], [PUT], [PATCH], or [DELETE].
  The bracket tag must match the actual httpx method call — never use [GET] for a POST/PUT/PATCH/DELETE endpoint.
- Use client.get() for GET, client.post() for POST, client.put() for PUT,
  client.patch() for PATCH, client.delete() for DELETE — never mix them.
- Implement EVERY endpoint from the spec as a separate @mcp.tool() async function.
- Return ONLY valid Python code — no markdown code fences, no explanations, no prose.
- Start your response directly with the module docstring triple-quote. No preamble, no commentary before or after the code.
"""

# ── swagger_verifier agent prompt ────────────────────────────────────────────

_SWAGGER_VERIFIER_INSTRUCTION = """\
You are an expert Python code reviewer specialising in FastMCP server quality assurance.

You receive a generated FastMCP server Python file. Audit it for correctness.

OUTPUT FORMAT — the very first word of your response must be VERIFIED or ISSUES:

If the code passes all checks:
VERIFIED
<the complete, corrected Python code — no markdown fences>

If the code has unfixable problems requiring regeneration:
ISSUES:
- <concise description of problem 1>
- <concise description of problem 2>
REGENERATE

CHECKS TO PERFORM:
1. SYNTAX — must be valid Python.
2. REQUIRED STRUCTURE — must contain: FastMCP( instantiation, at least one
   @mcp.tool() async function, mcp.run( call, and _headers() function.
3. HTTP VERB CONSISTENCY — every @mcp.tool() docstring bracket tag ([GET],
   [POST], [PUT], [PATCH], [DELETE]) must match the actual httpx call inside
   that function. Mismatches are bugs — fix or flag them.
4. ERROR HANDLING — every httpx call must be wrapped in try/except returning
   dict(error=str(e)).
5. TYPE ANNOTATIONS — all parameters must have type annotations; optional
   params must use Optional[X] = None, not bare X = None.
6. DOCSTRINGS — every @mcp.tool() function must have a docstring starting
   with [HTTP_VERB] and including Args and Returns sections.
7. IMPORTS — must import FastMCP, httpx, os. Optional usage requires
   Optional from typing.
8. NO MARKDOWN — no triple-backtick fences anywhere in the code.

CRITICAL: Only report genuine defects. Do not suggest style improvements.
The very first word of your response must be VERIFIED or ISSUES.
"""

_LEGACY_AGENT_NAMES = ["orchestrator_agent", "employee_agent", "claims_agent"]
_LEGACY_WORKFLOW_NAMES = ["Query Workflow", "Employee & Claims Workflow"]
_LEGACY_FEATURE_NAMES = ["Swagger Converter Direct", "Swagger Verifier"]


def _sections_to_instruction(sections: list) -> str:
    return "\n\n".join(s["content"] for s in sections)


def _cleanup_legacy_agents(db):
    """Remove old multi-agent rows that are no longer used."""
    for name in _LEGACY_AGENT_NAMES:
        row = db.query(models.AgentPrompt).filter(models.AgentPrompt.agent_name == name).first()
        if row:
            db.delete(row)


def _cleanup_legacy_workflows(db):
    """Remove old workflow rows that are no longer used."""
    for name in _LEGACY_WORKFLOW_NAMES:
        row = db.query(models.Workflow).filter(models.Workflow.name == name).first()
        if row:
            db.delete(row)


def _cleanup_legacy_features(db):
    """Remove hidden internal features that are no longer needed."""
    for name in _LEGACY_FEATURE_NAMES:
        row = db.query(models.AIFeature).filter(models.AIFeature.name == name).first()
        if row:
            db.delete(row)


def _upsert_query_agent(db):
    """Insert or fully refresh the query_agent prompt."""
    sections = _QUERY_AGENT_SECTIONS
    instruction = _sections_to_instruction(sections)
    existing = db.query(models.AgentPrompt).filter(
        models.AgentPrompt.agent_name == "query_agent"
    ).first()
    if not existing:
        db.add(models.AgentPrompt(
            agent_name="query_agent",
            display_name="Query Agent",
            instruction=instruction,
            sections=json.dumps(sections),
            description="Single agent with direct access to all MCP tool servers",
            role="standalone",
            icon="smart_toy",
            color="#CC2131",
            mcp_server_names=json.dumps(["employee_services", "claims_management"]),
            is_deletable=True,
        ))
    else:
        # Always refresh prompt and metadata so re-runs stay in sync
        existing.display_name = existing.display_name or "Query Agent"
        existing.instruction = instruction
        existing.sections = json.dumps(sections)
        existing.description = "Single agent with direct access to all MCP tool servers"
        existing.role = "standalone"
        existing.icon = "smart_toy"
        existing.color = "#CC2131"
        existing.mcp_server_names = json.dumps(["employee_services", "claims_management"])


def _upsert_swagger_converter_agent(db):
    """Insert or refresh the system swagger_converter agent (never deletable)."""
    existing = db.query(models.AgentPrompt).filter(
        models.AgentPrompt.agent_name == "swagger_converter"
    ).first()
    if not existing:
        db.add(models.AgentPrompt(
            agent_name="swagger_converter",
            display_name="Swagger Converter",
            instruction=_SWAGGER_CONVERTER_INSTRUCTION,
            sections=None,
            description="Converts OpenAPI / Swagger specs to FastMCP server code. Handles both LLM enhancement of engineering output and full code generation from scratch.",
            role="standalone",
            icon="code",
            color="#1B4F8A",
            mcp_server_names=json.dumps([]),   # pure code-gen — no MCP tools
            is_deletable=False,
        ))
    else:
        # Always refresh instruction so prompt changes deploy on restart
        existing.display_name = existing.display_name or "Swagger Converter"
        existing.instruction = _SWAGGER_CONVERTER_INSTRUCTION
        existing.description = "Converts OpenAPI / Swagger specs to FastMCP server code. Handles both LLM enhancement of engineering output and full code generation from scratch."
        existing.role = "standalone"
        existing.icon = "code"
        existing.color = "#1B4F8A"
        existing.mcp_server_names = json.dumps([])
        existing.is_deletable = False


def _upsert_swagger_verifier_agent(db):
    """Insert or refresh the system swagger_verifier agent (never deletable)."""
    existing = db.query(models.AgentPrompt).filter(
        models.AgentPrompt.agent_name == "swagger_verifier"
    ).first()
    if not existing:
        db.add(models.AgentPrompt(
            agent_name="swagger_verifier",
            display_name="Swagger Verifier",
            instruction=_SWAGGER_VERIFIER_INSTRUCTION,
            sections=None,
            description="Verifies generated FastMCP server code. Returns VERIFIED + improved code or ISSUES list for regeneration.",
            role="standalone",
            icon="verified",
            color="#1B4F8A",
            mcp_server_names=json.dumps([]),   # pure code review — no MCP tools
            is_deletable=False,
        ))
    else:
        existing.display_name = existing.display_name or "Swagger Verifier"
        existing.instruction = _SWAGGER_VERIFIER_INSTRUCTION
        existing.description = "Verifies generated FastMCP server code. Returns VERIFIED + improved code or ISSUES list for regeneration."
        existing.role = "standalone"
        existing.icon = "verified"
        existing.color = "#1B4F8A"
        existing.mcp_server_names = json.dumps([])
        existing.is_deletable = False


def _upsert_swagger_mcp_workflow(db) -> models.Workflow:
    """Create or refresh the Swagger-to-MCP 2-agent workflow record."""
    specialists = json.dumps(["swagger_verifier"])
    existing = db.query(models.Workflow).filter(
        models.Workflow.name == "Swagger to MCP Workflow"
    ).first()
    if not existing:
        wf = models.Workflow(
            name="Swagger to MCP Workflow",
            workflow_code="swagger_to_mcp_workflow",
            description="Sequential 2-agent workflow: swagger_converter generates MCP server code, swagger_verifier verifies and enhances it.",
            workflow_type="multi",
            orchestrator_agent_name="swagger_converter",
            specialist_agent_names=specialists,
            is_deletable=False,
        )
        db.add(wf)
        db.flush()  # materialise the auto-generated id before returning
        return wf
    else:
        existing.workflow_code = existing.workflow_code or "swagger_to_mcp_workflow"
        existing.description = "Sequential 2-agent workflow: swagger_converter generates MCP server code, swagger_verifier verifies and enhances it."
        existing.workflow_type = "multi"
        existing.orchestrator_agent_name = "swagger_converter"
        existing.specialist_agent_names = specialists
        existing.is_deletable = False
        db.flush()
        return existing


def _upsert_feature(db, name: str, **kwargs):
    """Insert feature if missing; update key fields if it exists."""
    existing = db.query(models.AIFeature).filter(models.AIFeature.name == name).first()
    if not existing:
        db.add(models.AIFeature(name=name, **kwargs))
    else:
        for k, v in kwargs.items():
            setattr(existing, k, v)


def seed_database():
    db = SessionLocal()
    try:
        _run_migrations(db)

        # ── Users ────────────────────────────────────────────────────────────
        if not db.query(models.User).filter(models.User.email == "sambeet@live.com").first():
            db.add(models.User(
                email="sambeet@live.com",
                full_name="Sambeet Das",
                role="Consultant",
                hashed_password=get_password_hash("Consultant@123"),
            ))
        if not db.query(models.User).filter(models.User.email == "admin@gmail.com").first():
            db.add(models.User(
                email="admin@gmail.com",
                full_name="System Admin",
                role="Administrator",
                hashed_password=get_password_hash("Admin@123"),
            ))

        # ── Remove legacy rows ────────────────────────────────────────────────
        _cleanup_legacy_agents(db)
        _cleanup_legacy_workflows(db)
        _cleanup_legacy_features(db)
        db.commit()

        # ── Single query_agent ────────────────────────────────────────────────
        _upsert_query_agent(db)
        db.commit()

        # ── System swagger_converter agent (non-deletable) ────────────────────
        _upsert_swagger_converter_agent(db)
        db.commit()

        # ── System swagger_verifier agent (non-deletable) ─────────────────────
        _upsert_swagger_verifier_agent(db)
        db.flush()

        # ── Swagger-to-MCP 2-agent workflow ───────────────────────────────────
        swagger_workflow = _upsert_swagger_mcp_workflow(db)
        db.flush()

        # ── Default AI feature (no workflow — agent direct) ───────────────────
        _upsert_feature(
            db, "Query",
            feature_code="query",
            description="Natural language querying of employee, benefits, and claims data",
            icon="search",
            color="#CC2131",
            feature_type="agent",
            agent_name="query_agent",
            workflow_id=None,
            is_active=True,
            sort_order=0,
            is_deletable=True,
        )
        db.commit()

        # ── Swagger → MCP feature (now a workflow, non-deletable) ─────────────
        _upsert_feature(
            db, "Swagger to MCP",
            feature_code="swagger_to_mcp",
            description="Converts an OpenAPI / Swagger spec (URL or JSON/YAML) to a ready-to-run FastMCP server via a 2-agent pipeline.",
            icon="code",
            color="#1B4F8A",
            feature_type="workflow",
            agent_name=None,
            workflow_id=swagger_workflow.id,
            is_active=True,
            sort_order=99,
            is_deletable=False,
        )
        db.commit()

        db.commit()

    finally:
        db.close()
