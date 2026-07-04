# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""FastAPI entry point for the ambient expense agent backend.

This file configures the ADK web server with Pub/Sub trigger endpoints
enabled, allowing the agent to process expense reports autonomously
when deployed to Cloud Run.
"""

import json
import logging
import os

import uvicorn
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from google.adk.cli.fast_api import get_fast_api_app
from google.genai import types
from pydantic import BaseModel
from starlette.requests import Request

from expense_agent.store import get_expense, list_expenses, load_all_expenses

# Configure standard Python logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# The ADK needs the project root as agents_dir so it discovers
# expense_agent/ as an agent package (contains agent.py + __init__.py).
AGENTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Seed the database on startup
load_all_expenses()

app = get_fast_api_app(
    agents_dir=AGENTS_DIR,
    web=True,
    trigger_sources=["pubsub"],
    otel_to_cloud=False,
)


@app.middleware("http")
async def normalize_pubsub_subscription(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Normalize ``projects/.../subscriptions/NAME`` to just ``NAME``.

    Pub/Sub push deliveries include the fully-qualified subscription
    resource path. The ADK trigger handler uses this value as the
    session ``user_id``. Normalizing to the short name keeps session
    records clean and consistent with the subscription name used by
    the frontend when querying for pending approvals.
    """
    if request.url.path.endswith("/trigger/pubsub") and request.method == "POST":
        body = await request.body()
        try:
            data = json.loads(body)
            sub = data.get("subscription", "")
            if "/" in sub:
                data["subscription"] = sub.rsplit("/", 1)[-1]
                request._body = json.dumps(data).encode()
        except (json.JSONDecodeError, KeyError):
            pass
    return await call_next(request)


# ---------------------------------------------------------------------------
# Dashboard and Custom APIs
# ---------------------------------------------------------------------------


def get_adk_server(fastapi_app) -> getattr:  # type: ignore
    """Inspects routing endpoints to extract the active ADK Server instance."""
    for route in fastapi_app.routes:
        if getattr(route, "name", "") == "run_agent":
            fn = route.endpoint
            if hasattr(fn, "__closure__") and fn.__closure__:
                for cell in fn.__closure__:
                    contents = cell.cell_contents
                    if hasattr(contents, "session_service"):
                        return contents
    raise RuntimeError("ADK DevServer/ApiServer instance not found in app routes.")


# Mount static assets
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static_dashboard")


@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    """Serves the manager approval dashboard."""
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Dashboard UI not found")
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/expenses")
async def api_list_expenses():
    """Lists all tracked expenses in the local store."""
    return list_expenses()


@app.get("/api/notifications/logs")
async def api_get_notification_logs():
    """Reads and parses the local email notification log file."""
    from expense_agent.notifications import NOTIF_LOG_FILE
    if not os.path.exists(NOTIF_LOG_FILE):
        return []
        
    try:
        with open(NOTIF_LOG_FILE, "r", encoding="utf-8") as f:
            content = f.read()
            
        divider = "=" * 80
        parts = content.split(divider)
        logs = []
        
        for part in parts:
            part = part.strip()
            if not part or "TIMESTAMP" not in part:
                continue
                
            lines = part.split("\n")
            timestamp = ""
            recipient = ""
            subject = ""
            body_lines = []
            
            for line in lines:
                if line.startswith("TIMESTAMP:"):
                    timestamp = line.replace("TIMESTAMP:", "").strip()
                elif line.startswith("TO:"):
                    recipient = line.replace("TO:", "").strip()
                elif line.startswith("SUBJECT:"):
                    subject = line.replace("SUBJECT:", "").strip()
                else:
                    body_lines.append(line)
                    
            logs.append({
                "timestamp": timestamp,
                "recipient": recipient,
                "subject": subject,
                "body": "\n".join(body_lines).strip()
            })
            
        return logs
    except Exception as e:
        logger.error("Failed to read email log file: %s", e)
        return []



class DecisionRequest(BaseModel):
    decision: str


@app.post("/api/expenses/{session_id}/action")
async def api_process_action(session_id: str, req: DecisionRequest):
    """Processes manager approval action and resumes the paused ADK session."""
    decision = req.decision.lower()
    if decision not in ("approve", "reject"):
        raise HTTPException(
            status_code=400, detail="Invalid decision. Must be 'approve' or 'reject'"
        )

    # 1. Fetch submission details
    exp = get_expense(session_id)
    if not exp:
        raise HTTPException(
            status_code=404, detail=f"Claim {session_id} not found in store"
        )

    user_id = exp.get("submitter", "test_user")

    # 2. Retrieve the ADK web server instance
    try:
        server = get_adk_server(app)
    except Exception as e:
        logger.error("Failed to retrieve ADK server instance: %s", e)
        raise HTTPException(status_code=500, detail="ADK Server mapping failed")

    session_service = server.session_service

    # 3. Retrieve Session
    session_obj = None
    try:
        session_obj = await session_service.get_session(
            app_name="expense_agent", user_id=user_id, session_id=session_id
        )
    except Exception as e:
        logger.warning("Error fetching session for user %s: %s", user_id, e)

    if session_obj is None:
        try:
            session_obj = await session_service.get_session(
                app_name="expense_agent", user_id="test_user", session_id=session_id
            )
            if session_obj is not None:
                user_id = "test_user"
        except Exception as e:
            logger.warning("Error fetching session for test_user: %s", e)

    # Fallback for seeded or historical sessions that do not have an active ADK running state
    if session_obj is None:
        logger.info("Session %s not found in ADK session service. Performing database fallback.", session_id)
        from expense_agent.store import update_status
        from expense_agent.notifications import notify_decision
        
        status = "approved" if decision == "approve" else "rejected"
        updated_rec = update_status(session_id, status)
        if not updated_rec:
            raise HTTPException(
                status_code=404, detail=f"Claim {session_id} could not be updated in local store"
            )
            
        message = f"Expense has been {status} (Seeded Demo Claim)."
        notify_decision(updated_rec, status, message)
        
        return {"status": "success", "decision": decision, "output": {"status": status, "message": message}}

    # 4. Find the interrupt ID

    interrupt_id = None
    for event in reversed(session_obj.events):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if (
                    part.function_call
                    and part.function_call.name == "adk_request_input"
                ):
                    interrupt_id = part.function_call.id
                    break
            if interrupt_id:
                break

    if not interrupt_id:
        raise HTTPException(
            status_code=400, detail="No pending manager approval request found"
        )

    # 5. Build resumption message
    resumption_message = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    name="adk_request_input",
                    id=interrupt_id,
                    response={"result": json.dumps({"decision": decision})},
                )
            )
        ],
    )

    # 6. Execute runner resumption
    try:
        runner = await server.get_runner_async("expense_agent")
        events = []
        async for event in runner.run_async(
            user_id=user_id, session_id=session_id, new_message=resumption_message
        ):
            events.append(event)

        final_output = None
        for event in events:
            if event.output is not None:
                final_output = event.output

        return {"status": "success", "decision": decision, "output": final_output}
    except Exception as e:
        logger.error("Failed running workflow resumption: %s", e)
        raise HTTPException(status_code=500, detail=f"Workflow resumption error: {e}")


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080)),
    )

