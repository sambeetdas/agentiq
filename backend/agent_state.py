"""Shared runner state — initialised once in main.py lifespan."""
from typing import Optional, Dict
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

runner: Optional[Runner] = None
session_service: Optional[InMemorySessionService] = None
runners: Dict[str, Runner] = {}  # per-agent runner cache keyed by agent_name
