"""Core agent invocation logic — shared by invoke_router and external_router."""

import asyncio
import json
import logging
import time
import traceback
import uuid
from typing import Optional

from fastapi import HTTPException
from google.genai import types
from sqlalchemy.orm import Session

from google.adk.runners import Runner

from backend import agent_state, models, schemas

logger = logging.getLogger(__name__)


def _estimate_tokens(
    prompt_text: str,
    response_text: str,
) -> tuple[Optional[int], Optional[int], Optional[int]]:
    """
    Estimate (prompt_tokens, candidates_tokens, total_tokens) from raw text.
    Uses tiktoken (cl100k_base / GPT-4 encoding) when available, falls back
    to the classic ~4-chars-per-token heuristic.
    """
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        p = len(enc.encode(prompt_text))
        c = len(enc.encode(response_text)) if response_text else 0
    except Exception:
        p = max(1, len(prompt_text) // 4)
        c = max(0, len(response_text) // 4) if response_text else 0

    total = p + c
    return (
        p     if p     > 0 else None,
        c     if c     > 0 else None,
        total if total > 0 else None,
    )


def _build_invocation_logs(
    db: Session,
    correlation_id: str,
    feature_id: Optional[int],
    query: str,
    target_agent: str,
    tools_executed: list,
    final_response: str,
    responding_agent: str,
    status: str,
    elapsed_ms: float,
) -> None:
    """Insert a chain of InvocationLog rows for one invocation."""
    _TRUNCATE = 2000  # max chars stored per input/output
    order = 0

    db.add(models.InvocationLog(
        correlation_id=correlation_id,
        feature_id=feature_id,
        step_order=order,
        step_type="user_query",
        agent_name=target_agent,
        step_name="User Input",
        input_text=query[:_TRUNCATE],
        status="success",
    ))
    order += 1

    for tool in tools_executed:
        db.add(models.InvocationLog(
            correlation_id=correlation_id,
            feature_id=feature_id,
            step_order=order,
            step_type="tool_call",
            agent_name=tool.agent_name,
            step_name=tool.tool_name,
            status=tool.status,
            duration_ms=tool.duration_ms,
        ))
        order += 1

    db.add(models.InvocationLog(
        correlation_id=correlation_id,
        feature_id=feature_id,
        step_order=order,
        step_type="agent_response",
        agent_name=responding_agent,
        step_name="Response",
        output_text=(final_response or "")[:_TRUNCATE],
        status=status,
        duration_ms=elapsed_ms,
    ))


def _get_runner(agent_name: str, db: Session) -> Runner:
    """Return a cached runner for agent_name, building one on first use."""
    if agent_name in agent_state.runners:
        return agent_state.runners[agent_name]
    from backend.agent import create_agent_for
    new_runner = Runner(
        agent=create_agent_for(agent_name, db),
        app_name="agentiq",
        session_service=agent_state.session_service,
    )
    agent_state.runners[agent_name] = new_runner
    return new_runner


async def _run_swagger_to_mcp_workflow(
    query: str,
    session_id: str,
    correlation_id: str,
    feature_id: Optional[int],
    user: models.User,
    db: Session,
    start: float,
) -> schemas.InvokeResponse:
    """
    Execute the Swagger-to-MCP 2-agent workflow.
    Validates that user_input is a Swagger URL or raw OpenAPI spec, then runs
    the engineering + Agent1 (swagger_converter) + Agent2 (swagger_verifier) pipeline.
    """
    # Late import — mcp_router already imports run_invoke, must stay lazy
    from fastapi import HTTPException as _HTTPException
    from backend.routers.mcp_router import (
        _fetch_spec_text,
        _parse_spec,
        _detect_auth_from_spec,
        _ai_only_generate_mcp,
        _extract_tool_names,
    )

    q = query.strip()
    raw: str = ""

    try:
        if q.startswith("http://") or q.startswith("https://"):
            raw = await _fetch_spec_text(q)
        else:
            try:
                candidate = _parse_spec(q)
            except _HTTPException:
                raise ValueError(
                    "Could not parse input as JSON or YAML. "
                    "user_input must be a Swagger/OpenAPI URL or raw spec."
                )
            if "paths" not in candidate:
                raise ValueError(
                    "The provided spec does not appear to be a valid Swagger/OpenAPI document "
                    "('paths' key is missing)."
                )
            raw = q

        spec = _parse_spec(raw)
        if not isinstance(spec, dict) or "paths" not in spec:
            raise ValueError("Invalid OpenAPI spec: 'paths' object not found.")

    except (_HTTPException, ValueError) as exc:
        detail = exc.detail if hasattr(exc, "detail") else str(exc)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        error_msg = f"Error: {detail}"
        _pt, _ct, _tt = _estimate_tokens(query, error_msg)
        db.add(models.QueryRecord(
            session_id=session_id, user_id=user.id, query=query,
            response=error_msg, tools_executed=json.dumps([]),
            processing_time_ms=elapsed_ms, status="error",
            agent_name="swagger_converter", feature_id=feature_id,
            correlation_id=correlation_id,
            prompt_tokens=_pt, candidates_tokens=_ct, total_tokens=_tt,
        ))
        db.commit()
        raise HTTPException(status_code=400, detail=detail)

    info = spec.get("info", {})
    server_name = "generated_mcp"
    display_name = info.get("title", "Generated MCP Server")
    description = (info.get("description") or "").replace("\n", " ")
    detected = _detect_auth_from_spec(spec)

    source, generation_method, llm_notes = await _ai_only_generate_mcp(
        spec=spec,
        server_name=server_name,
        display_name=display_name,
        description=description,
        db=db,
        user=user,
    )

    tool_names = _extract_tool_names(source)
    lines = [
        f"Generated MCP server with {len(tool_names)} tool(s) (method: {generation_method}).",
        f"Auth detected: {detected.message}",
    ]
    if llm_notes:
        lines.append(f"Note: {llm_notes}")
    lines.append(f"\nTools: {', '.join(tool_names) if tool_names else 'none'}")
    lines.append(f"\n```python\n{source}\n```")
    response_text = "\n".join(lines)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    _pt, _ct, _tt = _estimate_tokens(query, response_text)
    db.add(models.QueryRecord(
        session_id=session_id, user_id=user.id, query=query,
        response=response_text, tools_executed=json.dumps([]),
        processing_time_ms=elapsed_ms, status="success",
        agent_name="swagger_converter", feature_id=feature_id,
        correlation_id=correlation_id,
        prompt_tokens=_pt, candidates_tokens=_ct, total_tokens=_tt,
    ))
    db.flush()
    try:
        _build_invocation_logs(
            db=db, correlation_id=correlation_id, feature_id=feature_id,
            query=query, target_agent="swagger_converter", tools_executed=[],
            final_response=response_text, responding_agent="swagger_converter",
            status="success", elapsed_ms=elapsed_ms,
        )
    except Exception as _log_err:
        logger.warning("InvocationLog write failed (non-fatal): %s", _log_err)
    db.commit()
    return schemas.InvokeResponse(
        query=query,
        session_id=session_id,
        response=response_text,
        processing_time_ms=elapsed_ms,
        tools_executed=[],
        agent_name="swagger_converter",
        feature_id=feature_id,
        prompt_tokens=_pt,
        candidates_tokens=_ct,
        total_tokens=_tt,
    )


async def run_invoke(
    query: str,
    session_id: str | None,
    feature_id: int | None,
    user: models.User,
    db: Session,
    target_agent: str | None = None,
) -> schemas.InvokeResponse:
    session_id = session_id or str(uuid.uuid4())
    correlation_id = str(uuid.uuid4())
    start = time.perf_counter()

    # ── Internal direct-agent shortcut (bypasses feature/workflow lookup) ────
    if target_agent is not None:
        pass  # fall straight through to the ADK runner block below

    else:
        # Resolve feature
        feature = None
        if feature_id:
            feature = db.query(models.AIFeature).filter(models.AIFeature.id == feature_id).first()

        # ── Workflow execution path ──────────────────────────────────────────
        if feature and feature.feature_type == "workflow" and feature.workflow_id:
            workflow = db.query(models.Workflow).filter(
                models.Workflow.id == feature.workflow_id
            ).first()
            if workflow and workflow.orchestrator_agent_name == "swagger_converter":
                return await _run_swagger_to_mcp_workflow(
                    query, session_id, correlation_id, feature_id, user, db, start
                )
            name = workflow.name if workflow else str(feature.workflow_id)
            raise HTTPException(501, f"Workflow '{name}' execution is not implemented.")

        # ── Resolve agent from feature ───────────────────────────────────────
        target_agent = "query_agent"
        if feature and feature.feature_type == "agent" and feature.agent_name:
            target_agent = feature.agent_name

    # Retry on transient connection errors with exponential backoff.
    _RETRY_DELAYS = (2.0, 5.0)  # pause between attempt 1→2 and 2→3
    _CONN_KEYWORDS = (
        "apiconnectionerror", "connectionerror", "connection error",
        "timeout", "timed out", "connection refused", "remotedisconnected",
        "connectionreset", "connection reset",
    )

    # Initialise output variables so they are always defined after the loop.
    final_response   = ""
    tools_executed:  list[schemas.ToolExecution] = []
    elapsed_ms       = 0.0
    status           = "error"
    responding_agent = target_agent
    prompt_tokens_out = candidates_tokens_out = total_tokens_out = None

    for _attempt in range(len(_RETRY_DELAYS) + 1):
        try:
            runner = _get_runner(target_agent, db)
            session_svc = agent_state.session_service

            session = await session_svc.get_session(
                app_name="agentiq",
                user_id=str(user.id),
                session_id=session_id,
            )
            if session is None:
                session = await session_svc.create_session(
                    app_name="agentiq",
                    user_id=str(user.id),
                    session_id=session_id,
                )

            user_message = types.Content(
                role="user",
                parts=[types.Part(text=query)],
            )

            final_response = ""
            tools_executed = []
            pending: dict | None = None
            current_author = target_agent
            responding_agent = target_agent
            total_prompt_tokens:     int = 0
            total_candidates_tokens: int = 0
            total_all_tokens:        int = 0

            async for event in runner.run_async(
                user_id=str(user.id),
                session_id=session_id,
                new_message=user_message,
            ):
                if hasattr(event, "author") and event.author:
                    current_author = event.author
                    responding_agent = event.author

                if event.usage_metadata is not None:
                    um = event.usage_metadata
                    total_prompt_tokens     += um.prompt_token_count     or 0
                    total_candidates_tokens += um.candidates_token_count or 0
                    total_all_tokens        += um.total_token_count      or 0

                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "function_call") and part.function_call:
                            pending = {
                                "tool_name": part.function_call.name,
                                "agent_name": current_author,
                                "start": time.perf_counter(),
                            }
                        elif hasattr(part, "function_response") and part.function_response:
                            duration = 0.0
                            name = part.function_response.name
                            agent_name = current_author
                            if pending and pending["tool_name"] == name:
                                duration = (time.perf_counter() - pending["start"]) * 1000
                                agent_name = pending["agent_name"]
                                pending = None
                            resp = part.function_response.response or {}
                            text = ""
                            if isinstance(resp, dict):
                                for item in resp.get("content", []):
                                    if isinstance(item, dict) and item.get("text"):
                                        text = item["text"]
                                        break
                                if not text:
                                    text = str(resp)
                            else:
                                text = str(resp)
                            tools_executed.append(schemas.ToolExecution(
                                tool_name=name,
                                agent_name=agent_name,
                                status="error" if text.startswith("Error") else "success",
                                duration_ms=round(duration, 2),
                            ))

                if event.is_final_response() and event.content and event.content.parts:
                    final_response = event.content.parts[0].text

            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            status = "success"

            # If the gateway did not return usage_metadata, estimate from text.
            if total_all_tokens == 0:
                prompt_tokens_out, candidates_tokens_out, total_tokens_out = _estimate_tokens(
                    query, final_response or ""
                )
            else:
                prompt_tokens_out     = total_prompt_tokens     if total_prompt_tokens     > 0 else None
                candidates_tokens_out = total_candidates_tokens if total_candidates_tokens > 0 else None
                total_tokens_out      = total_all_tokens        if total_all_tokens        > 0 else None

            break  # success — exit retry loop

        except Exception as e:
            _emsg = str(e).lower()
            _is_conn = any(k in _emsg for k in _CONN_KEYWORDS)

            if _is_conn and _attempt < len(_RETRY_DELAYS):
                delay = _RETRY_DELAYS[_attempt]
                logger.warning(
                    "Connection error on attempt %d/%d — retrying in %.0fs: %s",
                    _attempt + 1, len(_RETRY_DELAYS) + 1, delay, e,
                )
                await asyncio.sleep(delay)
                continue  # next attempt

            # Non-connection error, or exhausted all retries
            logger.error(traceback.format_exc())
            if _is_conn:
                total_attempts = _attempt + 1
                final_response = (
                    f"Error: Could not reach the AI gateway after {total_attempts} attempt(s). "
                    "Please try again later."
                )
            else:
                final_response = f"Error: {e}"
            tools_executed     = []
            elapsed_ms         = round((time.perf_counter() - start) * 1000, 2)
            status             = "error"
            responding_agent   = target_agent
            prompt_tokens_out  = candidates_tokens_out = total_tokens_out = None
            break  # exit retry loop with error

    db.add(models.QueryRecord(
        session_id=session_id,
        user_id=user.id,
        query=query,
        response=final_response,
        tools_executed=json.dumps([t.model_dump() for t in tools_executed]),
        processing_time_ms=elapsed_ms,
        status=status,
        agent_name=responding_agent,
        feature_id=feature_id,
        correlation_id=correlation_id,
        prompt_tokens=prompt_tokens_out,
        candidates_tokens=candidates_tokens_out,
        total_tokens=total_tokens_out,
    ))
    # Flush so the QueryRecord row is written; commit after log entries are created.
    # InvocationLog creation is non-critical — if it fails, the core record is still saved.
    db.flush()

    try:
        _build_invocation_logs(
            db=db,
            correlation_id=correlation_id,
            feature_id=feature_id,
            query=query,
            target_agent=target_agent or responding_agent,
            tools_executed=tools_executed,
            final_response=final_response,
            responding_agent=responding_agent,
            status=status,
            elapsed_ms=elapsed_ms,
        )
    except Exception as _log_err:
        logger.warning("InvocationLog write failed (non-fatal): %s", _log_err)

    db.commit()

    if status == "error":
        raise HTTPException(status_code=500, detail=final_response)

    return schemas.InvokeResponse(
        query=query,
        session_id=session_id,
        response=final_response,
        processing_time_ms=elapsed_ms,
        tools_executed=tools_executed,
        agent_name=responding_agent,
        feature_id=feature_id,
        prompt_tokens=prompt_tokens_out,
        candidates_tokens=candidates_tokens_out,
        total_tokens=total_tokens_out,
    )
