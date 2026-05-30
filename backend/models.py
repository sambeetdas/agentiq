from sqlalchemy import Column, Integer, String, DateTime, Float, Text, Boolean
from sqlalchemy.sql import func
from backend.database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default="Consultant")
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())


class AgentPrompt(Base):
    __tablename__ = "agent_prompts"
    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String, unique=True, nullable=False)   # machine code, e.g. query_agent
    display_name = Column(String, nullable=True)               # human label, e.g. "Query Agent"
    instruction = Column(Text, nullable=False)
    sections = Column(Text, nullable=True)          # JSON array of PromptSection
    description = Column(Text, nullable=True)
    role = Column(String, default="specialist")     # orchestrator | specialist | standalone
    icon = Column(String, default="smart_toy")
    color = Column(String, default="#1B4F8A")
    mcp_server_names = Column(Text, nullable=True)  # JSON array of MCP server names
    is_deletable = Column(Boolean, default=True)


class Workflow(Base):
    __tablename__ = "workflows"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)         # display name
    workflow_code = Column(String, unique=True, nullable=True, index=True)  # machine code
    description = Column(Text, nullable=True)
    workflow_type = Column(String, default="multi")  # single | multi | sequential
    orchestrator_agent_name = Column(String, nullable=True)
    specialist_agent_names = Column(Text, nullable=True)  # JSON array
    is_deletable = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())


class AIFeature(Base):
    __tablename__ = "ai_features"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    feature_code = Column(String, unique=True, nullable=True, index=True)
    description = Column(Text, nullable=True)
    icon = Column(String, default="search")
    color = Column(String, default="#1B4F8A")
    feature_type = Column(String, default="workflow")  # agent | workflow
    agent_name = Column(String, nullable=True)
    workflow_id = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    is_deletable = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())


class QueryRecord(Base):
    __tablename__ = "query_records"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True, nullable=False)
    user_id = Column(Integer, index=True, nullable=False)
    query = Column(Text, nullable=False)
    response = Column(Text, nullable=True)
    tools_executed = Column(Text, nullable=True)  # JSON array string
    processing_time_ms = Column(Float, nullable=True)
    prompt_tokens     = Column(Integer, nullable=True)
    candidates_tokens = Column(Integer, nullable=True)
    total_tokens      = Column(Integer, nullable=True)
    status = Column(String, default="success")    # success / error
    agent_name = Column(String, nullable=True)
    feature_id = Column(Integer, nullable=True)
    correlation_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=func.now())


class InvocationLog(Base):
    """Per-step execution log linked by correlation_id to a QueryRecord."""
    __tablename__ = "invocation_logs"
    id             = Column(Integer, primary_key=True, index=True)
    correlation_id = Column(String, index=True, nullable=False)
    feature_id     = Column(Integer, nullable=True, index=True)
    step_order     = Column(Integer, nullable=False, default=0)
    step_type      = Column(String, nullable=False)   # user_query | tool_call | agent_response
    agent_name     = Column(String, nullable=True)
    step_name      = Column(String, nullable=True)    # tool name / "Response"
    input_text     = Column(Text, nullable=True)
    output_text    = Column(Text, nullable=True)
    status         = Column(String, default="success")
    duration_ms    = Column(Float, nullable=True)
    created_at     = Column(DateTime, default=func.now())


class UserApiToken(Base):
    __tablename__ = "user_api_tokens"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    token_jti = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=func.now())
