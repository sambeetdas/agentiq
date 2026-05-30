"""MCP Server: Employee Services Project
Multiple APIs for employee data - lookup, benefits, payroll.
Supports all HTTP methods: GET, POST, PUT, PATCH, DELETE.
Supports chained calls (e.g., lookup employee -> get their benefits).
"""

from mcp.server.fastmcp import FastMCP
import httpx
import os

mcp = FastMCP("employee_services")

# API base URLs for this project's services
EMPLOYEE_API_BASE = os.getenv("EMPLOYEE_API_BASE", "https://api.example.com/employees")
BENEFITS_API_BASE = os.getenv("BENEFITS_API_BASE", "https://api.example.com/benefits")
PAYROLL_API_BASE = os.getenv("PAYROLL_API_BASE", "https://api.example.com/payroll")
API_TOKEN = os.getenv("EMPLOYEE_SVC_API_TOKEN", "")


def _headers() -> dict:
    h = {"Content-Type": "application/json"}
    if API_TOKEN:
        h["Authorization"] = f"Bearer {API_TOKEN}"
    return h


# ─── GET APIs ────────────────────────────────────────────────────────────────


@mcp.tool()
async def search_employee(name: str) -> str:
    """[GET] Search for an employee by name. Returns employee ID and basic info.
    Use the returned employee_id for subsequent calls.

    Args:
        name: Employee name or partial name to search for

    Returns:
        Employee ID, full name, department, and job title.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{EMPLOYEE_API_BASE}/search",
            params={"q": name},
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error searching employee '{name}': {resp.status_code} - {resp.text}"
        data = resp.json()
        employees = data.get("results", [])
        if not employees:
            return f"No employees found matching '{name}'."
        results = []
        for emp in employees[:5]:
            results.append(
                f"  ID: {emp['id']} | Name: {emp['full_name']} | "
                f"Dept: {emp.get('department', 'N/A')} | Title: {emp.get('title', 'N/A')}"
            )
        return f"Employees matching '{name}':\n" + "\n".join(results)


@mcp.tool()
async def get_employee_details(employee_id: str) -> str:
    """[GET] Get full details for an employee by their ID.

    Args:
        employee_id: The employee ID (obtained from search_employee)

    Returns:
        Complete employee profile including contact info, manager, start date.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{EMPLOYEE_API_BASE}/{employee_id}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching employee {employee_id}: {resp.status_code} - {resp.text}"
        emp = resp.json()
        return (
            f"Employee Details:\n"
            f"  Name: {emp.get('full_name')}\n"
            f"  ID: {emp.get('id')}\n"
            f"  Email: {emp.get('email', 'N/A')}\n"
            f"  Department: {emp.get('department', 'N/A')}\n"
            f"  Title: {emp.get('title', 'N/A')}\n"
            f"  Manager: {emp.get('manager_name', 'N/A')}\n"
            f"  Start Date: {emp.get('start_date', 'N/A')}\n"
            f"  Location: {emp.get('location', 'N/A')}"
        )


@mcp.tool()
async def get_employee_benefits(employee_id: str) -> str:
    """[GET] Get benefits enrollment info for an employee.
    Call search_employee first to get the employee_id if you only have a name.

    Args:
        employee_id: The employee ID

    Returns:
        Benefits enrollment details including health plan, dental, vision, 401k.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BENEFITS_API_BASE}/enrollment/{employee_id}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching benefits for {employee_id}: {resp.status_code} - {resp.text}"
        data = resp.json()
        plans = data.get("plans", [])
        if not plans:
            return f"No benefits enrollment found for employee {employee_id}."
        results = []
        for plan in plans:
            results.append(
                f"  {plan['type']}: {plan['plan_name']} | "
                f"Coverage: {plan.get('coverage_level', 'N/A')} | "
                f"Monthly Cost: ${plan.get('employee_cost', 'N/A')}"
            )
        return f"Benefits for employee {employee_id}:\n" + "\n".join(results)


@mcp.tool()
async def get_payroll_info(employee_id: str, period: str = "current") -> str:
    """[GET] Get payroll/compensation information for an employee.

    Args:
        employee_id: The employee ID
        period: Pay period - 'current', 'last', or a date like '2026-01'

    Returns:
        Salary, deductions, and net pay information.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{PAYROLL_API_BASE}/{employee_id}",
            params={"period": period},
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching payroll for {employee_id}: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Payroll for employee {employee_id} ({data.get('period', period)}):\n"
            f"  Gross Pay: ${data.get('gross_pay', 'N/A')}\n"
            f"  Deductions: ${data.get('total_deductions', 'N/A')}\n"
            f"  Net Pay: ${data.get('net_pay', 'N/A')}\n"
            f"  Pay Date: {data.get('pay_date', 'N/A')}"
        )


# ─── POST APIs ───────────────────────────────────────────────────────────────


@mcp.tool()
async def create_employee(
    full_name: str, email: str, department: str, title: str, manager_id: str = ""
) -> str:
    """[POST] Create a new employee record.

    Args:
        full_name: Full name of the new employee
        email: Work email address
        department: Department name
        title: Job title
        manager_id: Optional manager's employee ID

    Returns:
        New employee ID and confirmation.
    """
    payload = {
        "full_name": full_name,
        "email": email,
        "department": department,
        "title": title,
    }
    if manager_id:
        payload["manager_id"] = manager_id

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            EMPLOYEE_API_BASE,
            json=payload,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 201):
            return f"Error creating employee: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Employee created successfully!\n"
            f"  ID: {data.get('id')}\n"
            f"  Name: {data.get('full_name')}\n"
            f"  Email: {data.get('email')}"
        )


@mcp.tool()
async def enroll_benefits(
    employee_id: str, plan_type: str, plan_name: str, coverage_level: str = "individual"
) -> str:
    """[POST] Enroll an employee in a benefits plan.

    Args:
        employee_id: The employee ID
        plan_type: Type of plan ('health', 'dental', 'vision', '401k')
        plan_name: Name of the specific plan
        coverage_level: Coverage level ('individual', 'individual_spouse', 'family')

    Returns:
        Enrollment confirmation with effective date.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{BENEFITS_API_BASE}/enrollment",
            json={
                "employee_id": employee_id,
                "plan_type": plan_type,
                "plan_name": plan_name,
                "coverage_level": coverage_level,
            },
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 201):
            return f"Error enrolling in benefits: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Benefits enrollment confirmed!\n"
            f"  Employee: {employee_id}\n"
            f"  Plan: {data.get('plan_name')}\n"
            f"  Coverage: {data.get('coverage_level')}\n"
            f"  Effective Date: {data.get('effective_date', 'N/A')}"
        )


# ─── PUT APIs ────────────────────────────────────────────────────────────────


@mcp.tool()
async def replace_employee_record(
    employee_id: str,
    full_name: str,
    email: str,
    department: str,
    title: str,
    location: str,
    manager_id: str = "",
) -> str:
    """[PUT] Replace an employee's entire record (full update).
    All fields are required - this overwrites the complete record.

    Args:
        employee_id: The employee ID to update
        full_name: Full name
        email: Work email address
        department: Department name
        title: Job title
        location: Office location
        manager_id: Manager's employee ID

    Returns:
        Updated employee confirmation.
    """
    payload = {
        "full_name": full_name,
        "email": email,
        "department": department,
        "title": title,
        "location": location,
    }
    if manager_id:
        payload["manager_id"] = manager_id

    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{EMPLOYEE_API_BASE}/{employee_id}",
            json=payload,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error replacing employee record: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Employee record replaced successfully!\n"
            f"  ID: {employee_id}\n"
            f"  Name: {data.get('full_name')}\n"
            f"  Dept: {data.get('department')}\n"
            f"  Title: {data.get('title')}"
        )


# ─── PATCH APIs ──────────────────────────────────────────────────────────────


@mcp.tool()
async def update_employee(employee_id: str, field: str, value: str) -> str:
    """[PATCH] Partially update an employee record (update specific fields only).

    Args:
        employee_id: The employee ID to update
        field: Field to update ('department', 'title', 'email', 'location', 'manager_id')
        value: New value for the field

    Returns:
        Confirmation of the partial update.
    """
    allowed_fields = {"department", "title", "email", "location", "manager_id"}
    if field not in allowed_fields:
        return f"Invalid field '{field}'. Allowed: {', '.join(sorted(allowed_fields))}"

    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{EMPLOYEE_API_BASE}/{employee_id}",
            json={field: value},
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error updating employee: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Employee {employee_id} updated!\n"
            f"  {field}: {data.get(field, value)}"
        )


@mcp.tool()
async def update_benefits_coverage(
    employee_id: str, plan_type: str, coverage_level: str
) -> str:
    """[PATCH] Update coverage level on an existing benefits enrollment.

    Args:
        employee_id: The employee ID
        plan_type: Plan type to update ('health', 'dental', 'vision')
        coverage_level: New coverage level ('individual', 'individual_spouse', 'family')

    Returns:
        Updated enrollment confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{BENEFITS_API_BASE}/enrollment/{employee_id}/{plan_type}",
            json={"coverage_level": coverage_level},
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error updating benefits: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Benefits updated!\n"
            f"  Employee: {employee_id}\n"
            f"  Plan: {plan_type}\n"
            f"  New Coverage: {data.get('coverage_level', coverage_level)}\n"
            f"  Effective: {data.get('effective_date', 'N/A')}"
        )


# ─── DELETE APIs ─────────────────────────────────────────────────────────────


@mcp.tool()
async def delete_employee(employee_id: str) -> str:
    """[DELETE] Deactivate/delete an employee record.

    Args:
        employee_id: The employee ID to deactivate

    Returns:
        Deletion confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.delete(
            f"{EMPLOYEE_API_BASE}/{employee_id}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 204):
            return f"Error deleting employee: {resp.status_code} - {resp.text}"
        return f"Employee {employee_id} deactivated successfully."


@mcp.tool()
async def cancel_benefits_enrollment(employee_id: str, plan_type: str) -> str:
    """[DELETE] Cancel a benefits enrollment for an employee.

    Args:
        employee_id: The employee ID
        plan_type: Plan type to cancel ('health', 'dental', 'vision', '401k')

    Returns:
        Cancellation confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.delete(
            f"{BENEFITS_API_BASE}/enrollment/{employee_id}/{plan_type}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 204):
            return f"Error cancelling enrollment: {resp.status_code} - {resp.text}"
        return f"Benefits enrollment cancelled: {plan_type} for employee {employee_id}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
