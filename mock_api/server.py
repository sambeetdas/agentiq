"""Mock API Server
Provides fake Employee Services and Claims Management endpoints
for local development and testing. Run alongside the main app.

Usage:
    python -m uvicorn mock_api.server:app --port 9000

Env vars in .env should be:
    EMPLOYEE_API_BASE=http://localhost:9000/employees
    BENEFITS_API_BASE=http://localhost:9000/benefits
    PAYROLL_API_BASE=http://localhost:9000/payroll
    CLAIMS_API_BASE=http://localhost:9000/claims
    POLICY_API_BASE=http://localhost:9000/policies
"""

from fastapi import FastAPI, Query
from datetime import date, timedelta
import uuid

app = FastAPI(title="Mock API Server", version="1.0.0")

# ═══════════════════════════════════════════════════════════════════════════════
# SAMPLE DATA
# ═══════════════════════════════════════════════════════════════════════════════

EMPLOYEES = [
    {
        "id": "EMP001",
        "full_name": "John Smith",
        "name": "John Smith",
        "email": "john.smith@example.com",
        "department": "Engineering",
        "title": "Senior Software Engineer",
        "location": "Chicago",
        "manager_name": "Sarah Johnson",
        "manager": "Sarah Johnson",
        "hire_date": "2020-03-15",
        "status": "active",
    },
    {
        "id": "EMP002",
        "full_name": "Jane Doe",
        "name": "Jane Doe",
        "email": "jane.doe@example.com",
        "department": "Claims",
        "title": "Claims Analyst",
        "location": "New York",
        "manager_name": "Michael Chen",
        "manager": "Michael Chen",
        "hire_date": "2019-07-22",
        "status": "active",
    },
    {
        "id": "EMP003",
        "full_name": "Robert Wilson",
        "name": "Robert Wilson",
        "email": "robert.wilson@example.com",
        "department": "Finance",
        "title": "Financial Advisor",
        "location": "London",
        "manager_name": "Sarah Johnson",
        "manager": "Sarah Johnson",
        "hire_date": "2021-01-10",
        "status": "active",
    },
    {
        "id": "EMP004",
        "full_name": "Emily Davis",
        "name": "Emily Davis",
        "email": "emily.davis@example.com",
        "department": "HR",
        "title": "HR Business Partner",
        "location": "Chicago",
        "manager_name": "Lisa Park",
        "manager": "Lisa Park",
        "hire_date": "2018-11-05",
        "status": "active",
    },
    {
        "id": "EMP005",
        "full_name": "John Davis",
        "name": "John Davis",
        "email": "john.davis@example.com",
        "department": "Sales",
        "title": "Account Executive",
        "location": "Dallas",
        "manager_name": "Michael Chen",
        "manager": "Michael Chen",
        "hire_date": "2022-06-01",
        "status": "active",
    },
]

BENEFITS = {
    "EMP001": {
        "employee_id": "EMP001",
        "plans": [
            {"type": "health", "plan_name": "PPO Gold", "coverage_level": "family", "employee_cost": 450.00},
            {"type": "dental", "plan_name": "Delta Dental Premium", "coverage_level": "family", "employee_cost": 85.00},
            {"type": "vision", "plan_name": "VSP Choice", "coverage_level": "individual", "employee_cost": 25.00},
            {"type": "401k", "plan_name": "Vanguard Target 2050", "coverage_level": "N/A", "employee_cost": 966.67},
        ],
    },
    "EMP002": {
        "employee_id": "EMP002",
        "plans": [
            {"type": "health", "plan_name": "HMO Silver", "coverage_level": "individual", "employee_cost": 280.00},
            {"type": "dental", "plan_name": "Delta Dental Basic", "coverage_level": "individual", "employee_cost": 45.00},
            {"type": "vision", "plan_name": "VSP Standard", "coverage_level": "individual", "employee_cost": 15.00},
            {"type": "401k", "plan_name": "Fidelity Growth Fund", "coverage_level": "N/A", "employee_cost": 475.00},
        ],
    },
    "EMP003": {
        "employee_id": "EMP003",
        "plans": [
            {"type": "health", "plan_name": "PPO Gold", "coverage_level": "individual_spouse", "employee_cost": 380.00},
            {"type": "dental", "plan_name": "Delta Dental Premium", "coverage_level": "individual_spouse", "employee_cost": 70.00},
            {"type": "vision", "plan_name": "VSP Choice", "coverage_level": "individual", "employee_cost": 25.00},
            {"type": "401k", "plan_name": "Vanguard Target 2055", "coverage_level": "N/A", "employee_cost": 700.00},
        ],
    },
    "EMP004": {
        "employee_id": "EMP004",
        "plans": [
            {"type": "health", "plan_name": "PPO Platinum", "coverage_level": "family", "employee_cost": 520.00},
            {"type": "dental", "plan_name": "Delta Dental Premium", "coverage_level": "family", "employee_cost": 95.00},
            {"type": "vision", "plan_name": "VSP Premium", "coverage_level": "family", "employee_cost": 40.00},
            {"type": "401k", "plan_name": "Schwab Balanced Fund", "coverage_level": "N/A", "employee_cost": 916.67},
        ],
    },
    "EMP005": {
        "employee_id": "EMP005",
        "plans": [
            {"type": "health", "plan_name": "HMO Silver", "coverage_level": "individual", "employee_cost": 280.00},
            {"type": "dental", "plan_name": "Delta Dental Basic", "coverage_level": "individual", "employee_cost": 45.00},
            {"type": "vision", "plan_name": "VSP Standard", "coverage_level": "individual", "employee_cost": 15.00},
            {"type": "401k", "plan_name": "Fidelity Index Fund", "coverage_level": "N/A", "employee_cost": 354.17},
        ],
    },
}

PAYROLL = {
    "EMP001": {
        "employee_id": "EMP001",
        "period": "2026-05",
        "gross_pay": 5576.92,
        "total_deductions": 1634.61,
        "net_pay": 3942.31,
        "pay_date": "2026-05-15",
    },
    "EMP002": {
        "employee_id": "EMP002",
        "period": "2026-05",
        "gross_pay": 3653.85,
        "total_deductions": 1041.35,
        "net_pay": 2612.50,
        "pay_date": "2026-05-15",
    },
    "EMP003": {
        "employee_id": "EMP003",
        "period": "2026-05",
        "gross_pay": 10000.00,
        "total_deductions": 2875.00,
        "net_pay": 7125.00,
        "pay_date": "2026-05-01",
    },
    "EMP004": {
        "employee_id": "EMP004",
        "period": "2026-05",
        "gross_pay": 4230.77,
        "total_deductions": 1211.54,
        "net_pay": 3019.23,
        "pay_date": "2026-05-15",
    },
    "EMP005": {
        "employee_id": "EMP005",
        "period": "2026-05",
        "gross_pay": 3269.23,
        "total_deductions": 903.85,
        "net_pay": 2365.38,
        "pay_date": "2026-05-15",
    },
}

POLICIES = [
    {
        "id": "POL001",
        "policy_number": "HLT-2024-78901",
        "holder_name": "Jane Doe",
        "policy_type": "health",
        "coverage_amount": 500000,
        "premium": 450.00,
        "effective_date": "2024-01-01",
        "expiry_date": "2027-01-01",
        "status": "active",
    },
    {
        "id": "POL002",
        "policy_number": "AUT-2023-45678",
        "holder_name": "John Smith",
        "policy_type": "auto",
        "coverage_amount": 100000,
        "premium": 180.00,
        "effective_date": "2023-06-15",
        "expiry_date": "2026-06-15",
        "status": "active",
    },
    {
        "id": "POL003",
        "policy_number": "PRO-2024-12345",
        "holder_name": "Robert Wilson",
        "policy_type": "property",
        "coverage_amount": 750000,
        "premium": 320.00,
        "effective_date": "2024-03-01",
        "expiry_date": "2027-03-01",
        "status": "active",
    },
    {
        "id": "POL004",
        "policy_number": "LIF-2022-99887",
        "holder_name": "Emily Davis",
        "policy_type": "life",
        "coverage_amount": 1000000,
        "premium": 200.00,
        "effective_date": "2022-09-01",
        "expiry_date": "2032-09-01",
        "status": "active",
    },
    {
        "id": "POL005",
        "policy_number": "HLT-2025-11223",
        "holder_name": "Jane Doe",
        "policy_type": "liability",
        "coverage_amount": 300000,
        "premium": 150.00,
        "effective_date": "2025-01-01",
        "expiry_date": "2028-01-01",
        "status": "active",
    },
]

CLAIMS = [
    {
        "id": "CLM001",
        "policy_id": "POL001",
        "policy_number": "HLT-2024-78901",
        "filed_date": "2026-02-10",
        "claim_type": "medical",
        "amount": 12500.00,
        "status": "approved",
        "description": "Emergency surgery - appendectomy",
        "adjuster_name": "Mark Thompson",
        "last_updated": "2026-03-15",
    },
    {
        "id": "CLM002",
        "policy_id": "POL001",
        "policy_number": "HLT-2024-78901",
        "filed_date": "2026-04-20",
        "claim_type": "medical",
        "amount": 3200.00,
        "status": "pending",
        "description": "Physical therapy sessions - 12 weeks",
        "adjuster_name": "Susan Lee",
        "last_updated": "2026-05-01",
    },
    {
        "id": "CLM003",
        "policy_id": "POL002",
        "policy_number": "AUT-2023-45678",
        "filed_date": "2026-01-05",
        "claim_type": "auto",
        "amount": 8750.00,
        "status": "closed",
        "description": "Rear-end collision repair - bumper and taillight",
        "adjuster_name": "David Brown",
        "last_updated": "2026-02-28",
    },
    {
        "id": "CLM004",
        "policy_id": "POL003",
        "policy_number": "PRO-2024-12345",
        "filed_date": "2026-05-01",
        "claim_type": "property",
        "amount": 45000.00,
        "status": "under_review",
        "description": "Water damage from burst pipe - basement flooding",
        "adjuster_name": "Jennifer White",
        "last_updated": "2026-05-18",
    },
    {
        "id": "CLM005",
        "policy_id": "POL005",
        "policy_number": "HLT-2025-11223",
        "filed_date": "2026-05-15",
        "claim_type": "liability",
        "amount": 25000.00,
        "status": "pending",
        "description": "Slip and fall incident at insured property",
        "adjuster_name": "Mark Thompson",
        "last_updated": "2026-05-20",
    },
]


# ═══════════════════════════════════════════════════════════════════════════════
# EMPLOYEE SERVICES ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════


@app.get("/employees/search")
async def search_employees(
    q: str = Query(default=""),
    name: str = Query(default=""),
    department: str = Query(default=""),
):
    search_term = q or name
    results = EMPLOYEES
    if search_term:
        results = [e for e in results if search_term.lower() in e["full_name"].lower()]
    if department:
        results = [e for e in results if department.lower() in e["department"].lower()]
    return {"results": results}


@app.get("/employees/{employee_id}")
async def get_employee(employee_id: str):
    for emp in EMPLOYEES:
        if emp["id"] == employee_id:
            return emp
    return {"error": "Employee not found"}, 404


@app.post("/employees")
async def create_employee(body: dict):
    new_id = f"EMP{len(EMPLOYEES)+1:03d}"
    new_emp = {"id": new_id, "status": "active", **body}
    EMPLOYEES.append(new_emp)
    return new_emp


@app.put("/employees/{employee_id}")
async def replace_employee(employee_id: str, body: dict):
    for i, emp in enumerate(EMPLOYEES):
        if emp["id"] == employee_id:
            EMPLOYEES[i] = {"id": employee_id, **body}
            return EMPLOYEES[i]
    return {"error": "Employee not found"}, 404


@app.patch("/employees/{employee_id}")
async def update_employee(employee_id: str, body: dict):
    for emp in EMPLOYEES:
        if emp["id"] == employee_id:
            emp.update(body)
            return emp
    return {"error": "Employee not found"}, 404


@app.delete("/employees/{employee_id}")
async def delete_employee(employee_id: str):
    for i, emp in enumerate(EMPLOYEES):
        if emp["id"] == employee_id:
            EMPLOYEES[i]["status"] = "terminated"
            return {"message": f"Employee {employee_id} terminated"}
    return {"error": "Employee not found"}, 404


# ═══════════════════════════════════════════════════════════════════════════════
# BENEFITS ENDPOINTS (BENEFITS_API_BASE = http://localhost:9000/benefits)
# MCP calls: /benefits/enrollment/{employee_id}
# ═══════════════════════════════════════════════════════════════════════════════


@app.get("/benefits/enrollment/{employee_id}")
async def get_benefits_enrollment(employee_id: str):
    if employee_id in BENEFITS:
        return BENEFITS[employee_id]
    return {"plans": []}


@app.post("/benefits/enrollment")
async def enroll_benefits(body: dict):
    employee_id = body.get("employee_id", "")
    plan_entry = {
        "type": body.get("plan_type"),
        "plan_name": body.get("plan_name"),
        "coverage_level": body.get("coverage_level", "individual"),
        "employee_cost": 0.00,
        "effective_date": str(date.today()),
    }
    if employee_id in BENEFITS:
        BENEFITS[employee_id]["plans"].append(plan_entry)
    else:
        BENEFITS[employee_id] = {"employee_id": employee_id, "plans": [plan_entry]}
    return {**plan_entry, "enrollment_id": f"ENR-{uuid.uuid4().hex[:8].upper()}"}


@app.put("/benefits/enrollment/{employee_id}/{plan_type}")
async def replace_benefits_plan(employee_id: str, plan_type: str, body: dict):
    if employee_id in BENEFITS:
        plans = BENEFITS[employee_id]["plans"]
        for i, p in enumerate(plans):
            if p["type"] == plan_type:
                plans[i] = {**body, "type": plan_type}
                return plans[i]
        plans.append({**body, "type": plan_type})
        return plans[-1]
    return {"error": "Employee not found"}, 404


@app.delete("/benefits/enrollment/{employee_id}/{plan_type}")
async def cancel_benefits_plan(employee_id: str, plan_type: str):
    if employee_id in BENEFITS:
        plans = BENEFITS[employee_id]["plans"]
        BENEFITS[employee_id]["plans"] = [p for p in plans if p["type"] != plan_type]
        return {"message": f"Plan {plan_type} cancelled for {employee_id}"}
    return {"error": "Employee not found"}, 404


# ═══════════════════════════════════════════════════════════════════════════════
# PAYROLL ENDPOINTS (PAYROLL_API_BASE = http://localhost:9000/payroll)
# MCP calls: /payroll/{employee_id}
# ═══════════════════════════════════════════════════════════════════════════════


@app.get("/payroll/{employee_id}")
async def get_payroll(employee_id: str, period: str = Query(default="current")):
    if employee_id in PAYROLL:
        return PAYROLL[employee_id]
    return {"error": "Payroll data not found"}, 404


# ═══════════════════════════════════════════════════════════════════════════════
# POLICY ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════


@app.get("/policies/search")
async def search_policies(
    policy_number: str = Query(default=""),
    holder_name: str = Query(default=""),
):
    results = POLICIES
    if policy_number:
        results = [p for p in results if policy_number.lower() in p["policy_number"].lower()]
    if holder_name:
        results = [p for p in results if holder_name.lower() in p["holder_name"].lower()]
    return {"results": results}


@app.get("/policies/{policy_id}")
async def get_policy(policy_id: str):
    for pol in POLICIES:
        if pol["id"] == policy_id:
            return pol
    return {"error": "Policy not found"}, 404


@app.post("/policies")
async def create_policy(body: dict):
    new_id = f"POL{len(POLICIES)+1:03d}"
    new_pol = {
        "id": new_id,
        "policy_number": f"NEW-{uuid.uuid4().hex[:8].upper()}",
        "effective_date": str(date.today()),
        "expiry_date": str(date.today() + timedelta(days=1095)),
        "status": "active",
        **body,
    }
    POLICIES.append(new_pol)
    return new_pol


@app.put("/policies/{policy_id}")
async def replace_policy(policy_id: str, body: dict):
    for i, pol in enumerate(POLICIES):
        if pol["id"] == policy_id:
            POLICIES[i] = {"id": policy_id, "policy_number": pol["policy_number"], **body}
            return POLICIES[i]
    return {"error": "Policy not found"}, 404


@app.patch("/policies/{policy_id}")
async def update_policy(policy_id: str, body: dict):
    for pol in POLICIES:
        if pol["id"] == policy_id:
            pol.update(body)
            return pol
    return {"error": "Policy not found"}, 404


@app.delete("/policies/{policy_id}")
async def delete_policy(policy_id: str, reason: str = Query(default="")):
    for pol in POLICIES:
        if pol["id"] == policy_id:
            pol["status"] = "cancelled"
            return {"message": f"Policy {policy_id} cancelled", "reason": reason}
    return {"error": "Policy not found"}, 404


# ═══════════════════════════════════════════════════════════════════════════════
# CLAIMS ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════


@app.get("/claims")
async def list_claims(
    policy_id: str = Query(default=""),
    status: str = Query(default=""),
):
    results = CLAIMS
    if policy_id:
        results = [c for c in results if c["policy_id"] == policy_id]
    if status:
        results = [c for c in results if c["status"] == status]
    return {"claims": results}


@app.get("/claims/{claim_id}")
async def get_claim(claim_id: str):
    for claim in CLAIMS:
        if claim["id"] == claim_id:
            return claim
    return {"error": "Claim not found"}, 404


@app.post("/claims")
async def create_claim(body: dict):
    new_id = f"CLM{len(CLAIMS)+1:03d}"
    new_claim = {
        "id": new_id,
        "filed_date": str(date.today()),
        "status": "pending",
        "adjuster_name": "Unassigned",
        "last_updated": str(date.today()),
        "reference_number": f"REF-{uuid.uuid4().hex[:8].upper()}",
        **body,
    }
    CLAIMS.append(new_claim)
    return new_claim


@app.patch("/claims/{claim_id}")
async def update_claim(claim_id: str, body: dict):
    for claim in CLAIMS:
        if claim["id"] == claim_id:
            claim.update(body)
            claim["last_updated"] = str(date.today())
            return claim
    return {"error": "Claim not found"}, 404


@app.delete("/claims/{claim_id}")
async def delete_claim(claim_id: str, reason: str = Query(default="")):
    for claim in CLAIMS:
        if claim["id"] == claim_id:
            claim["status"] = "withdrawn"
            claim["last_updated"] = str(date.today())
            return {"message": f"Claim {claim_id} withdrawn", "reason": reason}
    return {"error": "Claim not found"}, 404
