"""Workflow management — CRUD for agent workflow definitions.

GET    /api/workflows         → list all
POST   /api/workflows         → create
GET    /api/workflows/{id}    → get by id
PUT    /api/workflows/{id}    → update
DELETE /api/workflows/{id}    → delete
"""

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Workflow
from backend.schemas import WorkflowCreate, WorkflowOut, WorkflowUpdate

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def _row_to_out(row: Workflow) -> WorkflowOut:
    return WorkflowOut(
        id=row.id,
        name=row.name,
        workflow_code=getattr(row, "workflow_code", None),
        description=row.description or "",
        workflow_type=row.workflow_type or "multi",
        orchestrator_agent_name=row.orchestrator_agent_name,
        specialist_agent_names=(
            json.loads(row.specialist_agent_names)
            if row.specialist_agent_names else []
        ),
        is_deletable=row.is_deletable if row.is_deletable is not None else True,
        created_at=row.created_at,
    )


@router.get("", response_model=List[WorkflowOut])
async def list_workflows(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return [_row_to_out(r) for r in db.query(Workflow).order_by(Workflow.id).all()]


@router.post("", response_model=WorkflowOut)
async def create_workflow(
    data: WorkflowCreate,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    if db.query(Workflow).filter(Workflow.name == data.name).first():
        raise HTTPException(400, f"Workflow '{data.name}' already exists.")
    row = Workflow(
        name=data.name,
        workflow_code=data.workflow_code or None,
        description=data.description,
        workflow_type=data.workflow_type,
        orchestrator_agent_name=data.orchestrator_agent_name,
        specialist_agent_names=json.dumps(data.specialist_agent_names),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _row_to_out(row)


@router.get("/{workflow_id}", response_model=WorkflowOut)
async def get_workflow(workflow_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not row:
        raise HTTPException(404, "Workflow not found.")
    return _row_to_out(row)


@router.put("/{workflow_id}", response_model=WorkflowOut)
async def update_workflow(
    workflow_id: int,
    data: WorkflowUpdate,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    row = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not row:
        raise HTTPException(404, "Workflow not found.")
    if not (row.is_deletable if row.is_deletable is not None else True):
        raise HTTPException(403, f"Workflow '{row.name}' is a system workflow and cannot be modified.")
    if data.name is not None:
        conflict = db.query(Workflow).filter(
            Workflow.name == data.name, Workflow.id != workflow_id
        ).first()
        if conflict:
            raise HTTPException(400, f"Workflow '{data.name}' already exists.")
        row.name = data.name
    if data.workflow_code is not None:
        row.workflow_code = data.workflow_code or None
    if data.description is not None:
        row.description = data.description
    if data.workflow_type is not None:
        row.workflow_type = data.workflow_type
    if data.orchestrator_agent_name is not None:
        row.orchestrator_agent_name = data.orchestrator_agent_name
    if data.specialist_agent_names is not None:
        row.specialist_agent_names = json.dumps(data.specialist_agent_names)
    db.commit()
    db.refresh(row)
    return _row_to_out(row)


@router.delete("/{workflow_id}")
async def delete_workflow(workflow_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not row:
        raise HTTPException(404, "Workflow not found.")
    if not (row.is_deletable if row.is_deletable is not None else True):
        raise HTTPException(403, f"Workflow '{row.name}' is a system workflow and cannot be deleted.")
    db.delete(row)
    db.commit()
    return {"status": "deleted"}
