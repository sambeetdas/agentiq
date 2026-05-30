"""
Automated test cases for the Multi-Source ADK Agent API.

Prerequisites:
  - Mock API running: python -m uvicorn mock_api.server:app --port 9001
  - Main app running: python -m uvicorn app.main:app --reload --port 8000

Run:
  python -m pytest tests/test_api.py -v
  python -m pytest tests/test_api.py -v -k "employee"   # just employee tests
  python -m pytest tests/test_api.py -v -k "claims"     # just claims tests
"""

import httpx
import pytest
import uuid

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 90.0


@pytest.fixture
def client():
    return httpx.Client(base_url=BASE_URL, timeout=TIMEOUT)


@pytest.fixture
def session_id():
    return str(uuid.uuid4())


def invoke(client: httpx.Client, query: str, user_id: str = "tester", session_id: str = None):
    """Helper to invoke the agent and return parsed response."""
    payload = {"query": query, "user_id": user_id}
    if session_id:
        payload["session_id"] = session_id
    resp = client.post("/invoke", json=payload)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert "response" in data
    assert "session_id" in data
    return data


# ============================================================
# Health Check
# ============================================================

class TestHealthCheck:
    def test_health_endpoint(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy"}


# ============================================================
# Employee Services - GET
# ============================================================

class TestEmployeeGet:
    def test_search_employee_by_name(self, client):
        data = invoke(client, "Find employee John Smith")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])
        assert "John Smith" in data["response"] or "EMP001" in data["response"]

    def test_get_employee_details_chained(self, client):
        data = invoke(client, "Get full details for employee John Smith")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])
        assert "John" in data["response"] or "Smith" in data["response"]

    def test_get_employee_benefits_chained(self, client):
        data = invoke(client, "What benefits does John Smith have?")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_get_payroll_info(self, client):
        data = invoke(client, "Show me the payroll information for employee EMP001")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_search_employee_not_found(self, client):
        data = invoke(client, "Find employee Nonexistent Person XYZ123")
        assert data["response"]


# ============================================================
# Employee Services - POST
# ============================================================

class TestEmployeePost:
    def test_create_employee(self, client):
        data = invoke(
            client,
            "Create a new employee: name is Michael Johnson, email michael.johnson@company.com, "
            "department Engineering, title Senior Developer, manager ID MGR-042",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_enroll_benefits(self, client):
        data = invoke(
            client,
            "Enroll employee EMP001 in the Premium Health Plan with family coverage",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Employee Services - PUT
# ============================================================

class TestEmployeePut:
    def test_replace_employee_record(self, client):
        data = invoke(
            client,
            "Replace the full record for employee EMP001: name John Smith, "
            "email john.smith@newdomain.com, department Product, title VP of Product, "
            "location New York, manager ID MGR-010",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Employee Services - PATCH
# ============================================================

class TestEmployeePatch:
    def test_update_department(self, client):
        data = invoke(
            client,
            "Move employee EMP001 to the Finance department",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_update_title(self, client):
        data = invoke(
            client,
            "Change the title for employee EMP001 to Director of Engineering",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_update_benefits_coverage(self, client):
        data = invoke(
            client,
            "Change the health plan coverage for employee EMP001 from individual to family",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Employee Services - DELETE
# ============================================================

class TestEmployeeDelete:
    def test_deactivate_employee(self, client):
        data = invoke(
            client,
            "Deactivate employee EMP005, they have left the company",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_cancel_benefits(self, client):
        data = invoke(
            client,
            "Cancel the dental plan enrollment for employee EMP001",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Claims Management - GET
# ============================================================

class TestClaimsGet:
    def test_search_policy_by_holder_name(self, client):
        data = invoke(client, "Find all policies for Jane Doe")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_search_policy_by_number(self, client):
        data = invoke(client, "Look up policy number POL001")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_get_policy_details(self, client):
        data = invoke(client, "Show me the full details of policy POL001")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_get_claims_for_policy(self, client):
        data = invoke(client, "What claims have been filed under policy POL001?")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_get_claims_by_holder_chained(self, client):
        data = invoke(client, "What claims have been filed under Jane Doe's policy?")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_get_claim_details(self, client):
        data = invoke(client, "Give me the full details of claim CLM001")
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Claims Management - POST
# ============================================================

class TestClaimsPost:
    def test_create_policy(self, client):
        data = invoke(
            client,
            "Create a new health insurance policy for Robert Chen with coverage of $500000 and monthly premium of $450",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_submit_claim(self, client):
        data = invoke(
            client,
            "Submit a medical claim for $12,500 against policy POL001. "
            "Description: Emergency room visit and overnight stay on May 15, 2026",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Claims Management - PUT
# ============================================================

class TestClaimsPut:
    def test_replace_policy(self, client):
        data = invoke(
            client,
            "Replace policy POL001 with: holder Jane Doe, type health, coverage $750000, premium $600, status active",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Claims Management - PATCH
# ============================================================

class TestClaimsPatch:
    def test_update_policy_coverage(self, client):
        data = invoke(
            client,
            "Increase the coverage amount for policy POL001 to $1000000",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_update_policy_status(self, client):
        data = invoke(
            client,
            "Suspend policy POL003",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_approve_claim(self, client):
        data = invoke(
            client,
            "Approve claim CLM001 with note: All documentation verified, payout authorized",
            user_id="adjuster",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_deny_claim(self, client):
        data = invoke(
            client,
            "Deny claim CLM003 with note: Claim filed after coverage expiry date",
            user_id="adjuster",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Claims Management - DELETE
# ============================================================

class TestClaimsDelete:
    def test_cancel_policy(self, client):
        data = invoke(
            client,
            "Cancel policy POL004, reason: customer requested termination",
            user_id="admin",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_withdraw_claim(self, client):
        data = invoke(
            client,
            "Withdraw claim CLM002, reason: duplicate submission",
            user_id="tester",
        )
        assert data["tools_executed"]
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Cross-Project Chaining
# ============================================================

class TestCrossProject:
    def test_employee_plus_benefits(self, client):
        data = invoke(client, "Find John Smith's employee details and his current benefits enrollment")
        assert data["tools_executed"]
        assert len(data["tools_executed"]) >= 2
        assert all("tool_name" in t for t in data["tools_executed"])

    def test_employee_full_summary(self, client):
        data = invoke(
            client,
            "Give me a complete summary of John Smith - his profile, current payroll, and benefits",
        )
        assert data["tools_executed"]
        assert len(data["tools_executed"]) >= 2

    def test_cross_project_employee_and_policies(self, client):
        data = invoke(
            client,
            "Look up employee Jane Doe and also find any insurance policies she holds",
        )
        assert data["tools_executed"]
        assert len(data["tools_executed"]) >= 2
        assert all("tool_name" in t for t in data["tools_executed"])


# ============================================================
# Session Continuity
# ============================================================

class TestSessionContinuity:
    def test_follow_up_in_same_session(self, client, session_id):
        # First query
        data1 = invoke(client, "Find employee John Smith", session_id=session_id)
        assert "John" in data1["response"] or "EMP" in data1["response"]

        # Follow-up in same session
        data2 = invoke(client, "Now show me his benefits", session_id=session_id)
        assert data2["session_id"] == session_id
        assert data2["tools_executed"]

    def test_different_sessions_are_isolated(self, client):
        sid1 = str(uuid.uuid4())
        sid2 = str(uuid.uuid4())

        data1 = invoke(client, "Find employee John Smith", session_id=sid1)
        data2 = invoke(client, "Find all policies for Jane Doe", session_id=sid2)

        assert data1["session_id"] == sid1
        assert data2["session_id"] == sid2


# ============================================================
# Response Metadata
# ============================================================

class TestResponseMetadata:
    def test_response_includes_query(self, client):
        query = "Find employee John Smith"
        data = invoke(client, query)
        assert data["query"] == query

    def test_response_includes_user_id(self, client):
        data = invoke(client, "Find employee John Smith", user_id="test_user_42")
        assert data["user_id"] == "test_user_42"

    def test_response_includes_processing_time(self, client):
        data = invoke(client, "Find employee John Smith")
        assert "processing_time_ms" in data
        assert data["processing_time_ms"] > 0

    def test_tools_executed_has_details(self, client):
        data = invoke(client, "Find employee John Smith")
        assert data["tools_executed"]
        tool = data["tools_executed"][0]
        assert "tool_name" in tool
        assert "status" in tool
        assert "duration_ms" in tool


# ============================================================
# Error Handling
# ============================================================

class TestErrorHandling:
    def test_empty_query(self, client):
        resp = client.post("/invoke", json={"query": "", "user_id": "tester"})
        # Should still return 200 with agent response (may ask for clarification)
        assert resp.status_code == 200

    def test_missing_query_field(self, client):
        resp = client.post("/invoke", json={"user_id": "tester"})
        # FastAPI validation should return 422
        assert resp.status_code == 422

    def test_invalid_json(self, client):
        resp = client.post("/invoke", content="not json", headers={"content-type": "application/json"})
        assert resp.status_code == 422
