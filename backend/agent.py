"""ADK Agent Configuration
Single query_agent with direct access to all MCP tool servers.
Uses a local Ollama model served through LiteLLM.
"""

import os
import sys
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.mcp_tool import McpToolset
from mcp.client.stdio import StdioServerParameters

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MCP_SERVERS_DIR = os.path.join(BASE_DIR, "mcp_servers")
PYTHON_EXE = sys.executable


def _load_instruction(agent_name: str) -> str:
    """Load agent instruction from the database."""
    from backend.database import SessionLocal
    from backend.models import AgentPrompt
    db = SessionLocal()
    try:
        row = db.query(AgentPrompt).filter(AgentPrompt.agent_name == agent_name).first()
        return row.instruction if row else ""
    finally:
        db.close()


def _make_toolsets(server_dirs: list[str] | None = None) -> list:
    """Build MCP toolsets — scans all available server dirs when none specified."""
    if server_dirs is None:
        server_dirs = [
            d for d in os.listdir(MCP_SERVERS_DIR)
            if os.path.isdir(os.path.join(MCP_SERVERS_DIR, d))
        ] if os.path.isdir(MCP_SERVERS_DIR) else []
    toolsets = []
    for dir_name in server_dirs:
        server_script = os.path.join(MCP_SERVERS_DIR, dir_name, "server.py")
        if os.path.isfile(server_script):
            toolsets.append(
                McpToolset(
                    connection_params=StdioServerParameters(
                        command=PYTHON_EXE,
                        args=[server_script],
                        env={**os.environ},
                    )
                )
            )
    return toolsets


def _make_model() -> LiteLlm:
    """Build the LiteLLM model backed by a local Ollama server.

    OLLAMA_MODEL    — Ollama model tag (must support tool/function calling), default "llama3.1".
    OLLAMA_API_BASE — Ollama server URL, default "http://localhost:11434".
    """
    model = os.getenv("OLLAMA_MODEL", "gpt-oss")
    api_base = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
    return LiteLlm(model=f"ollama_chat/{model}", api_base=api_base)


def create_agent() -> Agent:
    """Create query_agent with direct access to all available MCP tool servers."""
    return Agent(
        name="query_agent",
        model=_make_model(),
        instruction=_load_instruction("query_agent"),
        tools=_make_toolsets(),  # auto-discovers all MCP server dirs
    )


def create_agent_for(agent_name: str, db=None) -> Agent:
    """Create an Agent for the given agent_name using its DB config."""
    import json as _json
    from backend.database import SessionLocal
    from backend.models import AgentPrompt

    close_db = db is None
    if close_db:
        db = SessionLocal()
    try:
        row = db.query(AgentPrompt).filter(AgentPrompt.agent_name == agent_name).first()
        if not row:
            return create_agent()

        instruction = row.instruction or ""

        # None  → auto-discover all servers
        # []    → no MCP tools (e.g. a pure code-generation agent)
        # [..] → specific servers only
        mcp_server_names = None
        if row.mcp_server_names is not None:
            try:
                mcp_server_names = _json.loads(row.mcp_server_names)
            except Exception:
                pass

        return Agent(
            name=agent_name,
            model=_make_model(),
            instruction=instruction,
            tools=_make_toolsets(mcp_server_names),
        )
    finally:
        if close_db:
            db.close()
