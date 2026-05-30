"""Agent configuration endpoints — full CRUD, all sections editable.

GET    /api/agent/all    → list all agents
GET    /api/agent/{name} → agent by name
POST   /api/agent        → create agent
PUT    /api/agent/{name} → update agent (sections + metadata)
DELETE /api/agent/{name} → delete agent
"""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import AgentPrompt
from backend.auth import get_current_user

router = APIRouter(prefix="/api/agent", tags=["agent"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class PromptSection(BaseModel):
    key: str
    title: str
    content: str
    locked: bool = False


class AgentConfig(BaseModel):
    name: str                    # agent_name — machine code (e.g. query_agent)
    display_name: str = ""       # human-readable label (e.g. "Query Agent")
    description: str = ""
    instruction: str
    sections: List[PromptSection]
    role: str = "specialist"
    icon: str = "smart_toy"
    color: str = "#1B4F8A"
    mcp_server_names: List[str] = []
    is_deletable: bool = True


class AgentCreate(BaseModel):
    name: str                    # agent_code
    display_name: str = ""       # agent name
    description: str = ""
    sections: List[PromptSection] = []
    role: str = "specialist"
    icon: str = "smart_toy"
    color: str = "#1B4F8A"
    mcp_server_names: List[str] = []


class AgentUpdate(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    sections: Optional[List[PromptSection]] = None  # full replacement
    role: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    mcp_server_names: Optional[List[str]] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _row_to_config(row: AgentPrompt) -> AgentConfig:
    sections: List[PromptSection] = []
    if row.sections:
        try:
            for s in json.loads(row.sections):
                sections.append(PromptSection(**{**s, "locked": False}))
        except Exception:
            pass
    mcp_server_names: List[str] = []
    if row.mcp_server_names:
        try:
            mcp_server_names = json.loads(row.mcp_server_names)
        except Exception:
            pass
    return AgentConfig(
        name=row.agent_name,
        display_name=row.display_name or "",
        description=row.description or "",
        instruction=row.instruction,
        sections=sections,
        role=row.role or "specialist",
        icon=row.icon or "smart_toy",
        color=row.color or "#1B4F8A",
        mcp_server_names=mcp_server_names,
        is_deletable=row.is_deletable if row.is_deletable is not None else True,
    )


def _get_row(name: str, db: Session) -> AgentPrompt:
    row = db.query(AgentPrompt).filter(AgentPrompt.agent_name == name).first()
    if not row:
        raise HTTPException(404, f"Agent '{name}' not found.")
    return row


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/all", response_model=List[AgentConfig])
async def list_all_agents(db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = db.query(AgentPrompt).order_by(AgentPrompt.id).all()
    return [_row_to_config(r) for r in rows]


@router.post("", response_model=AgentConfig)
async def create_agent(data: AgentCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.query(AgentPrompt).filter(AgentPrompt.agent_name == data.name).first():
        raise HTTPException(400, f"Agent '{data.name}' already exists.")
    sections = [s.model_dump() for s in data.sections]
    instruction = "\n\n".join(s["content"] for s in sections)
    row = AgentPrompt(
        agent_name=data.name,
        display_name=data.display_name or data.name.replace("_", " ").title(),
        instruction=instruction,
        sections=json.dumps(sections),
        description=data.description,
        role=data.role,
        icon=data.icon,
        color=data.color,
        mcp_server_names=json.dumps(data.mcp_server_names),
        is_deletable=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _row_to_config(row)


@router.get("", response_model=AgentConfig)
async def get_agent_config(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return _row_to_config(_get_row("query_agent", db))


@router.get("/{name}", response_model=AgentConfig)
async def get_agent_by_name(name: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    return _row_to_config(_get_row(name, db))


@router.put("/{name}", response_model=AgentConfig)
async def update_agent_by_name(
    name: str,
    data: AgentUpdate,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    row = _get_row(name, db)
    if not (row.is_deletable if row.is_deletable is not None else True):
        raise HTTPException(403, "System agents cannot be modified.")
    if data.display_name is not None:
        row.display_name = data.display_name
    if data.description is not None:
        row.description = data.description
    if data.role is not None:
        row.role = data.role
    if data.icon is not None:
        row.icon = data.icon
    if data.color is not None:
        row.color = data.color
    if data.mcp_server_names is not None:
        row.mcp_server_names = json.dumps(data.mcp_server_names)
    sections_changed = data.sections is not None
    if sections_changed:
        sections = [s.model_dump() for s in data.sections]
        row.sections = json.dumps(sections)
        row.instruction = "\n\n".join(s["content"] for s in sections)
    db.commit()
    db.refresh(row)

    if sections_changed:
        _rebuild_runner(name)

    return _row_to_config(row)


def _rebuild_runner(agent_name: str):
    """Recreate the cached runner for agent_name so prompt changes take effect immediately."""
    try:
        from backend import agent_state
        from backend.agent import create_agent, create_agent_for
        from google.adk.runners import Runner

        if agent_name == "query_agent":
            new_agent = create_agent()
        else:
            new_agent = create_agent_for(agent_name)

        new_runner = Runner(
            agent=new_agent,
            app_name="agentiq",
            session_service=agent_state.session_service,
        )
        agent_state.runners[agent_name] = new_runner
        if agent_name == "query_agent":
            agent_state.runner = new_runner  # keep global alias in sync
    except Exception:
        pass  # non-fatal — old runner keeps working


@router.delete("/{name}")
async def delete_agent(name: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = _get_row(name, db)
    if not (row.is_deletable if row.is_deletable is not None else True):
        raise HTTPException(400, "This agent cannot be deleted.")
    db.delete(row)
    db.commit()
    return {"status": "deleted"}
