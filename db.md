# Database Reference — AgentIQ

**Engine:** SQLite (`agentiq.db`, created automatically on first startup)  
**ORM:** SQLAlchemy (declarative base in `backend/database.py`)  
**Migration strategy:** Additive `ALTER TABLE` statements run in `backend/seed.py → _run_migrations()` on every startup; safe to re-run (errors are silently swallowed).

---

## Tables

### `users`

Stores application user accounts.

| Column            | Type      | Constraints                | Description                         |
|-------------------|-----------|----------------------------|-------------------------------------|
| `id`              | INTEGER   | PK, auto-increment         |                                     |
| `email`           | VARCHAR   | UNIQUE, NOT NULL, indexed  | Login identifier                    |
| `full_name`       | VARCHAR   | NOT NULL                   |                                     |
| `role`            | VARCHAR   | default `"Consultant"`     | `"Consultant"` or `"Administrator"` |
| `hashed_password` | VARCHAR   | NOT NULL                   | bcrypt hash                         |
| `created_at`      | DATETIME  | default `now()`            |                                     |

**Seeded accounts** (inserted on first startup if absent):

| email              | full_name    | role          | password         |
|--------------------|--------------|---------------|------------------|
| `sambeet@live.com` | Sambeet Das  | Consultant    | `Consultant@123` |
| `admin@gmail.com`  | System Admin | Administrator | `Admin@123`      |

---

### `agent_prompts`

Stores the system prompt for each named ADK agent.

| Column             | Type    | Constraints        | Description                                                        |
|--------------------|---------|--------------------|--------------------------------------------------------------------|
| `id`               | INTEGER | PK, auto-increment |                                                                    |
| `agent_name`       | VARCHAR | UNIQUE, NOT NULL   | Matches the `name=` arg passed to `Agent()` in `agent.py`          |
| `instruction`      | TEXT    | NOT NULL           | Full concatenated prompt text (derived from sections)              |
| `sections`         | TEXT    | nullable           | JSON array of `PromptSection` objects (see below)                  |
| `description`      | TEXT    | nullable           | Human-readable description shown in Configurations UI              |
| `role`             | VARCHAR | default `"specialist"` | `"orchestrator"` / `"specialist"` / `"standalone"`            |
| `icon`             | VARCHAR | default `"smart_toy"` | Material Design icon name for UI display                        |
| `color`            | VARCHAR | default `"#1B4F8A"` | Hex color for UI chip/badge                                      |
| `mcp_server_names` | TEXT    | nullable           | JSON array of MCP server names this agent has access to            |
| `is_deletable`     | BOOLEAN | default `true`     | `false` = cannot be deleted via UI or API (system agents)          |

**`sections` JSON shape:**
```json
[
  { "key": "role",               "title": "Role Definition",    "content": "You are …",   "locked": false },
  { "key": "available_projects", "title": "Available Projects", "content": "AVAILABLE …", "locked": false },
  { "key": "chaining_strategy",  "title": "Chaining Strategy",  "content": "CHAINING …",  "locked": false },
  { "key": "rules",              "title": "Rules",              "content": "RULES:\n…",   "locked": false }
]
```

`instruction` is always rebuilt as `"\n\n".join(section["content"] for section in sections)`.  
`locked: true` makes a section read-only in the UI and skipped by `PUT /api/agent`.

**Seeded agents** (inserted/refreshed on every startup):

| agent_name          | role       | is_deletable | Notes                                      |
|---------------------|------------|--------------|--------------------------------------------|
| `query_agent`       | standalone | `true`       | Main agent; accesses all MCP tool servers  |
| `swagger_converter` | standalone | `false`      | System agent; converts Swagger → FastMCP   |

---

### `workflows`

Multi-agent workflow definitions (orchestrator + specialists).

| Column                    | Type     | Constraints        | Description                                           |
|---------------------------|----------|--------------------|-------------------------------------------------------|
| `id`                      | INTEGER  | PK, auto-increment |                                                       |
| `name`                    | VARCHAR  | UNIQUE, NOT NULL   | Display name                                          |
| `description`             | TEXT     | nullable           |                                                       |
| `workflow_type`           | VARCHAR  | default `"multi"`  | `"single"` or `"multi"`                               |
| `orchestrator_agent_name` | VARCHAR  | nullable           | Agent that routes tasks to specialists                |
| `specialist_agent_names`  | TEXT     | nullable           | JSON array of specialist agent names                  |
| `created_at`              | DATETIME | default `now()`    |                                                       |

---

### `ai_features`

Named capabilities shown in the UI and callable via `feature_code` from external systems.

| Column           | Type     | Constraints              | Description                                              |
|------------------|----------|--------------------------|----------------------------------------------------------|
| `id`             | INTEGER  | PK, auto-increment       |                                                          |
| `name`           | VARCHAR  | UNIQUE, NOT NULL         | Display name (e.g. "Query", "Swagger to MCP")            |
| `feature_code`   | VARCHAR  | UNIQUE, nullable, indexed | Stable identifier for external API calls               |
| `description`    | TEXT     | nullable                 |                                                          |
| `icon`           | VARCHAR  | default `"search"`       | Material Design icon name                               |
| `color`          | VARCHAR  | default `"#1B4F8A"`      | Hex color for UI chip                                   |
| `feature_type`   | VARCHAR  | default `"workflow"`     | `"agent"` or `"workflow"`                               |
| `agent_name`     | VARCHAR  | nullable                 | Agent to call when `feature_type = "agent"`             |
| `workflow_id`    | INTEGER  | nullable                 | Workflow to run when `feature_type = "workflow"`         |
| `is_active`      | BOOLEAN  | default `true`           | Hidden in UI if `false`                                 |
| `sort_order`     | INTEGER  | default `0`              | Display order in UI                                     |
| `is_deletable`   | BOOLEAN  | default `true`           | `false` = protected system feature                      |
| `created_at`     | DATETIME | default `now()`          |                                                          |

**Seeded features** (inserted/refreshed on every startup):

| name            | feature_code     | agent_name          | is_deletable | Notes                              |
|-----------------|------------------|---------------------|--------------|------------------------------------|
| `Query`         | *(none)*         | `query_agent`       | `true`       | Default query UI feature           |
| `Swagger to MCP`| `swagger_to_mcp` | `swagger_converter` | `false`      | Used by Add Server page + external |

---

### `query_records`

Persists every agent invocation for history and analytics.

| Column               | Type     | Constraints        | Description                                             |
|----------------------|----------|--------------------|---------------------------------------------------------|
| `id`                 | INTEGER  | PK, auto-increment |                                                         |
| `session_id`         | VARCHAR  | NOT NULL, indexed  | Groups multi-turn conversations                        |
| `user_id`            | INTEGER  | NOT NULL, indexed  | FK → `users.id` (logical, not enforced by SQLite)       |
| `query`              | TEXT     | NOT NULL           | Raw user query text                                     |
| `response`           | TEXT     | nullable           | Agent response text                                     |
| `tools_executed`     | TEXT     | nullable           | JSON array of `ToolExecution` objects (see below)       |
| `processing_time_ms` | FLOAT    | nullable           | Wall-clock time for the full invocation                 |
| `status`             | VARCHAR  | default `"success"` | `"success"` or `"error"`                              |
| `agent_name`         | VARCHAR  | nullable           | Agent that handled the query                            |
| `feature_id`         | INTEGER  | nullable           | FK → `ai_features.id` (logical)                         |
| `created_at`         | DATETIME | default `now()`    |                                                         |

**`tools_executed` JSON shape:**
```json
[
  { "tool_name": "search_employee",      "status": "success", "duration_ms": 142.5 },
  { "tool_name": "get_employee_benefits", "status": "success", "duration_ms":  98.1 }
]
```

---

### `user_api_tokens`

Long-lived JWT tokens for external API access (`POST /api/external/invoke`).

| Column       | Type     | Constraints        | Description                                         |
|--------------|----------|--------------------|-----------------------------------------------------|
| `id`         | INTEGER  | PK, auto-increment |                                                     |
| `user_id`    | INTEGER  | NOT NULL, indexed  | FK → `users.id` (logical)                           |
| `token_jti`  | VARCHAR  | UNIQUE, NOT NULL   | JWT ID (jti claim) — used for revocation lookup     |
| `created_at` | DATETIME | default `now()`    |                                                     |

Tokens are validated by checking `token_jti` exists in this table; deleting the row revokes the token.

---

## Schema Diagram

```
users
  id ─────────────────────────────────────────┐
  username                                     │
  email                                        │ (logical FKs,
  full_name                                    │  not enforced
  role                                         │  by SQLite)
  hashed_password                              │
  created_at                                   │
                                               │
query_records                                  │
  id                                           │
  session_id                                   │
  user_id ────────────────────────────────────►┘
  query                                        │
  response                                     ▼
  tools_executed  (JSON)              ai_features
  processing_time_ms                    id ◄──── feature_id
  status                                name
  agent_name                            feature_code
  feature_id ─────────────────────────► feature_type
  created_at                            agent_name
                                        workflow_id ──────► workflows.id
agent_prompts                           is_deletable
  id                                    ...
  agent_name  (unique)
  instruction                         workflows
  sections    (JSON)                    id
  description                           name
  role                                  workflow_type
  icon                                  orchestrator_agent_name
  color                                 specialist_agent_names (JSON)
  mcp_server_names (JSON)               created_at
  is_deletable
                                      user_api_tokens
                                        id
                                        user_id
                                        token_jti (unique)
                                        created_at
```

---

## Migrations

All migrations live in `backend/seed.py → _run_migrations()`.  
Executed as raw SQL on every startup; errors (column already exists) are silently swallowed — every statement is idempotent.

| # | Statement | Reason |
|---|-----------|--------|
| 1 | `ALTER TABLE agent_prompts ADD COLUMN sections TEXT` | Section-based prompt editing |
| 2 | `ALTER TABLE query_records ADD COLUMN agent_name TEXT` | Track which agent handled query |
| 3 | `ALTER TABLE agent_prompts ADD COLUMN description TEXT` | UI description field |
| 4 | `ALTER TABLE agent_prompts ADD COLUMN role TEXT` | Agent role taxonomy |
| 5 | `ALTER TABLE agent_prompts ADD COLUMN icon TEXT` | UI icon |
| 6 | `ALTER TABLE agent_prompts ADD COLUMN color TEXT` | UI color |
| 7 | `ALTER TABLE agent_prompts ADD COLUMN mcp_server_names TEXT` | Bind agent to specific MCP servers |
| 8 | `ALTER TABLE agent_prompts ADD COLUMN is_deletable INTEGER` | Prevent deletion of system agents |
| 9 | `ALTER TABLE query_records ADD COLUMN feature_id INTEGER` | Track feature used per query |

To add a future migration, append a new SQL string to the `migrations` list in `_run_migrations()`.

---

## File Locations

```
adk-multi-source-mcp/
  agentiq.db          ← SQLite file (git-ignored, auto-created on first run)
  backend/
    database.py       ← engine, SessionLocal, Base
    models.py         ← ORM models (all 6 tables)
    seed.py           ← _run_migrations() + all seed data
```
