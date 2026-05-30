# Analytics endpoint - aggregated query metrics for the dashboard.

import json
from collections import Counter
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import QueryRecord, AIFeature as AIFeatureModel

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class DayBucket(BaseModel):
    date: str
    count: int


class TimeBucket(BaseModel):
    date: str
    avg_ms: int


class ToolStat(BaseModel):
    tool: str
    count: int


class McpStat(BaseModel):
    server: str
    tool_count: int


class AgentTokenStat(BaseModel):
    agent_name:        str
    total_tokens:      int
    prompt_tokens:     int
    candidates_tokens: int
    query_count:       int


class FeatureTokenStat(BaseModel):
    feature_id:        int
    feature_name:      str
    total_tokens:      int
    prompt_tokens:     int
    candidates_tokens: int
    query_count:       int


class AnalyticsResponse(BaseModel):
    total: int
    today: int
    week: int
    success: int
    error: int
    success_rate: int
    avg_processing_ms: int
    queries_per_day: List[DayBucket]
    avg_time_per_day: List[TimeBucket]
    top_tools: List[ToolStat]
    mcp_servers: List[McpStat]
    total_tokens:      int
    tokens_by_agent:   List[AgentTokenStat]
    tokens_by_feature: List[FeatureTokenStat]


# ── Route ────────────────────────────────────────────────────────────────────

@router.get("", response_model=AnalyticsResponse)
async def get_analytics(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    base = db.query(QueryRecord).filter(QueryRecord.user_id == current_user.id)

    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)

    total = base.count()
    today_count = base.filter(QueryRecord.created_at >= today_start).count()
    week_count = base.filter(QueryRecord.created_at >= week_start).count()
    success_count = base.filter(QueryRecord.status == "success").count()
    error_count = total - success_count

    avg_ms = db.query(func.avg(QueryRecord.processing_time_ms)).filter(
        QueryRecord.user_id == current_user.id,
        QueryRecord.processing_time_ms.isnot(None),
    ).scalar() or 0

    # Queries per day and avg time per day — last 7 days
    queries_per_day: List[DayBucket] = []
    avg_time_per_day: List[TimeBucket] = []
    for i in range(6, -1, -1):
        day_start = today_start - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        label = day_start.strftime("%b %d")

        day_q = base.filter(QueryRecord.created_at >= day_start, QueryRecord.created_at < day_end)
        queries_per_day.append(DayBucket(date=label, count=day_q.count()))

        day_avg = db.query(func.avg(QueryRecord.processing_time_ms)).filter(
            QueryRecord.user_id == current_user.id,
            QueryRecord.created_at >= day_start,
            QueryRecord.created_at < day_end,
            QueryRecord.processing_time_ms.isnot(None),
        ).scalar() or 0
        avg_time_per_day.append(TimeBucket(date=label, avg_ms=round(day_avg)))

    # Tool usage — parse tools_executed JSON
    tool_counter: Counter = Counter()
    for rec in base.filter(QueryRecord.tools_executed.isnot(None)).all():
        try:
            for t in json.loads(rec.tools_executed or "[]"):
                name = t.get("tool_name", "unknown")
                tool_counter[name] += 1
        except Exception:
            pass
    top_tools = [ToolStat(tool=n, count=c) for n, c in tool_counter.most_common(8)]

    # MCP server stats — read mcp_servers directory directly
    mcp_stats: List[McpStat] = []
    try:
        import os
        from backend.routers.mcp_router import _MCP_DIR, _parse_server_file, _build_server, _load_metadata
        if os.path.isdir(_MCP_DIR):
            for entry in sorted(os.listdir(_MCP_DIR)):
                server_dir = os.path.join(_MCP_DIR, entry)
                if not os.path.isdir(server_dir):
                    continue
                script = os.path.join(server_dir, "server.py")
                parsed = _parse_server_file(script) if os.path.isfile(script) else None
                if parsed is None:
                    parsed = {"server_name": entry, "module_doc": "", "tools": []}
                meta = _load_metadata(server_dir)
                srv = _build_server(entry, parsed, meta)
                mcp_stats.append(McpStat(server=srv.display_name, tool_count=srv.tool_count))
    except Exception:
        pass

    # ── Token aggregations ───────────────────────────────────────────────────
    grand_total_tokens = db.query(
        func.coalesce(func.sum(QueryRecord.total_tokens), 0)
    ).filter(QueryRecord.user_id == current_user.id).scalar() or 0

    agent_rows = db.query(
        QueryRecord.agent_name,
        func.coalesce(func.sum(QueryRecord.total_tokens), 0),
        func.coalesce(func.sum(QueryRecord.prompt_tokens), 0),
        func.coalesce(func.sum(QueryRecord.candidates_tokens), 0),
        func.count(QueryRecord.id),
    ).filter(
        QueryRecord.user_id == current_user.id,
        QueryRecord.agent_name.isnot(None),
    ).group_by(QueryRecord.agent_name).all()

    tokens_by_agent = sorted(
        [AgentTokenStat(agent_name=r[0], total_tokens=r[1], prompt_tokens=r[2],
                        candidates_tokens=r[3], query_count=r[4])
         for r in agent_rows if r[1] > 0],
        key=lambda x: x.total_tokens, reverse=True,
    )

    feature_rows = db.query(
        QueryRecord.feature_id,
        AIFeatureModel.name,
        func.coalesce(func.sum(QueryRecord.total_tokens), 0),
        func.coalesce(func.sum(QueryRecord.prompt_tokens), 0),
        func.coalesce(func.sum(QueryRecord.candidates_tokens), 0),
        func.count(QueryRecord.id),
    ).join(
        AIFeatureModel, QueryRecord.feature_id == AIFeatureModel.id, isouter=True
    ).filter(
        QueryRecord.user_id == current_user.id,
        QueryRecord.feature_id.isnot(None),
    ).group_by(QueryRecord.feature_id, AIFeatureModel.name).all()

    tokens_by_feature = sorted(
        [FeatureTokenStat(feature_id=r[0], feature_name=r[1] or f"Feature #{r[0]}",
                          total_tokens=r[2], prompt_tokens=r[3],
                          candidates_tokens=r[4], query_count=r[5])
         for r in feature_rows if r[2] > 0],
        key=lambda x: x.total_tokens, reverse=True,
    )

    return AnalyticsResponse(
        total=total,
        today=today_count,
        week=week_count,
        success=success_count,
        error=error_count,
        success_rate=round(success_count / total * 100) if total > 0 else 0,
        avg_processing_ms=round(avg_ms),
        queries_per_day=queries_per_day,
        avg_time_per_day=avg_time_per_day,
        top_tools=top_tools,
        mcp_servers=mcp_stats,
        total_tokens=grand_total_tokens,
        tokens_by_agent=tokens_by_agent,
        tokens_by_feature=tokens_by_feature,
    )
