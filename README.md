# AgentIQ

Full-stack AI assistant for natural language querying of employee, benefits, and claims data. Uses Google ADK agents, FastMCP tool servers, and a local **Ollama** model (via LiteLLM) for inference.

---

## Architecture

```text
Browser (Angular 17)
    │
    ▼ /api/* (proxied)
FastAPI (backend/)
    ├── JWT auth          — login, token validation
    ├── invoke_router     — POST /api/invoke (main query entry)
    ├── external_router   — POST /api/external/invoke (API token auth)
    ├── agent_router      — CRUD for agent prompts
    ├── feature_router    — CRUD for AI features
    ├── workflow_router   — CRUD for multi-agent workflows
    ├── mcp_router        — MCP server management + Swagger→MCP conversion
    ├── history_router    — query record history
    ├── users_router      — user management (admin only)
    ├── analytics_router  — usage stats
    └── api_token_router  — long-lived API token management
         │
         ▼ run_invoke()
    ADK Agent (Google ADK Runner)
         │
         ▼ MCP tools (stdio subprocesses)
    mcp_servers/
        ├── employee_services/server.py   — employee, benefits, payroll APIs
        └── claims_management/server.py   — policy, claims APIs
```

---

## Project Structure

```text
adk-multi-source-mcp/
├── backend/
│   ├── main.py              — FastAPI entry (init DB, seed, mount routers)
│   ├── database.py          — SQLAlchemy engine + SessionLocal + Base
│   ├── models.py            — ORM models (User, AgentPrompt, Workflow, AIFeature, QueryRecord, UserApiToken)
│   ├── schemas.py           — Pydantic request/response schemas
│   ├── auth.py              — JWT + bcrypt + API token auth
│   ├── agent.py             — ADK agent factory (auto-discovers mcp_servers/)
│   ├── agent_state.py       — Shared Runner cache + InMemorySessionService
│   ├── seed.py              — DB migrations + seed data (users, agents, features)
│   ├── routers/
│   │   ├── auth_router.py      — POST /api/auth/token, GET /api/auth/me
│   │   ├── invoke_router.py    — POST /api/invoke
│   │   ├── external_router.py  — POST /api/external/invoke (API token auth)
│   │   ├── agent_router.py     — GET/PUT /api/agent (prompt management)
│   │   ├── feature_router.py   — CRUD /api/features
│   │   ├── workflow_router.py  — CRUD /api/workflows
│   │   ├── mcp_router.py       — GET/POST/DELETE /api/mcp + /api/mcp/preview-from-swagger
│   │   ├── history_router.py   — GET/DELETE /api/history
│   │   ├── users_router.py     — GET/POST/PUT/DELETE /api/users (admin)
│   │   ├── analytics_router.py — GET /api/analytics
│   │   └── api_token_router.py — GET/POST/DELETE /api/api-tokens
│   └── services/
│       └── invoke_service.py   — run_invoke() — core agent execution shared by all invoke paths
│
├── frontend/
│   ├── angular.json / tsconfig*.json / package.json
│   ├── proxy.conf.json           — proxies /api → localhost:8000
│   └── src/
│       ├── index.html / main.ts / styles.scss
│       ├── environments/environment.ts
│       └── app/
│           ├── app.config.ts / app.routes.ts / app.component.ts
│           ├── pages/
│           │   ├── login/           — centered login card (AgentIQ branding)
│           │   ├── dashboard/       — main query UI (sidebar + header + tabs)
│           │   └── configurations/  — agent/feature/MCP server management, Swagger→MCP
│           ├── components/
│           │   ├── header/          — title, refresh, user avatar, logout
│           │   ├── sidebar/         — icon-only dark nav sidebar
│           │   ├── query-box/       — textarea + submit + result/tools panel
│           │   └── query-history/   — paginated history table with expand
│           └── services/
│               ├── auth.service.ts  — login, logout, token storage, currentUser signal
│               └── query.service.ts — invoke, getHistory, deleteRecord, previewFromSwagger, MCP CRUD
│
├── mcp_servers/
│   ├── employee_services/server.py  — FastMCP server: employee, benefits, payroll
│   └── claims_management/server.py  — FastMCP server: policy, claims
│
├── tests/
│   └── test.md         — manual test scenarios (curl + PowerShell)
├── docs/
│   ├── SWAGGER_TO_MCP.md       — two-phase Swagger→MCP pipeline documentation
│   └── AGENTS_AND_FEATURES.md  — agent/workflow/feature architecture
├── db.md               — database schema reference
├── .env                — environment variables (not committed)
├── env.example         — environment variable template
├── requirements.txt    — Python dependencies
├── run_local.ps1       — PowerShell script to start backend + frontend
├── CLAUDE.md           — Claude Code context and project instructions
└── README.md
```

---

## Setup

### Prerequisites

- Python 3.12+
- Node.js 18+ (for Angular frontend)
- [Ollama](https://ollama.com) running locally with a tool-calling model pulled (e.g. `ollama pull gpt-oss`)

### Install Dependencies

```powershell
pip install -r requirements.txt
cd frontend; npm install
```

### Environment Variables

Copy `env.example` to `.env` and fill in all values. Key groups:

| Group | Variables |
|-------|-----------|
| LLM (Ollama) | `OLLAMA_MODEL`, `OLLAMA_API_BASE` |
| Employee | `EMPLOYEE_API_BASE`, `BENEFITS_API_BASE`, `PAYROLL_API_BASE`, `EMPLOYEE_SVC_API_TOKEN` |
| Claims | `CLAIMS_API_BASE`, `POLICY_API_BASE`, `CLAIMS_SVC_API_TOKEN` |

### Run

```powershell
# Backend (http://localhost:8000)
python -m uvicorn backend.main:app --reload --port 8000

# Frontend (http://localhost:4200)
cd frontend; npm start

# Or use the convenience script:
.\run_local.ps1
```

**Default login (email):** `sambeet@live.com` / `Consultant@123` (admin: `admin@gmail.com` / `Admin@123`)

Swagger UI: <http://localhost:8000/docs>

---

## API Endpoints

All endpoints except `/api/auth/token` and `/health` require `Authorization: Bearer <JWT>`.

### Auth

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/token` | Login (form: username + password) — returns JWT |
| GET | `/api/auth/me` | Current user info |

### Query Invocation

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/invoke` | Natural language query via selected feature |
| POST | `/api/external/invoke` | Same as above, authenticated via long-lived API token |

### Query History

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/history` | Paginated query history |
| GET | `/api/history/{id}` | Single query record |
| DELETE | `/api/history/{id}` | Delete a query record |

### Agent Management

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/agent` | List all agents |
| GET | `/api/agent/{agent_name}` | Get agent prompt + sections |
| PUT | `/api/agent/{agent_name}` | Update editable sections |

### Feature Management

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/features` | List all AI features |
| GET | `/api/features/{id}` | Get a feature |
| POST | `/api/features` | Create a feature |
| PUT | `/api/features/{id}` | Update a feature |
| DELETE | `/api/features/{id}` | Delete a feature (unless `is_deletable=false`) |

### Workflow Management

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/workflows` | List workflows |
| POST | `/api/workflows` | Create a workflow |
| PUT | `/api/workflows/{id}` | Update a workflow |
| DELETE | `/api/workflows/{id}` | Delete a workflow |

### MCP Server Management

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/mcp/servers` | List discovered MCP servers + tools |
| POST | `/api/mcp/servers` | Create a new MCP server stub |
| PUT | `/api/mcp/servers/{name}` | Update server metadata |
| DELETE | `/api/mcp/servers/{name}` | Delete a server directory |
| POST | `/api/mcp/servers/{name}/code` | Write server source code |
| GET | `/api/mcp/servers/{name}/code` | Read server source code |
| POST | `/api/mcp/preview-from-swagger` | Convert Swagger spec → MCP code (two-phase pipeline) |
| POST | `/api/mcp/import-from-swagger` | Import + save MCP server from Swagger |

### Users & API Tokens

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/users` | List users (admin only) |
| POST | `/api/users` | Create user (admin only) |
| PUT | `/api/users/{id}` | Update user (admin only) |
| DELETE | `/api/users/{id}` | Delete user (admin only) |
| GET | `/api/api-tokens` | List your API tokens |
| POST | `/api/api-tokens` | Create a long-lived API token |
| DELETE | `/api/api-tokens/{jti}` | Revoke an API token |

### Analytics

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/analytics` | Usage statistics |

---

## MCP Tool Servers

### Employee Services (`mcp_servers/employee_services/server.py`)

| Tool | Method | Description |
|------|--------|-------------|
| `search_employee` | GET | Search by name, returns IDs |
| `get_employee_details` | GET | Full profile by employee ID |
| `get_employee_benefits` | GET | Benefits enrollment by ID |
| `get_payroll_info` | GET | Payroll/compensation info |
| `create_employee` | POST | Create new employee record |
| `enroll_benefits` | POST | Enroll in a benefits plan |
| `replace_employee_record` | PUT | Full replace of employee record |
| `update_employee` | PATCH | Partial update (single field) |
| `update_benefits_coverage` | PATCH | Change coverage level |
| `delete_employee` | DELETE | Deactivate employee |
| `cancel_benefits_enrollment` | DELETE | Cancel a benefits plan |

### Claims Management (`mcp_servers/claims_management/server.py`)

| Tool | Method | Description |
|------|--------|-------------|
| `search_policy` | GET | Search by policy number or holder name |
| `get_policy_details` | GET | Full policy details by ID |
| `get_claims_for_policy` | GET | List claims under a policy |
| `get_claim_details` | GET | Detailed claim info by ID |
| `create_policy` | POST | Create new insurance policy |
| `submit_claim` | POST | File a claim against a policy |
| `replace_policy` | PUT | Full replace of policy record |
| `update_policy` | PATCH | Partial update (single field) |
| `update_claim_status` | PATCH | Change claim status |
| `cancel_policy` | DELETE | Cancel/terminate a policy |
| `withdraw_claim` | DELETE | Withdraw a pending claim |

---

## Key Design Patterns

- **Feature-driven invocation**: Every query goes through a selected `AIFeature`. The feature resolves to an agent or workflow, decoupling the UI from the LLM backend.
- **Agent auto-discovery**: `backend/agent.py` scans `mcp_servers/*/server.py` at startup. New directories are picked up on restart.
- **LLM backend**: local Ollama via LiteLLM (`ollama_chat/<OLLAMA_MODEL>` at `OLLAMA_API_BASE`). The model must support tool/function calling for MCP tools to be invoked.
- **Session continuity**: Pass the same `session_id` across `/api/invoke` calls for multi-turn context.
- **Swagger→MCP pipeline**: Two-phase: deterministic engineering + LLM enhancement (via `swagger_converter` agent), with full LLM fallback. See [docs/SWAGGER_TO_MCP.md](docs/SWAGGER_TO_MCP.md).
- **External API access**: Features with a `feature_code` can be invoked externally via `POST /api/external/invoke` using a long-lived API token. See [docs/AGENTS_AND_FEATURES.md](docs/AGENTS_AND_FEATURES.md).

---

## Testing

See [tests/test.md](tests/test.md) for manual test scenarios (curl + PowerShell).

```powershell
# Run automated tests (mock API must be running first)
python -m uvicorn mock_api.server:app --port 9001
python -m pytest tests/test_api.py -v
```
