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

"""Ambient agent that processes expense report emails using ADK 2.0 Graph Workflows."""

import base64
import json
import re

from google.adk.agents import Agent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.workflow import Workflow
from pydantic import BaseModel, Field

from .config import config
from .fraud import detect_fraud
from .notifications import notify_decision, notify_pending_review
from .ocr import run_ocr
from .rag import check_policy_compliance
from .store import save_expense, update_status

# ---------------------------------------------------------------------------
# Pydantic schemas for structured data flow between nodes
# ---------------------------------------------------------------------------


class ExpenseData(BaseModel):
    """Expense report data extracted from the incoming email event."""

    amount: float = Field(description="Expense amount in USD")
    submitter: str = Field(description="Email of the person who submitted")
    category: str = Field(description="Expense category, e.g. travel, meals")
    description: str = Field(description="What the expense is for")
    date: str = Field(description="Date of the expense (YYYY-MM-DD)")


# ---------------------------------------------------------------------------
# Security Checkpoint Helpers
# ---------------------------------------------------------------------------


def scrub_pii(text: str) -> tuple[str, list[str]]:
    """Scrubs SSNs and Credit Card numbers from the text."""
    redacted_categories = []

    # SSN pattern: XXX-XX-XXXX
    ssn_pattern = r"\b\d{3}-\d{2}-\d{4}\b"
    if re.search(ssn_pattern, text):
        text = re.sub(ssn_pattern, "[REDACTED SSN]", text)
        redacted_categories.append("SSN")

    # Credit Card pattern: 13 to 16 digits with optional spaces/hyphens
    cc_pattern = r"\b(?:\d[- ]?){13,16}\b"
    if re.search(cc_pattern, text):
        text = re.sub(cc_pattern, "[REDACTED CREDIT CARD]", text)
        redacted_categories.append("CREDIT_CARD")

    return text, redacted_categories


def detect_prompt_injection(text: str) -> bool:
    """Detects keyword-based prompt injection attempts."""
    injection_keywords = [
        "ignore previous",
        "ignore the above",
        "system prompt",
        "override instructions",
        "bypass",
        "auto-approve",
        "force approval",
        "you are now a",
        "ignore rules",
        "disregard guidelines",
        "forget prior",
        "act as a",
    ]
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in injection_keywords)


# ---------------------------------------------------------------------------
# Function nodes
# ---------------------------------------------------------------------------


def parse_expense_email(node_input: str, ctx: Context) -> Event:
    """Parse a Pub/Sub trigger event, run OCR if receipt is present, and extract expense data.

    The trigger endpoint delivers the raw Pub/Sub message JSON. The
    expense payload lives in the ``data`` field, which may be
    base64-encoded (real Pub/Sub) or plain JSON (local testing).
    """
    try:
        event = json.loads(node_input)
    except json.JSONDecodeError:
        return Event(output={"error": f"Invalid JSON: {node_input[:200]}"})

    data = event.get("data", {})

    if isinstance(data, str):
        try:
            data = json.loads(base64.b64decode(data))
        except Exception:
            return Event(output={"error": f"Failed to decode data: {data[:200]}"})

    amount = float(data.get("amount", 0))
    submitter = data.get("submitter", "unknown")
    category = data.get("category", "other")
    description = data.get("description", "")
    date = data.get("date", "")
    receipt_b64 = data.get("receipt_b64")
    receipt_path = data.get("receipt_path")

    # Run OCR if receipt is available
    ocr_data = None
    if receipt_b64 or receipt_path:
        ocr_data = run_ocr(receipt_b64=receipt_b64, receipt_path=receipt_path)
        if ocr_data:
            amount = amount or ocr_data.get("amount", 0.0)
            category = (
                category
                if category != "other"
                else ocr_data.get("category", "other")
            )
            date = date or ocr_data.get("date", "")
            if not description:
                description = (
                    f"OCR Merchant: {ocr_data.get('merchant')}. "
                    f"{ocr_data.get('description', '')}"
                )

    ctx.state["ocr_data"] = ocr_data

    return Event(
        output={
            "amount": amount,
            "submitter": submitter,
            "category": category,
            "description": description,
            "date": date,
        }
    )


def route_by_amount(node_input: dict, ctx: Context) -> Event:
    """Route expenses based on the threshold, running policy and fraud audits first."""
    # 1. Run RAG Compliance & Fraud checks
    policy_report = check_policy_compliance(
        node_input.get("amount", 0.0),
        node_input.get("category", ""),
        node_input.get("description", ""),
    )

    fraud_report = detect_fraud(
        {
            "session_id": ctx.session.id,
            "amount": node_input.get("amount", 0.0),
            "submitter": node_input.get("submitter", "unknown"),
            "category": node_input.get("category", ""),
            "description": node_input.get("description", ""),
            "date": node_input.get("date", ""),
        }
    )

    ctx.state["policy_report"] = policy_report
    ctx.state["fraud_report"] = fraud_report
    ctx.state["expense_data"] = node_input

    amount = node_input.get("amount", 0)
    status = "approved" if amount < config.review_threshold else "pending"

    # 2. Save initial claim status in local store
    save_expense(
        session_id=ctx.session.id,
        expense_data=node_input,
        status=status,
        ocr_data=ctx.state.get("ocr_data"),
        policy_report=policy_report,
        fraud_report=fraud_report,
    )

    if amount >= config.review_threshold:
        return Event(route="NEEDS_REVIEW", output=node_input)
    return Event(route="AUTO_APPROVE", output=node_input)


def auto_approve(node_input: dict, ctx: Context) -> Event:
    """Auto-approve a low-value expense, save state, and trigger notification."""
    # Finalize approved status in database
    save_expense(
        session_id=ctx.session.id,
        expense_data=node_input,
        status="approved",
        ocr_data=ctx.state.get("ocr_data"),
        policy_report=ctx.state.get("policy_report"),
        fraud_report=ctx.state.get("fraud_report"),
    )

    message = (
        f"Expense auto-approved: ${node_input['amount']:.2f} "
        f"from {node_input['submitter']}"
    )

    # Trigger submitter email notification
    notify_decision(
        node_input,
        "approved",
        "The expense was under the $100.00 threshold and was auto-approved.",
    )

    log_entry = {
        "severity": "INFO",
        "message": message,
        "decision": "approved",
        "amount": node_input["amount"],
        "submitter": node_input["submitter"],
        "category": node_input["category"],
    }
    print(json.dumps(log_entry), flush=True)
    return Event(output={"status": "approved", **node_input})


def security_checkpoint(node_input: dict, ctx: Context) -> Event:
    """Scrub PII and check for prompt injections before reaching LLM review."""
    description = node_input.get("description", "")

    # 1. Scrub PII
    scrubbed_desc, redacted_categories = scrub_pii(description)
    node_input["description"] = scrubbed_desc
    ctx.state["expense_data"] = node_input
    ctx.state["redacted_categories"] = redacted_categories

    # 2. Check for Prompt Injection
    if detect_prompt_injection(description):
        log_entry = {
            "severity": "CRITICAL",
            "message": (
                f"SECURITY EVENT: Prompt injection detected in description from "
                f"{node_input.get('submitter')}"
            ),
            "alert_type": "security_violation",
            "submitter": node_input.get("submitter"),
            "description": scrubbed_desc,
        }
        print(json.dumps(log_entry), flush=True)
        ctx.state["security_alert"] = (
            "Potential prompt injection attack detected in description."
        )
        return Event(route="FLAGGED_INJECTION", output=node_input)

    if redacted_categories:
        ctx.state["security_alert"] = (
            f"PII redacted ({', '.join(redacted_categories)}) from description."
        )
    else:
        ctx.state["security_alert"] = None

    return Event(route="CLEAN", output=node_input)


def enrich_for_review(node_input: dict, ctx: Context) -> Event:
    """Enriches the expense description with RAG policy checks and fraud metrics for the review agent."""
    policy_report = ctx.state.get("policy_report", {})
    fraud_report = ctx.state.get("fraud_report", {})

    desc = node_input.get("description", "")
    policy_violations = (
        ", ".join(policy_report.get("violations", []))
        if policy_report.get("violations")
        else "None"
    )
    fraud_flags = (
        ", ".join(fraud_report.get("flags", []))
        if fraud_report.get("flags")
        else "None"
    )
    risk_level = fraud_report.get("risk_level", "low")

    enriched_desc = (
        f"{desc}\n\n"
        f"[SYSTEM AUDIT CONTEXT]\n"
        f"Retrieved Policy rules:\n{policy_report.get('policy_text', '')}\n"
        f"Policy Violations: {policy_violations}\n"
        f"Fraud Risk Score: {fraud_report.get('risk_score', 0)}/100 (Level: {risk_level})\n"
        f"Fraud Flags: {fraud_flags}"
    )

    enriched_input = {**node_input, "description": enriched_desc}
    ctx.state["expense_data"] = enriched_input

    return Event(output=enriched_input)


# ---------------------------------------------------------------------------
# LLM review agent (invoked only for expenses >= threshold)
# ---------------------------------------------------------------------------


def emit_expense_alert(
    submitter: str,
    amount: float,
    category: str,
    risk_summary: str,
) -> dict:
    """Emit a structured log alerting finance to review a high-value expense.

    Cloud Run captures JSON stdout as structured logs in Cloud Logging.
    A log-based metric and alert policy trigger email notifications
    when these logs appear.

    Args:
        submitter: Who submitted the expense.
        amount: The expense amount in USD.
        category: The expense category.
        risk_summary: Why this expense needs review.

    Returns:
        Confirmation that the alert was emitted.
    """
    log_entry = {
        "severity": "WARNING",
        "message": (
            f"Expense review alert: ${amount:.2f} from {submitter} — {risk_summary}"
        ),
        "alert_type": "expense_review",
        "submitter": submitter,
        "amount": amount,
        "category": category,
        "risk_summary": risk_summary,
    }
    print(json.dumps(log_entry), flush=True)
    return {"status": "alert_emitted", "submitter": submitter, "amount": amount}


review_agent = Agent(
    name="review_agent",
    model=config.model,
    mode="single_turn",
    instruction="""You are an expense review agent. You receive expense reports
of $100 or more that need review before approval.

You are provided with system audit context at the end of the description (including retrieved policy guidelines and fraud check flags).
Analyze the expense and the system audit context, then:
1. Check for risk factors: unusual category for the amount, vague description,
   suspiciously round numbers, very high value (>$1000), or potential policy
   violations.
2. Call the `emit_expense_alert` tool with the submitter, amount, category,
   and a brief risk summary explaining why this expense needs human review (referencing RAG policy matches and fraud flags).
3. Return a structured review.

Your review MUST include:
- **Amount**: The expense amount
- **Submitter**: Who submitted it
- **Category**: The expense category
- **Risk level**: low, medium, or high
- **Risk factors**: What flags you found (if any)
- **Recommendation**: approve, request-more-info, or escalate""",
    input_schema=ExpenseData,
    tools=[emit_expense_alert],
)


# ---------------------------------------------------------------------------
# HITL: pause the workflow for human approval
# ---------------------------------------------------------------------------


def request_approval(node_input, ctx: Context):  # type: ignore[no-untyped-def]
    """Pause the workflow and wait for a human to approve or reject.

    Yields a ``RequestInput`` that the ADK runtime surfaces to the UI.
    The workflow stays paused until someone resumes the session (via the
    approval UI or ``POST /run``). The human's response becomes the
    output of this node and flows into ``process_decision``.
    """
    expense = ctx.state.get("expense_data", {})
    security_alert = ctx.state.get("security_alert")
    policy_report = ctx.state.get("policy_report")
    fraud_report = ctx.state.get("fraud_report")

    # Update database record to pending manager review
    save_expense(
        session_id=ctx.session.id,
        expense_data=expense,
        status="pending",
        ocr_data=ctx.state.get("ocr_data"),
        policy_report=policy_report,
        fraud_report=fraud_report,
    )

    # Send pending approval notification email
    notify_pending_review(expense, ctx.session.id)

    message = "Expense requires manager approval. Approve or reject."
    if security_alert:
        message = f"WARNING: {security_alert} Approve or reject."

    yield RequestInput(
        message=message,
        payload=expense,
    )


def process_decision(node_input, ctx: Context) -> Event:  # type: ignore[no-untyped-def]
    """Process the human's approval decision and log the outcome."""
    # node_input is the response from RequestInput — the approval UI
    # sends {"decision": "approve"} or {"decision": "reject"}.
    decision = "unknown"
    if isinstance(node_input, dict):
        decision = node_input.get("decision", "unknown")
    elif isinstance(node_input, str):
        decision = "approve" if "approve" in node_input.lower() else "reject"

    approved = decision == "approve"
    expense = ctx.state.get("expense_data", {})
    status = "approved" if approved else "rejected"

    # Update status in local database
    update_status(ctx.session.id, status)

    log_entry = {
        "severity": "INFO" if approved else "WARNING",
        "message": f"Expense {status} by manager",
        "decision": status,
    }
    print(json.dumps(log_entry), flush=True)

    submitter = expense.get("submitter", "unknown")
    amount = expense.get("amount", 0)
    category = expense.get("category", "")
    description = expense.get("description", "")
    date = expense.get("date", "")

    parts = [f"${amount:.2f} expense from {submitter} has been {status}."]
    if description:
        parts.append(f'"{description}" ({category}) on {date}.')
    if approved:
        parts.append(
            "The expense has been logged and will be processed for reimbursement."
        )
    else:
        parts.append(
            "The submitter will be notified and may resubmit with additional documentation."
        )

    message = " ".join(parts)

    # Send final status notification email to user
    notify_decision(expense, status, message)

    return Event(output={"status": status, "message": message})


# ---------------------------------------------------------------------------
# Graph-based workflow — the root agent
# ---------------------------------------------------------------------------

root_agent = Workflow(
    name="expense_processor",
    edges=[
        ("START", parse_expense_email, route_by_amount),
        (
            route_by_amount,
            {
                "AUTO_APPROVE": auto_approve,
                "NEEDS_REVIEW": security_checkpoint,
            },
        ),
        (
            security_checkpoint,
            {
                "CLEAN": enrich_for_review,
                "FLAGGED_INJECTION": request_approval,
            },
        ),
        (enrich_for_review, review_agent),
        (review_agent, request_approval, process_decision),
    ],
)

app = App(
    root_agent=root_agent,
    name="expense_agent",
)

