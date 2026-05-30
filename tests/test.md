# Test Scenarios — AgentIQ

All endpoints (except `/api/auth/token` and `/health`) require a JWT.  
The examples below use PowerShell. Replace `$TOKEN` with the value from the login step.

---

## 0. Prerequisites

```powershell
# Start mock API (separate terminal)
python -m uvicorn mock_api.server:app --port 9001

# Start backend (separate terminal)
python -m uvicorn backend.main:app --reload --port 8000

# Start frontend (separate terminal, optional for UI tests)
cd frontend; npm start
```

---

## 1. Authentication

### 1.1 Login (get JWT)

```powershell
$resp = Invoke-RestMethod -Uri http://localhost:8000/api/auth/token `
    -Method Post `
    -ContentType "application/x-www-form-urlencoded" `
    -Body "username=sambeet@live.com&password=Consultant@123"

$TOKEN = $resp.access_token
Write-Host "Token: $TOKEN"
```

### 1.2 Get current user

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/auth/me `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

Expected: `{ "email": "sambeet@live.com", "full_name": "Sambeet Das", "role": "Consultant" }`

### 1.3 Login failure

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/auth/token `
    -Method Post `
    -ContentType "application/x-www-form-urlencoded" `
    -Body "username=sambeet@live.com&password=wrongpass"
```

Expected: `401 Incorrect email or password`

---

## 2. Query Invocation

### 2.1 Simple employee search

```powershell
$body = @{ query = "Find employee John Smith"; session_id = "sess-001" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 2.2 Chained query (employee + benefits)

```powershell
$body = @{ query = "What benefits does Jane Doe have?"; session_id = "sess-001" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 2.3 Multi-turn session (follow-up)

```powershell
# First turn
$body = @{ query = "Find employee John Smith"; session_id = "sess-mt-1" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }

# Follow-up in same session
$body = @{ query = "Now show me his payroll info"; session_id = "sess-mt-1" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 2.4 Cross-domain query (employee + claims)

```powershell
$body = @{ query = "Look up Sarah Williams — show her employee profile and any insurance policies she holds"; session_id = "sess-002" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

---

## 3. Query History

### 3.1 List history (paginated)

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/history?page=1&page_size=10" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 3.2 Get single record

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/history/1 `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 3.3 Delete a record

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/history/1 -Method Delete `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

---

## 4. MCP Server Management

### 4.1 List all servers

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/mcp/servers `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

Expected: array of server objects with `name`, `display_name`, `tool_count`, `tools`.

### 4.2 Read server source code

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/mcp/servers/employee_services/code `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 4.3 Write server source code

```powershell
$code = Get-Content .\mcp_servers\employee_services\server.py -Raw
$body = @{ source_code = $code } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri http://localhost:8000/api/mcp/servers/employee_services/code `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

---

## 5. Swagger → MCP Conversion

### 5.1 Preview from URL (engineering + LLM path)

```powershell
$body = @{
    url          = "http://localhost:9001/openapi.json"
    name         = "test_api"
    display_name = "Test API"
    description  = "Generated from mock API"
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8000/api/mcp/preview-from-swagger `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

Expected response fields:
- `source_code` — valid Python FastMCP server code
- `tool_count` — number of `@mcp.tool()` functions
- `tool_names` — list of function names
- `generation_method` — `"engineering+llm"` (or `"llm-fallback"` / `"engineering"`)
- `detected_auth_type` — e.g. `"bearer"` or `"none"`

### 5.2 Preview from raw JSON spec

```powershell
$spec = Get-Content .\tests\sample_spec.json -Raw
$body = @{
    spec         = $spec
    name         = "sample_api"
    display_name = "Sample API"
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Uri http://localhost:8000/api/mcp/preview-from-swagger `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 5.3 Verify HTTP methods are correct

After preview, check that POST/PUT/PATCH/DELETE endpoints are NOT shown as GET:

```powershell
$result = Invoke-RestMethod -Uri http://localhost:8000/api/mcp/preview-from-swagger `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }

# Parse the generated code to verify httpx method calls
$result.source_code | Select-String "await client\.(get|post|put|patch|delete)\("
```

Each httpx method call should match the actual API operation (not all `client.get`).

### 5.4 Import and save

```powershell
$body = @{
    url          = "http://localhost:9001/openapi.json"
    name         = "test_api"
    display_name = "Test API"
    description  = "Auto-generated"
    auth_type    = "bearer"
    auth_token   = "my-token"
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8000/api/mcp/import-from-swagger `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

Expected: new directory `mcp_servers/test_api/server.py` created.

### 5.5 Unauthenticated preview (should fail)

```powershell
$body = @{ url = "http://localhost:9001/openapi.json"; name = "x"; display_name = "X" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/mcp/preview-from-swagger `
    -Method Post -Body $body -ContentType "application/json"
# No Authorization header
```

Expected: `401 Not authenticated`

---

## 6. External API (API Token Auth)

### 6.1 Create an API token

```powershell
$resp = Invoke-RestMethod -Uri http://localhost:8000/api/api-tokens `
    -Method Post -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }

$API_TOKEN = $resp.token
Write-Host "API Token: $API_TOKEN"
```

### 6.2 Invoke via external API

```powershell
$body = @{
    feature_code = "swagger_to_mcp"
    user_input   = "Generate an MCP server from this OpenAPI spec: { ... }"
    session_id   = "ext-sess-001"
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8000/api/external/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $API_TOKEN" }
```

### 6.3 Invoke query_agent via external API

```powershell
$body = @{
    feature_code = "query"       # feature_code must be set on the feature
    user_input   = "Find employee John Smith"
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8000/api/external/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $API_TOKEN" }
```

### 6.4 Invalid feature_code (should fail)

```powershell
$body = @{ feature_code = "does_not_exist"; user_input = "hello" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/external/invoke `
    -Method Post -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $API_TOKEN" }
```

Expected: `404 Feature with code 'does_not_exist' not found.`

### 6.5 List and revoke API tokens

```powershell
# List tokens
Invoke-RestMethod -Uri http://localhost:8000/api/api-tokens `
    -Headers @{ Authorization = "Bearer $TOKEN" }

# Revoke by jti
Invoke-RestMethod -Uri "http://localhost:8000/api/api-tokens/$JTI" -Method Delete `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

---

## 7. Agent Prompt Management

### 7.1 List all agents

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/agent `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 7.2 Get agent prompt + sections

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/agent/query_agent `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 7.3 Update editable sections

```powershell
$body = @{
    sections = @(
        @{ key = "rules"; title = "Rules"; content = "RULES:`n- Always verify IDs.`n- Ask for clarification on ambiguous queries." }
    )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Uri http://localhost:8000/api/agent/query_agent `
    -Method Put -Body $body -ContentType "application/json" `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

### 7.4 Attempt to delete system agent (should fail)

```powershell
# swagger_converter has is_deletable=false
Invoke-RestMethod -Uri http://localhost:8000/api/agent/swagger_converter -Method Delete `
    -Headers @{ Authorization = "Bearer $TOKEN" }
```

Expected: `403` or similar error.

---

## 8. MCP Tool Scenarios

### Employee — GET

```powershell
# Search
$body = @{ query = "Find employee John Smith" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }

# Details + benefits (chained)
$body = @{ query = "Get full details and benefits for Jane Doe" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }
```

### Employee — POST

```powershell
$body = @{ query = "Create a new employee: Michael Johnson, email michael.johnson@company.com, Engineering, Senior Developer, manager MGR-042" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }
```

### Employee — PATCH

```powershell
$body = @{ query = "Move employee EMP-001 to the Finance department" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }
```

### Claims — POST + chained GET

```powershell
# Submit a claim
$body = @{ query = "Submit a medical claim for $12,500 against policy POL-2026-00412. Description: ER visit May 15 2026" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }

# Get all claims for policy (chained from policy lookup)
$body = @{ query = "What claims have been filed under Sarah Williams's policy?" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8000/api/invoke -Method Post -Body $body `
    -ContentType "application/json" -Headers @{ Authorization = "Bearer $TOKEN" }
```

---

## 9. Health Check

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Expected: `{ "status": "healthy" }`

---

## 10. curl Equivalents

```bash
# Login
curl -X POST http://localhost:8000/api/auth/token \
  -d "username=sambeet@live.com&password=Consultant@123"

# Invoke (replace TOKEN)
curl -X POST http://localhost:8000/api/invoke \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "Find employee John Smith", "session_id": "sess-001"}'

# External invoke (replace API_TOKEN)
curl -X POST http://localhost:8000/api/external/invoke \
  -H "Authorization: Bearer API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"feature_code": "swagger_to_mcp", "user_input": "Generate MCP from spec..."}'
```
