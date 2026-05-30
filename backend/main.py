# AgentIQ - FastAPI backend (consolidated entry point).
# All domain logic lives in separate routers under backend/routers/.

import sys
import site

_user_site = site.getusersitepackages()
if _user_site in sys.path:
    sys.path.remove(_user_site)
sys.path.insert(0, _user_site)

import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from sqlalchemy import inspect, text

from backend import agent_state
from backend.agent import create_agent
from backend.database import Base, engine
from backend.routers import auth_router, invoke_router, history_router, mcp_router, agent_router, users_router, analytics_router
from backend.routers import workflow_router, feature_router, api_token_router, external_router
from backend.routers import token_analyzer_router
from backend.seed import seed_database

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s - %(message)s")


def _migrate_db():
    inspector = inspect(engine)
    if "ai_features" in inspector.get_table_names():
        existing = {c["name"] for c in inspector.get_columns("ai_features")}
        with engine.connect() as conn:
            if "feature_code" not in existing:
                conn.execute(text("ALTER TABLE ai_features ADD COLUMN feature_code VARCHAR"))
                conn.execute(text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_ai_features_feature_code "
                    "ON ai_features (feature_code) WHERE feature_code IS NOT NULL"
                ))
                conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # DB setup
    Base.metadata.create_all(bind=engine)
    _migrate_db()
    seed_database()

    # Create the default ADK runner once at startup
    agent_state.session_service = InMemorySessionService()
    _default_runner = Runner(
        agent=create_agent(),
        app_name="agentiq",
        session_service=agent_state.session_service,
    )
    agent_state.runner = _default_runner
    agent_state.runners["query_agent"] = _default_runner
    yield


app = FastAPI(
    title="AgentIQ API",
    description="Multi-source intelligent agent for Health & Benefits consulting",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200", "http://localhost:4000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -- Controllers --
app.include_router(auth_router.router)       # /api/auth/*
app.include_router(invoke_router.router)     # /api/invoke
app.include_router(history_router.router)    # /api/history/*
app.include_router(mcp_router.router)        # /api/mcp
app.include_router(agent_router.router)      # /api/agent
app.include_router(users_router.router)      # /api/users
app.include_router(analytics_router.router)  # /api/analytics
app.include_router(workflow_router.router)   # /api/workflows
app.include_router(feature_router.router)    # /api/features
app.include_router(api_token_router.router)  # /api/token
app.include_router(external_router.router)   # /api/external
app.include_router(token_analyzer_router.router)  # /api/token-analyzer


@app.get("/health", tags=["health"])
async def health():
    return {"status": "healthy", "app": "AgentIQ"}
