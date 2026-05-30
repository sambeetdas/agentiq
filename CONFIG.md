# CONFIG.md — AgentIQ Configuration Reference

Single source of truth for every configurable value, port, credential, default, role,
and toggle in the project. Compiled from `.env`, `env.example`, `backend/auth.py`,
`backend/seed.py`, `backend/agent.py`, `run_local.ps1`, and the routers.

> Scope note: `README.md` and `CLAUDE.md` describe *architecture and intent*. This file
> describes *configuration values and where they actually live in code*. Where the two
> disagree, the **"Known discrepancies"** section at the bottom records the truth as
> implemented today.

---

## 1. Ports & URLs

| Service | Port | Start command | Notes |
| ------- | ---- | ------------- | ----- |
| FastAPI backend | `8000` | `python -m uvicorn backend.main:app --reload --port 8000` | Swagger UI at `/docs`, health at `/health` |
| Angular frontend | `4200` | `cd frontend; npm start` | Proxies `/api` → `http://localhost:8000` (`frontend/proxy.conf.json`) |
| Mock API | `9001` | `python -m uvicorn mock_api.server:app --port 9001` | Fake employee/benefits/payroll/policy/claims data; `.env` points the MCP servers here |

- **CORS allow-list** (`backend/main.py`): `http://localhost:4200`, `http://localhost:4000`.
  > The frontend dev server runs on **4200**. `4000` is allowed but unused by the default setup.
- `run_local.ps1` frees ports **9001, 8000, 4200** (in that order), starts mock API →
  backend → waits on `/health` → frontend.

---

## 2. Authentication & secrets

### JWT (user login) — `backend/auth.py`
| Setting | Value | Where |
| ------- | ----- | ----- |
| `SECRET_KEY` | `agentiq-secret-key-2026-change-in-prod` | **Hardcoded — must be moved to env for production** |
| `ALGORITHM` | `HS256` | hardcoded |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` (8 hours) | hardcoded |
| Login identity | **email** | `authenticate_user()` → `get_user_by_email()` |
| JWT `sub` claim | `user.email` | `get_current_user()` resolves it via `get_user_by_email()` |
| Password hashing | bcrypt (`bcrypt.hashpw` / `checkpw`) | — |

> There is **no `username`** — accounts are identified by email only. The OAuth2 login form
> field is still literally named `username` (FastAPI requirement), but it carries the email.

### Long-lived API tokens — `backend/auth.py`
- JWT with `type = "api_key"` and a `jti`; **no expiry**.
- Validated against the `user_api_tokens` table (`token_jti`); revoking deletes the row.
- Used by `POST /api/external/invoke` (header `Authorization: Bearer <api_token>`).

### LLM inference (Ollama) — `backend/agent.py`
- Local **Ollama** served through LiteLLM: model `ollama_chat/<OLLAMA_MODEL>` at `OLLAMA_API_BASE`.
- The model **must support tool/function calling** or the MCP tools are never invoked.

### Default accounts (seeded by `backend/seed.py`)
| Login (email) | Password | `role` |
| ------------- | -------- | ------ |
| `sambeet@live.com` | `Consultant@123` | `Consultant` |
| `admin@gmail.com` | `Admin@123` | `Administrator` |

> Admin-gated areas check `role == "Administrator"` exactly.

---

## 3. Environment variables (`.env` / `env.example`)

| Group | Variable | Purpose | Required |
| ----- | -------- | ------- | -------- |
| **LLM (Ollama)** | `OLLAMA_MODEL` | Ollama model tag, must support tools (default `gpt-oss`) | optional (has default) |
| | `OLLAMA_API_BASE` | Ollama server URL (default `http://localhost:11434`) | optional (has default) |
| **Employee MCP** | `EMPLOYEE_API_BASE` | employee API base | for that server |
| | `BENEFITS_API_BASE` | benefits API base | for that server |
| | `PAYROLL_API_BASE` | payroll API base | for that server |
| | `EMPLOYEE_SVC_API_TOKEN` | bearer token for the above | for that server |
| **Claims MCP** | `CLAIMS_API_BASE` | claims API base | for that server |
| | `POLICY_API_BASE` | policy API base | for that server |
| | `CLAIMS_SVC_API_TOKEN` | bearer token for the above | for that server |

There are no derived/runtime-injected LLM env vars — `backend/agent.py` passes the model and
`api_base` straight to LiteLLM.

> **Local dev wiring:** the committed `.env` points all `*_API_BASE` vars at the mock API on
> `http://localhost:9001/...`. `env.example` ships `https://api.example.com/...` placeholders.

---

## 4. Database

- Engine: **SQLite**, file `agentiq.db` created at first backend start.
- Schema created via `Base.metadata.create_all`; then `_migrate_db()` (in `main.py`) and
  `_run_migrations()` (in `seed.py`) apply additive `ALTER TABLE` statements (idempotent —
  failures swallowed when a column already exists).
- Tables (`backend/models.py`): `users`, `agent_prompts`, `workflows`, `ai_features`,
  `query_records`, `invocation_logs`, `user_api_tokens`.
- Full column reference: see `db.md`.

### Seeded system entities (`is_deletable = false`)
| Name | Type | Code | Role / purpose |
| ---- | ---- | ---- | -------------- |
| `query_agent` | agent | — | Default NL query agent; MCP servers `["employee_services","claims_management"]` (deletable) |
| `swagger_converter` | agent | — | Generates/enhances FastMCP code (no MCP tools) |
| `swagger_verifier` | agent | — | Reviews generated FastMCP code (no MCP tools) |
| `Swagger to MCP Workflow` | workflow | `swagger_to_mcp_workflow` | Orchestrator `swagger_converter` + specialist `swagger_verifier` |
| `Query` | feature | `query` | UI Query → `query_agent` (deletable) |
| `Swagger to MCP` | feature | `swagger_to_mcp` | → `Swagger to MCP Workflow` (non-deletable) |

`mcp_server_names` semantics on an agent: `null` = auto-discover all servers, `[]` = no MCP
tools, `[...]` = only the listed servers (`backend/agent.py: create_agent_for`).

---

## 5. Agent / LLM runtime

- **LLM**: local **Ollama** through LiteLLM — `model="ollama_chat/<OLLAMA_MODEL>"`, `api_base=OLLAMA_API_BASE`
  (`backend/agent.py: _make_model`). The model must support tool/function calling.
- **MCP discovery dir**: `backend/mcp_servers/` (i.e. `MCP_SERVERS_DIR = <backend>/mcp_servers`).
  Each `*/server.py` is launched as a **stdio subprocess** using `sys.executable`, inheriting `os.environ`.
- **Runner cache** (`backend/agent_state.py`): one ADK `Runner` per agent name, shared
  `InMemorySessionService`. `query_agent` runner is warmed at startup.
- **Invoke retry**: transient connection errors retried with backoff delays `(2s, 5s)`
  (3 attempts total) — `backend/services/invoke_service.py`.
- **Token accounting**: uses Ollama `usage_metadata` when present; otherwise estimates via
  `tiktoken` (`cl100k_base`), falling back to ~4-chars-per-token. Invocation step logs truncate
  input/output to **2000 chars**.

---

## 6. Frontend configuration

- Angular **17**, standalone components, lazy-loaded routes (`frontend/src/app/app.routes.ts`):
  only `/login` and `/dashboard` are real routes; `''` and `**` redirect to `/dashboard`.
- The **dashboard is an SPA shell** that swaps internal sections via an `activeSection` signal —
  it is not router-driven. Sections: `dashboard`, `features`, `help`, `settings`,
  `configurations`*, `users`*, `token-analyzer`*  (`*` = admin-only, gated by
  `role === 'Administrator'` in `dashboard.component.ts`).
- API base: relative `/api/*`, proxied to `localhost:8000` in dev (`proxy.conf.json`).

---

## 7. Admin-only surface

| Area | Endpoint(s) / UI | Gate |
| ---- | ---------------- | ---- |
| User management | `/api/users` (CRUD), `users` section | `require_admin` / UI role check |
| Token Analyzer | `/api/token-analyzer/invocations`, `/{correlation_id}`, `/summary` | `_require_admin` (`role == "Administrator"`) |
| MCP / agent / feature config | `configurations` section | UI role check |

---

## 8. Quick start (local, end-to-end)

```powershell
# 1. Backend deps + frontend deps
pip install -r requirements.txt
cd frontend; npm install; cd ..

# 2. Start Ollama with a tool-calling model
ollama pull gpt-oss          # or set OLLAMA_MODEL to another tool-capable tag
Copy-Item env.example .env   # defaults already target local Ollama

# 3. Run everything (mock API + backend + frontend)
.\run_local.ps1
#   Mock API : http://localhost:9001
#   Backend  : http://localhost:8000  (Swagger: /docs)
#   Frontend : http://localhost:4200

# Login:  sambeet@live.com / Consultant@123   (admin: admin@gmail.com / Admin@123)
```

---

## 9. Known discrepancies (docs vs. implemented code)

1. **MCP servers live under `backend/mcp_servers/`**, not the repo-root `mcp_servers/` shown in
   `CLAUDE.md`/`README.md`. `agent.py` resolves `MCP_SERVERS_DIR` relative to `backend/`.
2. **Mock API port is `9001`** in `.env` and `run_local.ps1`; `README.md` shows `9000` in places.
3. **Undocumented-in-CLAUDE.md surfaces** that exist in code:
   `InvocationLog` model + `invocation_logs` table, the Token Analyzer router/page,
   the `swagger_verifier` agent, and the `Swagger to MCP Workflow` (Swagger→MCP is now a
   2-agent workflow, not a single agent).
4. **`SECRET_KEY` is hardcoded** in `backend/auth.py` (`...change-in-prod`). It is not read from
   the environment — production deployment must externalize it.
5. **`tiktoken` is used opportunistically** for token estimation but is **not in
   `requirements.txt`**; the code falls back to the char-heuristic when it is not installed.
```
