from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


class InvokeRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    user_id: str = "user"
    feature_id: Optional[int] = None


class ToolExecution(BaseModel):
    tool_name: str
    agent_name: str = "query_agent"
    status: str
    duration_ms: float


class InvokeResponse(BaseModel):
    query: str
    session_id: str
    response: str
    processing_time_ms: float
    tools_executed: List[ToolExecution]
    agent_name: str = "query_agent"
    feature_id: Optional[int] = None
    prompt_tokens:     Optional[int] = None
    candidates_tokens: Optional[int] = None
    total_tokens:      Optional[int] = None


class QueryRecordOut(BaseModel):
    id: int
    session_id: str
    query: str
    response: Optional[str] = None
    tools_executed: Optional[str] = None
    processing_time_ms: Optional[float] = None
    status: str
    feature_id: Optional[int] = None
    correlation_id: Optional[str] = None
    created_at: datetime
    prompt_tokens:     Optional[int] = None
    candidates_tokens: Optional[int] = None
    total_tokens:      Optional[int] = None

    class Config:
        from_attributes = True


# ── Token Analyzer schemas ─────────────────────────────────────────────────────

class InvocationLogOut(BaseModel):
    id:             int
    correlation_id: str
    feature_id:     Optional[int] = None
    step_order:     int
    step_type:      str
    agent_name:     Optional[str] = None
    step_name:      Optional[str] = None
    input_text:     Optional[str] = None
    output_text:    Optional[str] = None
    status:         str
    duration_ms:    Optional[float] = None
    created_at:     datetime

    class Config:
        from_attributes = True


class TokenAnalyzerInvocationOut(BaseModel):
    correlation_id:    str
    feature_id:        Optional[int] = None
    feature_name:      Optional[str] = None
    feature_type:      Optional[str] = None
    agent_name:        Optional[str] = None
    workflow_name:     Optional[str] = None
    query:             str
    status:            str
    prompt_tokens:     Optional[int] = None
    candidates_tokens: Optional[int] = None
    total_tokens:      Optional[int] = None
    processing_time_ms: Optional[float] = None
    step_count:        int = 0
    created_at:        datetime


class TokenAnalyzerInvocationDetail(BaseModel):
    correlation_id: str
    query:          str
    agent_name:     Optional[str] = None
    feature_name:   Optional[str] = None
    status:         str
    prompt_tokens:  Optional[int] = None
    candidates_tokens: Optional[int] = None
    total_tokens:   Optional[int] = None
    processing_time_ms: Optional[float] = None
    created_at:     datetime
    logs:           List["InvocationLogOut"]


class TokenAnalyzerSummaryItem(BaseModel):
    group_key:         str
    group_label:       str
    group_type:        str    # feature | agent | workflow
    query_count:       int
    prompt_tokens:     int
    candidates_tokens: int
    total_tokens:      int


class TokenAnalyzerListResponse(BaseModel):
    items:       List[TokenAnalyzerInvocationOut]
    total:       int
    page:        int
    page_size:   int
    total_pages: int


class QueryHistoryResponse(BaseModel):
    items: List[QueryRecordOut]
    total: int
    page: int
    page_size: int
    total_pages: int


# ── Workflow schemas ──────────────────────────────────────────────────────────

class WorkflowCreate(BaseModel):
    name: str                          # Workflow Name (display)
    workflow_code: Optional[str] = None  # Workflow Code (machine identifier)
    description: str = ""
    workflow_type: str = "multi"
    orchestrator_agent_name: Optional[str] = None
    specialist_agent_names: List[str] = []


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    workflow_code: Optional[str] = None
    description: Optional[str] = None
    workflow_type: Optional[str] = None
    orchestrator_agent_name: Optional[str] = None
    specialist_agent_names: Optional[List[str]] = None


class WorkflowOut(BaseModel):
    id: int
    name: str
    workflow_code: Optional[str] = None
    description: Optional[str] = None
    workflow_type: str
    orchestrator_agent_name: Optional[str] = None
    specialist_agent_names: List[str] = []
    is_deletable: bool = True
    created_at: datetime

    class Config:
        from_attributes = True


# ── AI Feature schemas ────────────────────────────────────────────────────────

class AIFeatureCreate(BaseModel):
    name: str
    feature_code: str
    description: str = ""
    icon: str = "search"
    color: str = "#1B4F8A"
    feature_type: str = "workflow"
    agent_name: Optional[str] = None
    workflow_id: Optional[int] = None
    sort_order: int = 0


class AIFeatureUpdate(BaseModel):
    name: Optional[str] = None
    feature_code: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    feature_type: Optional[str] = None
    agent_name: Optional[str] = None
    workflow_id: Optional[int] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = None


class AIFeatureOut(BaseModel):
    id: int
    name: str
    feature_code: Optional[str] = None
    description: Optional[str] = None
    icon: str
    color: str
    feature_type: str
    agent_name: Optional[str] = None
    workflow_id: Optional[int] = None
    is_active: bool
    sort_order: int
    is_deletable: bool
    created_at: datetime

    class Config:
        from_attributes = True
