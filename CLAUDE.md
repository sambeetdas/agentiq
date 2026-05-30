# CLAUDE.md — AgentIQ

## What this project is

This repo contains two things:

1. **AgentIQ** — A full-stack web application for natural language querying of multi-source data (employees, benefits, claims).
   - `backend/` — FastAPI backend with SQLite, JWT auth, ADK agent, and query history.
   - `frontend/` — Angular 17 standalone-components frontend.

2. **MCP tool servers** — Domain-specific FastMCP servers consumed by the ADK agent.
   - `mcp_servers/` — Auto-discovered at startup by `backend/agent.py`.

---

## AgentIQ

### Default login

Login is by **email + password** (there is no username).

| Field    | Value               |
| -------- | ------------------- |
| Email    | `sambeet@live.com`  |
| Password | `Consultant@123`    |

Admin account: `admin@gmail.com` / `Admin@123`

### Run the backend

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

- Swagger UI: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>
- SQLite DB (`agentiq.db`) and seed data created automatically on first start.

### Run the frontend

```powershell
cd frontend
npm install
npm start   # http://localhost:4200  (proxies /api → http://localhost:8000)
```

### Convenience script

```powershell
.\run_local.ps1   # starts both backend and frontend
```

---

## Backend API endpoints

All endpoints except `/api/auth/token` and `/health` require `Authorization: Bearer <JWT>`.

### Auth

| Method | Path | Description |
| ------ | ---- | ----------- |
| POST | `/api/auth/token` | Login (form: username + password) — returns JWT |
| GET | `/api/auth/me` | Current user info |

### Query Invocation

| Method | Path | Description |
| ------ | ---- | ----------- |
| POST | `/api/invoke` | Natural language query via selected feature |
| POST | `/api/external/invoke` | Same as above — authenticated via long-lived API token |

### Query History

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/history` | Paginated query history |
| GET | `/api/history/{id}` | Single query record |
| DELETE | `/api/history/{id}` | Delete a query record |

### Agent / Feature / Workflow Management

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/agent` | List all agents |
| GET | `/api/agent/{agent_name}` | Get agent prompt + sections |
| PUT | `/api/agent/{agent_name}` | Update editable sections |
| GET | `/api/features` | List AI features |
| POST | `/api/features` | Create a feature |
| PUT | `/api/features/{id}` | Update a feature |
| DELETE | `/api/features/{id}` | Delete feature (blocked if `is_deletable=false`) |
| GET | `/api/workflows` | List workflows |
| POST | `/api/workflows` | Create a workflow |
| PUT | `/api/workflows/{id}` | Update a workflow |
| DELETE | `/api/workflows/{id}` | Delete a workflow |

### MCP Server Management

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/mcp/servers` | List all MCP servers + tools |
| POST | `/api/mcp/servers` | Create a new MCP server stub |
| PUT | `/api/mcp/servers/{name}` | Update server metadata |
| DELETE | `/api/mcp/servers/{name}` | Delete server directory |
| GET | `/api/mcp/servers/{name}/code` | Read server source code |
| POST | `/api/mcp/servers/{name}/code` | Write server source code |
| POST | `/api/mcp/preview-from-swagger` | Two-phase Swagger → MCP code generation |
| POST | `/api/mcp/import-from-swagger` | Convert + save MCP server from Swagger |

### Users, API Tokens, Analytics

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/users` | List users (admin only) |
| POST | `/api/users` | Create user (admin only) |
| PUT | `/api/users/{id}` | Update user (admin only) |
| DELETE | `/api/users/{id}` | Delete user (admin only) |
| GET | `/api/api-tokens` | List your API tokens |
| POST | `/api/api-tokens` | Create a long-lived API token |
| DELETE | `/api/api-tokens/{jti}` | Revoke an API token |
| GET | `/api/analytics` | Usage statistics |

---

## Project layout

```text
backend/
  main.py           — FastAPI entry (init DB, seed, mount all routers)
  database.py       — SQLAlchemy engine + SessionLocal + Base
  models.py         — ORM models: User, AgentPrompt, Workflow, AIFeature, QueryRecord, UserApiToken
  schemas.py        — Pydantic request/response schemas
  auth.py           — JWT auth + bcrypt + API token validation
  agent.py          — ADK Agent factory (auto-discovers mcp_servers/, Ollama via LiteLLM)
  agent_state.py    — Shared Runner cache + InMemorySessionService singleton
  seed.py           — DB migrations + seed data (users, agents, features)
  routers/
    auth_router.py       — POST /api/auth/token, GET /api/auth/me
    invoke_router.py     — POST /api/invoke
    external_router.py   — POST /api/external/invoke (API token auth)
    agent_router.py      — GET/PUT /api/agent (prompt management)
    feature_router.py    — CRUD /api/features
    workflow_router.py   — CRUD /api/workflows
    mcp_router.py        — MCP server management + Swagger→MCP pipeline
    history_router.py    — GET/DELETE /api/history
    users_router.py      — CRUD /api/users (admin only)
    analytics_router.py  — GET /api/analytics
    api_token_router.py  — GET/POST/DELETE /api/api-tokens
  services/
    invoke_service.py    — run_invoke() — core agent execution (shared by all invoke paths)

frontend/
  angular.json / tsconfig*.json / package.json
  proxy.conf.json   — proxies /api → localhost:8000
  src/
    index.html / main.ts / styles.scss
    environments/environment.ts
    app/
      app.config.ts / app.routes.ts / app.component.ts
      pages/
        login/           — Centered login card (AgentIQ branding, JWT auth)
        dashboard/       — Sidebar + header + tab bar + query-box + query-history
        configurations/  — Agent/feature/MCP server management, Swagger→MCP Add Server
      components/
        header/          — App title, refresh info, user avatar, logout
        sidebar/         — Icon-only dark sidebar (nav to dashboard + configurations)
        query-box/       — Textarea + submit + result/tools panel
        query-history/   — Paginated table of past queries (expand for detail)
        filter-panel/    — Date range + status filter dropdown
      services/
        auth.service.ts  — Login, logout, token storage, currentUser signal
        query.service.ts — invoke, getHistory, deleteRecord, previewFromSwagger, MCP CRUD
      guards/auth.guard.ts
      interceptors/auth.interceptor.ts
      models/index.ts

mcp_servers/             — MCP tool servers (auto-discovered at startup)
  employee_services/server.py
  claims_management/server.py

docs/
  SWAGGER_TO_MCP.md      — Two-phase Swagger→MCP pipeline (full technical reference)
  AGENTS_AND_FEATURES.md — Agent/workflow/feature architecture and run_invoke() flow
db.md                    — Database schema (all tables, columns, migrations, seeded data)
tests/test.md            — Manual test scenarios (PowerShell + curl)
```

---

## Key patterns

- **Feature-driven invocation**: Every query goes through a selected `AIFeature`. The feature resolves to an agent or workflow, decoupling the UI from the LLM backend. See `docs/AGENTS_AND_FEATURES.md`.
- **Agent auto-discovery**: `agent.py` scans `mcp_servers/*/server.py` at startup. New directories are picked up on restart.
- **LLM backend**: local **Ollama** via LiteLLM (`ollama_chat/<OLLAMA_MODEL>` at `OLLAMA_API_BASE`). Model must support tool/function calling for MCP tools to work.
- **Session continuity**: pass the same `session_id` across `/api/invoke` calls for multi-turn context.
- **Query persistence**: every invocation is stored as a `QueryRecord` (SQLite) with `agent_name` and `feature_id`.
- **Swagger→MCP pipeline**: two-phase: deterministic engineering + LLM enhancement (via `swagger_converter` agent), with full LLM fallback. See `docs/SWAGGER_TO_MCP.md`.
- **External API access**: features with a `feature_code` can be called from external systems via `POST /api/external/invoke` using a long-lived API token.
- **Non-deletable system entities**: `swagger_converter` agent and `Swagger to MCP` feature have `is_deletable = false`; the API and UI enforce this.
- **HTTP method detection in MCP files**: `mcp_router._parse_server_file()` reads the actual `httpx` call in each function body (not the docstring) to determine GET/POST/PUT/PATCH/DELETE.

---

## Agent / Feature system (quick reference)

```
AIFeature (feature_type="agent")
  └── agent_name → AgentPrompt
        └── mcp_server_names → mcp_servers/*/server.py

AIFeature (feature_type="workflow")
  └── workflow_id → Workflow
        ├── orchestrator_agent_name → AgentPrompt
        └── specialist_agent_names  → AgentPrompt[]
```

System agents and features (seeded by `seed.py`, `is_deletable=false`):

| Name | Type | feature_code | Purpose |
| ---- | ---- | ------------ | ------- |
| `query_agent` | agent | — | Default natural language query |
| `swagger_converter` | agent | — | LLM Swagger→MCP code generator |
| `Query` | feature | — | UI query tab → query_agent |
| `Swagger to MCP` | feature | `swagger_to_mcp` | Add Server page + external API |

---

## Color palette (UI)

| Token        | Value                    |
| ------------ | ------------------------ |
| Brand Red    | `#CC2131`                |
| Sidebar dark | `#1E2B3C`                |
| Primary blue | `#1B4F8A`                |
| Success      | `#16A34A` / bg `#DCFCE7` |
| Error        | `#EA580C` / bg `#FFF7ED` |
| Page bg      | `#F5F6F8`                |

---

## Environment variables

See `env.example` for the full list.

| Group | Variables |
| ----- | --------- |
| LLM (Ollama) | `OLLAMA_MODEL`, `OLLAMA_API_BASE` |
| Employee | `EMPLOYEE_API_BASE`, `BENEFITS_API_BASE`, `PAYROLL_API_BASE`, `EMPLOYEE_SVC_API_TOKEN` |
| Claims | `CLAIMS_API_BASE`, `POLICY_API_BASE`, `CLAIMS_SVC_API_TOKEN` |
