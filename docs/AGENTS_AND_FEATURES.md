# Agents, Workflows, and Features

This document explains the three-layer AI configuration system that powers AgentIQ.

---

## Concepts

### Agent (`agent_prompts` table)

An **agent** is a named LLM configuration: a system prompt, a role, and a set of MCP tool servers it can access. At runtime, `backend/agent.py` builds a Google ADK `Agent` object from the database row.

Key properties:
- `agent_name` — unique identifier, matches the `name=` passed to `Agent()`
- `instruction` — full system prompt (concatenation of editable sections)
- `sections` — JSON array of prompt sections; editable in the Configurations UI
- `mcp_server_names` — JSON array of MCP server directory names; controls which tools the agent can call
- `is_deletable = false` — marks system agents that the UI and API refuse to delete

### Workflow (`workflows` table)

A **workflow** is a multi-agent arrangement: one orchestrator agent that routes tasks to one or more specialist agents. Currently supported for future extensibility; most features use a single agent directly.

Key properties:
- `orchestrator_agent_name` — routes and synthesises
- `specialist_agent_names` — JSON array of agent names that handle sub-tasks

### Feature (`ai_features` table)

A **feature** is the user-facing entry point. Each feature resolves to either an agent or a workflow. Features appear as tabs or options in the query UI.

Key properties:
- `name` — display name (e.g. "Query", "Swagger to MCP")
- `feature_code` — stable slug for external API calls (e.g. `"swagger_to_mcp"`)
- `feature_type` — `"agent"` (calls `agent_name` directly) or `"workflow"` (runs `workflow_id`)
- `is_deletable = false` — marks system features the UI and API refuse to delete

---

## How `run_invoke()` Works

`backend/services/invoke_service.py` contains the core agent execution logic. Every
invocation path — UI query, Swagger→MCP conversion, external API — calls `run_invoke()`.

```
run_invoke(query, session_id, feature_id, user, db)
     │
     ├── Resolve agent name
     │     if feature_id → look up AIFeature → get agent_name (or workflow)
     │     default: "query_agent"
     │
     ├── Get or build ADK Runner (_get_runner)
     │     checks agent_state.runners cache first
     │     on miss: calls create_agent_for(agent_name, db)
     │          → loads AgentPrompt from DB
     │          → builds McpToolset from mcp_server_names
     │          → returns Agent(name, instruction, tools)
     │
     ├── Run ADK session (LiteLLM → local Ollama)
     │     InMemorySessionService manages conversation state by session_id
     │     Streams events until final response
     │
     ├── Collect tool execution events
     │     records each tool call name + duration_ms + status
     │
     ├── Persist QueryRecord to DB
     │     (session_id, user_id, query, response, tools_executed, agent_name, feature_id)
     │
     └── Return InvokeResponse
```

### Caching

Runners are cached in `backend/agent_state.py` (`dict[str, Runner]`). A runner is built once per agent name per process lifetime. Restarting the backend resets the cache, which picks up any prompt changes from the DB.

### Session Continuity

`InMemorySessionService` is a singleton in `agent_state.py`. Sessions are keyed by `(app_name, user_id, session_id)`. Pass the same `session_id` across multiple `/api/invoke` calls for multi-turn context. Pass a new UUID for a fresh conversation.

---

## Seeded System Entities

These are created (or refreshed) on every startup by `backend/seed.py`. They cannot be deleted via the UI or API.

### `query_agent` (agent)

- **Role:** standalone
- **MCP servers:** `["employee_services", "claims_management"]`
- **`is_deletable`:** `true` (user can delete and recreate)
- **Purpose:** Default agent for the Query feature; has access to all domain MCP tools

### `swagger_converter` (agent)

- **Role:** standalone
- **MCP servers:** `[]` (no MCP tools — pure code generation via LLM)
- **`is_deletable`:** `false` (system agent, cannot be deleted)
- **Purpose:** Converts Swagger/OpenAPI specs to FastMCP Python server code
- **Prompt modes:**
  - TASK A — ENHANCE: receives existing code + spec summary → improves quality
  - TASK B — GENERATE: receives spec only → generates code from scratch

### `Query` (feature)

- **`feature_code`:** *(none set)*
- **`feature_type`:** `agent`
- **`agent_name`:** `query_agent`
- **`is_deletable`:** `true`
- **Purpose:** Default tab in the query UI

### `Swagger to MCP` (feature)

- **`feature_code`:** `swagger_to_mcp`
- **`feature_type`:** `agent`
- **`agent_name`:** `swagger_converter`
- **`is_deletable`:** `false`
- **Purpose:** Used internally by the Add Server page and callable externally

---

## Adding a New Agent

1. Insert a row into `agent_prompts` (via Configurations UI or `seed.py`).
2. Set `mcp_server_names` to a JSON array of directory names under `mcp_servers/`.
3. Create a matching `AIFeature` row pointing to the new agent.
4. The next invocation builds and caches a Runner for that agent.

No code changes needed for new agents — the factory in `agent.py` is generic.

---

## External API Access

Any feature with a `feature_code` can be called from external systems using a
long-lived API token (JWT with `type: api_token` claim).

### Setup

1. Log in to the UI and open **Settings → API Tokens**.
2. Click **Create Token** to generate a long-lived JWT.
3. Copy the token — it is only shown once.

### Call

```bash
curl -X POST http://localhost:8000/api/external/invoke \
  -H "Authorization: Bearer <API_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "feature_code": "swagger_to_mcp",
    "user_input": "Generate a FastMCP server from ...",
    "session_id": "optional-for-multi-turn"
  }'
```

### Token Revocation

API tokens are stored in `user_api_tokens` by their `jti` claim. Deleting the row
(via UI or `DELETE /api/api-tokens/{jti}`) immediately revokes the token.

---

## Configurations UI

The **Configurations** page (`frontend/.../pages/configurations/`) manages:

| Tab | Manages |
|-----|---------|
| Agents | View/edit agent prompts by section, see MCP server bindings |
| Features | Create/edit/delete features, link to agents or workflows |
| Workflows | Create/edit multi-agent workflows |
| MCP Servers | View/edit/delete MCP servers, add from Swagger |

Non-deletable entities (`is_deletable = false`) show a lock icon and have delete controls disabled.

---

## Implementation Files

| File | Responsibility |
|------|----------------|
| `backend/agent.py` | `create_agent_for()` — builds ADK Agent from DB row |
| `backend/agent_state.py` | Runner cache + InMemorySessionService singleton |
| `backend/services/invoke_service.py` | `run_invoke()` — the single execution path |
| `backend/routers/invoke_router.py` | `POST /api/invoke` — UI invocation |
| `backend/routers/external_router.py` | `POST /api/external/invoke` — external API |
| `backend/routers/agent_router.py` | CRUD for agent prompts |
| `backend/routers/feature_router.py` | CRUD for features |
| `backend/routers/workflow_router.py` | CRUD for workflows |
| `backend/routers/api_token_router.py` | Token creation and revocation |
| `backend/models.py` | `AgentPrompt`, `AIFeature`, `Workflow`, `UserApiToken` ORM models |
| `backend/seed.py` | Seeds all system agents and features on startup |
