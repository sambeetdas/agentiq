"""MCP Server: Claims Management Project
Multiple APIs for insurance claims - policy, claims, documents.
Supports all HTTP methods: GET, POST, PUT, PATCH, DELETE.
Supports chained calls (e.g., find policy -> get claims -> get claim details).
"""

from mcp.server.fastmcp import FastMCP
import httpx
import os

mcp = FastMCP("claims_management")

# API base URLs for this project's services
CLAIMS_API_BASE = os.getenv("CLAIMS_API_BASE", "https://api.example.com/claims")
POLICY_API_BASE = os.getenv("POLICY_API_BASE", "https://api.example.com/policies")
API_TOKEN = os.getenv("CLAIMS_SVC_API_TOKEN", "")


def _headers() -> dict:
    h = {"Content-Type": "application/json"}
    if API_TOKEN:
        h["Authorization"] = f"Bearer {API_TOKEN}"
    return h


# ─── GET APIs ────────────────────────────────────────────────────────────────


@mcp.tool()
async def search_policy(policy_number: str = "", holder_name: str = "") -> str:
    """[GET] Search for an insurance policy by policy number or holder name.
    Returns policy ID needed for other calls.

    Args:
        policy_number: Full or partial policy number
        holder_name: Name of the policy holder

    Returns:
        Policy ID, number, holder name, type, and status.
    """
    params = {}
    if policy_number:
        params["policy_number"] = policy_number
    if holder_name:
        params["holder_name"] = holder_name

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{POLICY_API_BASE}/search",
            params=params,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error searching policies: {resp.status_code} - {resp.text}"
        data = resp.json()
        policies = data.get("results", [])
        if not policies:
            return "No policies found matching the criteria."
        results = []
        for pol in policies[:5]:
            results.append(
                f"  Policy ID: {pol['id']} | Number: {pol['policy_number']} | "
                f"Holder: {pol.get('holder_name', 'N/A')} | "
                f"Type: {pol.get('policy_type', 'N/A')} | Status: {pol.get('status', 'N/A')}"
            )
        return "Policies found:\n" + "\n".join(results)


@mcp.tool()
async def get_policy_details(policy_id: str) -> str:
    """[GET] Get full details of an insurance policy.

    Args:
        policy_id: The policy ID (obtained from search_policy)

    Returns:
        Complete policy details including coverage, premium, effective dates.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{POLICY_API_BASE}/{policy_id}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching policy {policy_id}: {resp.status_code} - {resp.text}"
        pol = resp.json()
        return (
            f"Policy Details:\n"
            f"  Number: {pol.get('policy_number')}\n"
            f"  Holder: {pol.get('holder_name')}\n"
            f"  Type: {pol.get('policy_type', 'N/A')}\n"
            f"  Coverage Amount: ${pol.get('coverage_amount', 'N/A')}\n"
            f"  Premium: ${pol.get('premium', 'N/A')}/month\n"
            f"  Effective: {pol.get('effective_date', 'N/A')} to {pol.get('expiry_date', 'N/A')}\n"
            f"  Status: {pol.get('status', 'N/A')}"
        )


@mcp.tool()
async def get_claims_for_policy(policy_id: str, status: str = "") -> str:
    """[GET] Get all claims filed under a specific policy.
    Use search_policy first to get the policy_id.

    Args:
        policy_id: The policy ID
        status: Optional filter - 'open', 'closed', 'pending', or empty for all

    Returns:
        List of claims with IDs, dates, amounts, and statuses.
    """
    params = {"policy_id": policy_id}
    if status:
        params["status"] = status

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            CLAIMS_API_BASE,
            params=params,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching claims for policy {policy_id}: {resp.status_code} - {resp.text}"
        data = resp.json()
        claims = data.get("claims", [])
        if not claims:
            return f"No claims found for policy {policy_id}."
        results = []
        for claim in claims:
            results.append(
                f"  Claim ID: {claim['id']} | Date: {claim.get('filed_date', 'N/A')} | "
                f"Amount: ${claim.get('amount', 'N/A')} | Status: {claim.get('status', 'N/A')}"
            )
        return f"Claims for policy {policy_id}:\n" + "\n".join(results)


@mcp.tool()
async def get_claim_details(claim_id: str) -> str:
    """[GET] Get detailed information about a specific claim.
    Use get_claims_for_policy first to find the claim_id.

    Args:
        claim_id: The claim ID

    Returns:
        Full claim details including description, documents, adjuster, timeline.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{CLAIMS_API_BASE}/{claim_id}",
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error fetching claim {claim_id}: {resp.status_code} - {resp.text}"
        claim = resp.json()
        return (
            f"Claim Details:\n"
            f"  Claim ID: {claim.get('id')}\n"
            f"  Policy: {claim.get('policy_number', 'N/A')}\n"
            f"  Filed: {claim.get('filed_date', 'N/A')}\n"
            f"  Type: {claim.get('claim_type', 'N/A')}\n"
            f"  Amount: ${claim.get('amount', 'N/A')}\n"
            f"  Status: {claim.get('status', 'N/A')}\n"
            f"  Description: {claim.get('description', 'N/A')}\n"
            f"  Adjuster: {claim.get('adjuster_name', 'N/A')}\n"
            f"  Last Updated: {claim.get('last_updated', 'N/A')}"
        )


# ─── POST APIs ───────────────────────────────────────────────────────────────


@mcp.tool()
async def create_policy(
    holder_name: str, policy_type: str, coverage_amount: float, premium: float
) -> str:
    """[POST] Create a new insurance policy.

    Args:
        holder_name: Name of the policy holder
        policy_type: Type of policy ('health', 'auto', 'property', 'life', 'liability')
        coverage_amount: Coverage amount in dollars
        premium: Monthly premium in dollars

    Returns:
        New policy ID and confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            POLICY_API_BASE,
            json={
                "holder_name": holder_name,
                "policy_type": policy_type,
                "coverage_amount": coverage_amount,
                "premium": premium,
            },
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 201):
            return f"Error creating policy: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Policy created successfully!\n"
            f"  Policy ID: {data.get('id')}\n"
            f"  Number: {data.get('policy_number')}\n"
            f"  Holder: {holder_name}\n"
            f"  Type: {policy_type}"
        )


@mcp.tool()
async def submit_claim(
    policy_id: str, claim_type: str, amount: float, description: str
) -> str:
    """[POST] Submit a new claim against a policy.

    Args:
        policy_id: The policy ID to file the claim against
        claim_type: Type of claim ('medical', 'property', 'auto', 'liability')
        amount: Claim amount in dollars
        description: Description of the claim

    Returns:
        New claim ID and confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            CLAIMS_API_BASE,
            json={
                "policy_id": policy_id,
                "claim_type": claim_type,
                "amount": amount,
                "description": description,
            },
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 201):
            return f"Error submitting claim: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Claim submitted successfully!\n"
            f"  Claim ID: {data.get('id')}\n"
            f"  Status: {data.get('status', 'pending')}\n"
            f"  Reference: {data.get('reference_number', 'N/A')}"
        )


# ─── PUT APIs ────────────────────────────────────────────────────────────────


@mcp.tool()
async def replace_policy(
    policy_id: str,
    holder_name: str,
    policy_type: str,
    coverage_amount: float,
    premium: float,
    status: str = "active",
) -> str:
    """[PUT] Replace an entire policy record (full update).
    All fields are required - this overwrites the complete policy.

    Args:
        policy_id: The policy ID to replace
        holder_name: Policy holder name
        policy_type: Policy type
        coverage_amount: Coverage amount in dollars
        premium: Monthly premium in dollars
        status: Policy status ('active', 'suspended', 'cancelled')

    Returns:
        Updated policy confirmation.
    """
    async with httpx.AsyncClient() as client:
        resp = await client.put(
            f"{POLICY_API_BASE}/{policy_id}",
            json={
                "holder_name": holder_name,
                "policy_type": policy_type,
                "coverage_amount": coverage_amount,
                "premium": premium,
                "status": status,
            },
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error replacing policy: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Policy replaced successfully!\n"
            f"  Policy ID: {policy_id}\n"
            f"  Holder: {data.get('holder_name')}\n"
            f"  Coverage: ${data.get('coverage_amount')}\n"
            f"  Status: {data.get('status')}"
        )


# ─── PATCH APIs ──────────────────────────────────────────────────────────────


@mcp.tool()
async def update_policy(policy_id: str, field: str, value: str) -> str:
    """[PATCH] Partially update a policy (update specific fields only).

    Args:
        policy_id: The policy ID to update
        field: Field to update ('coverage_amount', 'premium', 'status', 'holder_name')
        value: New value for the field

    Returns:
        Confirmation of the partial update.
    """
    allowed_fields = {"coverage_amount", "premium", "status", "holder_name"}
    if field not in allowed_fields:
        return f"Invalid field '{field}'. Allowed: {', '.join(sorted(allowed_fields))}"

    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{POLICY_API_BASE}/{policy_id}",
            json={field: value},
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error updating policy: {resp.status_code} - {resp.text}"
        data = resp.json()
        return f"Policy {policy_id} updated!\n  {field}: {data.get(field, value)}"


@mcp.tool()
async def update_claim_status(claim_id: str, status: str, notes: str = "") -> str:
    """[PATCH] Update the status of a claim.

    Args:
        claim_id: The claim ID to update
        status: New status ('pending', 'under_review', 'approved', 'denied', 'closed')
        notes: Optional notes about the status change

    Returns:
        Updated claim status confirmation.
    """
    payload = {"status": status}
    if notes:
        payload["notes"] = notes

    async with httpx.AsyncClient() as client:
        resp = await client.patch(
            f"{CLAIMS_API_BASE}/{claim_id}",
            json=payload,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            return f"Error updating claim status: {resp.status_code} - {resp.text}"
        data = resp.json()
        return (
            f"Claim {claim_id} status updated!\n"
            f"  New Status: {data.get('status', status)}\n"
            f"  Last Updated: {data.get('last_updated', 'N/A')}"
        )


# ─── DELETE APIs ─────────────────────────────────────────────────────────────


@mcp.tool()
async def cancel_policy(policy_id: str, reason: str = "") -> str:
    """[DELETE] Cancel/terminate an insurance policy.

    Args:
        policy_id: The policy ID to cancel
        reason: Optional reason for cancellation

    Returns:
        Cancellation confirmation.
    """
    params = {}
    if reason:
        params["reason"] = reason

    async with httpx.AsyncClient() as client:
        resp = await client.delete(
            f"{POLICY_API_BASE}/{policy_id}",
            params=params,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 204):
            return f"Error cancelling policy: {resp.status_code} - {resp.text}"
        return f"Policy {policy_id} cancelled successfully."


@mcp.tool()
async def withdraw_claim(claim_id: str, reason: str = "") -> str:
    """[DELETE] Withdraw/cancel a pending claim.

    Args:
        claim_id: The claim ID to withdraw
        reason: Optional reason for withdrawal

    Returns:
        Withdrawal confirmation.
    """
    params = {}
    if reason:
        params["reason"] = reason

    async with httpx.AsyncClient() as client:
        resp = await client.delete(
            f"{CLAIMS_API_BASE}/{claim_id}",
            params=params,
            headers=_headers(),
            timeout=30,
        )
        if resp.status_code not in (200, 204):
            return f"Error withdrawing claim: {resp.status_code} - {resp.text}"
        return f"Claim {claim_id} withdrawn successfully."


if __name__ == "__main__":
    mcp.run(transport="stdio")
