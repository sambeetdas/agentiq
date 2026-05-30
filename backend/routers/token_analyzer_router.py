"""Token Analyzer — admin-only endpoint for per-invocation token/cost tracing."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend import models, schemas
from backend.auth import get_current_user
from backend.database import get_db

router = APIRouter(prefix="/api/token-analyzer", tags=["token-analyzer"])


def _require_admin(current_user):
    if current_user.role != "Administrator":
        raise HTTPException(status_code=403, detail="Admin access required.")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _feature_name(db: Session, feature_id: Optional[int]) -> Optional[str]:
    if not feature_id:
        return None
    f = db.query(models.AIFeature).filter(models.AIFeature.id == feature_id).first()
    return f.name if f else None


def _workflow_name(db: Session, feature_id: Optional[int]) -> Optional[str]:
    if not feature_id:
        return None
    f = db.query(models.AIFeature).filter(models.AIFeature.id == feature_id).first()
    if not f or f.feature_type != "workflow" or not f.workflow_id:
        return None
    wf = db.query(models.Workflow).filter(models.Workflow.id == f.workflow_id).first()
    return wf.name if wf else None


def _build_invocation_out(rec: models.QueryRecord, step_count: int, db: Session) -> schemas.TokenAnalyzerInvocationOut:
    f = db.query(models.AIFeature).filter(models.AIFeature.id == rec.feature_id).first() if rec.feature_id else None
    wf_name = None
    if f and f.feature_type == "workflow" and f.workflow_id:
        wf = db.query(models.Workflow).filter(models.Workflow.id == f.workflow_id).first()
        wf_name = wf.name if wf else None
    return schemas.TokenAnalyzerInvocationOut(
        correlation_id=rec.correlation_id or "",
        feature_id=rec.feature_id,
        feature_name=f.name if f else None,
        feature_type=f.feature_type if f else None,
        agent_name=rec.agent_name,
        workflow_name=wf_name,
        query=rec.query,
        status=rec.status,
        prompt_tokens=rec.prompt_tokens,
        candidates_tokens=rec.candidates_tokens,
        total_tokens=rec.total_tokens,
        processing_time_ms=rec.processing_time_ms,
        step_count=step_count,
        created_at=rec.created_at,
    )


# ── GET /api/token-analyzer/invocations ──────────────────────────────────────

@router.get("/invocations", response_model=schemas.TokenAnalyzerListResponse)
async def list_invocations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    feature_id: Optional[int] = None,
    agent_name: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    correlation_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    q = db.query(models.QueryRecord).filter(
        models.QueryRecord.correlation_id.isnot(None),
    )
    if correlation_id:
        q = q.filter(models.QueryRecord.correlation_id.ilike(f"%{correlation_id}%"))
    if feature_id is not None:
        q = q.filter(models.QueryRecord.feature_id == feature_id)
    if agent_name:
        q = q.filter(models.QueryRecord.agent_name == agent_name)
    if status and status != "All":
        q = q.filter(models.QueryRecord.status == status)
    if date_from:
        q = q.filter(models.QueryRecord.created_at >= datetime.strptime(date_from, "%Y-%m-%d"))
    if date_to:
        q = q.filter(models.QueryRecord.created_at <= datetime.strptime(date_to, "%Y-%m-%d"))
    if search:
        q = q.filter(models.QueryRecord.query.ilike(f"%{search}%"))

    total = q.count()
    records = (
        q.order_by(models.QueryRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Batch-fetch step counts
    correlation_ids = [r.correlation_id for r in records if r.correlation_id]
    step_counts: dict[str, int] = {}
    if correlation_ids:
        rows = (
            db.query(
                models.InvocationLog.correlation_id,
                func.count(models.InvocationLog.id).label("cnt"),
            )
            .filter(models.InvocationLog.correlation_id.in_(correlation_ids))
            .group_by(models.InvocationLog.correlation_id)
            .all()
        )
        step_counts = {r.correlation_id: r.cnt for r in rows}

    items = [_build_invocation_out(r, step_counts.get(r.correlation_id, 0), db) for r in records]
    return schemas.TokenAnalyzerListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


# ── GET /api/token-analyzer/invocations/{correlation_id} ─────────────────────

@router.get("/invocations/{correlation_id}", response_model=schemas.TokenAnalyzerInvocationDetail)
async def get_invocation_detail(
    correlation_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    rec = db.query(models.QueryRecord).filter(
        models.QueryRecord.correlation_id == correlation_id
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Invocation not found.")

    logs = (
        db.query(models.InvocationLog)
        .filter(models.InvocationLog.correlation_id == correlation_id)
        .order_by(models.InvocationLog.step_order)
        .all()
    )

    f = db.query(models.AIFeature).filter(models.AIFeature.id == rec.feature_id).first() if rec.feature_id else None

    return schemas.TokenAnalyzerInvocationDetail(
        correlation_id=correlation_id,
        query=rec.query,
        agent_name=rec.agent_name,
        feature_name=f.name if f else None,
        status=rec.status,
        prompt_tokens=rec.prompt_tokens,
        candidates_tokens=rec.candidates_tokens,
        total_tokens=rec.total_tokens,
        processing_time_ms=rec.processing_time_ms,
        created_at=rec.created_at,
        logs=[schemas.InvocationLogOut.model_validate(lg) for lg in logs],
    )


# ── GET /api/token-analyzer/summary ──────────────────────────────────────────

@router.get("/summary", response_model=List[schemas.TokenAnalyzerSummaryItem])
async def get_summary(
    group_by: str = Query(default="feature", pattern="^(feature|agent|workflow)$"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    _require_admin(current_user)

    base = db.query(models.QueryRecord).filter(
        models.QueryRecord.correlation_id.isnot(None)
    )

    if group_by == "agent":
        rows = (
            db.query(
                models.QueryRecord.agent_name,
                func.count(models.QueryRecord.id),
                func.coalesce(func.sum(models.QueryRecord.prompt_tokens), 0),
                func.coalesce(func.sum(models.QueryRecord.candidates_tokens), 0),
                func.coalesce(func.sum(models.QueryRecord.total_tokens), 0),
            )
            .filter(models.QueryRecord.correlation_id.isnot(None),
                    models.QueryRecord.agent_name.isnot(None))
            .group_by(models.QueryRecord.agent_name)
            .all()
        )
        return [
            schemas.TokenAnalyzerSummaryItem(
                group_key=r[0], group_label=r[0], group_type="agent",
                query_count=r[1], prompt_tokens=r[2],
                candidates_tokens=r[3], total_tokens=r[4],
            ) for r in rows
        ]

    if group_by == "workflow":
        rows = (
            db.query(
                models.AIFeature.workflow_id,
                models.Workflow.name,
                func.count(models.QueryRecord.id),
                func.coalesce(func.sum(models.QueryRecord.prompt_tokens), 0),
                func.coalesce(func.sum(models.QueryRecord.candidates_tokens), 0),
                func.coalesce(func.sum(models.QueryRecord.total_tokens), 0),
            )
            .join(models.AIFeature, models.QueryRecord.feature_id == models.AIFeature.id, isouter=True)
            .join(models.Workflow, models.AIFeature.workflow_id == models.Workflow.id, isouter=True)
            .filter(
                models.QueryRecord.correlation_id.isnot(None),
                models.AIFeature.feature_type == "workflow",
                models.Workflow.id.isnot(None),
            )
            .group_by(models.AIFeature.workflow_id, models.Workflow.name)
            .all()
        )
        return [
            schemas.TokenAnalyzerSummaryItem(
                group_key=str(r[0]), group_label=r[1] or f"Workflow #{r[0]}", group_type="workflow",
                query_count=r[2], prompt_tokens=r[3],
                candidates_tokens=r[4], total_tokens=r[5],
            ) for r in rows
        ]

    # default: by feature
    rows = (
        db.query(
            models.QueryRecord.feature_id,
            models.AIFeature.name,
            models.AIFeature.feature_type,
            func.count(models.QueryRecord.id),
            func.coalesce(func.sum(models.QueryRecord.prompt_tokens), 0),
            func.coalesce(func.sum(models.QueryRecord.candidates_tokens), 0),
            func.coalesce(func.sum(models.QueryRecord.total_tokens), 0),
        )
        .join(models.AIFeature, models.QueryRecord.feature_id == models.AIFeature.id, isouter=True)
        .filter(models.QueryRecord.correlation_id.isnot(None))
        .group_by(models.QueryRecord.feature_id, models.AIFeature.name, models.AIFeature.feature_type)
        .all()
    )
    return [
        schemas.TokenAnalyzerSummaryItem(
            group_key=str(r[0]) if r[0] else "unknown",
            group_label=r[1] or f"Feature #{r[0]}",
            group_type=f"feature:{r[2]}" if r[2] else "feature",
            query_count=r[3], prompt_tokens=r[4],
            candidates_tokens=r[5], total_tokens=r[6],
        ) for r in rows
    ]
