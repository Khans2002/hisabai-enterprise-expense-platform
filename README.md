# HisabAI - Enterprise AI Expense Management Platform

HisabAI is an enterprise-grade AI expense management platform that automates receipt intake, policy validation, fraud screening, approval routing, analytics, and user notifications through an agentic workflow.

This project was developed as the **Google Kaggle 5-Day AI Agents Capstone** using **Antigravity IDE**. It is designed as a professional portfolio project that demonstrates how Google ADK, Gemini, FastAPI, retrieval-style policy checks, human-in-the-loop approval, and a browser-based dashboard can work together in a realistic finance operations workflow.

## Professional Overview

Traditional expense workflows are slow, manual, and difficult to audit. HisabAI turns each submitted expense into an AI-assisted decision flow:

1. Parse the incoming expense event.
2. Extract receipt details with multimodal OCR when receipt data is present.
3. Check the claim against company policy.
4. Score fraud risk using historical and behavioral signals.
5. Auto-approve low-risk, low-value expenses.
6. Route higher-risk or higher-value expenses to a human approver.
7. Notify the submitter and finance reviewer at each decision point.
8. Surface operational visibility through a dashboard.

The application keeps the core business process explainable by storing policy findings, fraud flags, OCR output, review status, and notification history with each expense record.

## Key Features

- Agentic expense workflow built with Google ADK 2.0 graph workflows.
- FastAPI backend with ADK Pub/Sub trigger support.
- Gemini-powered receipt OCR for structured expense extraction.
- RAG-style policy compliance checks against company expense rules.
- Fraud detection for duplicate claims, suspicious round amounts, weekend submissions, and monthly limit risk.
- Security checkpoint with PII redaction and prompt-injection detection.
- Human-in-the-loop approval workflow for manager decisions.
- Finance dashboard for review, approval, rejection, analytics, and notification visibility.
- Email notification system with SMTP support and local log fallback.
- Local JSON-backed expense store for capstone demo persistence.
- Evaluation assets and development commands for repeatable testing.

## Architecture Overview

```text
Expense event / Pub/Sub payload
        |
        v
FastAPI + ADK trigger endpoint
        |
        v
Google ADK workflow: expense_processor
        |
        v
parse_expense_email
        |
        |-- optional receipt OCR
        v
route_by_amount
        |
        |-- policy compliance engine
        |-- fraud detection engine
        |-- local expense persistence
        |
        |------------------------------|
        |                              |
 amount < review threshold       amount >= review threshold
        |                              |
        v                              v
 auto_approve                  security_checkpoint
        |                              |
        |                              |-- PII redaction
        |                              |-- prompt-injection detection
        |                              v
        |                       enrich_for_review
        |                              |
        |                              v
        |                       Gemini review agent
        |                              |
        |                              v
        |                       human approval pause
        |                              |
        |                              v
        |                       manager decision API
        |                              |
        v                              v
 notification system           final approval/rejection
        |
        v
 dashboard + audit visibility
```

## AI Workflow

HisabAI uses a graph-based ADK workflow named `expense_processor`. The workflow receives a Pub/Sub-style payload, normalizes the expense data, optionally enriches it through receipt OCR, and routes the claim based on amount and risk.

Low-value expenses below the configured review threshold are automatically approved. Expenses at or above the review threshold move through a security checkpoint, policy and fraud context enrichment, Gemini-assisted review, and a human approval pause before a final decision is recorded.

## OCR Receipt Processing

Receipt processing is handled by the OCR module, which accepts receipt content as either base64 input or a local receipt path. When receipt evidence is available, Gemini multimodal analysis extracts structured fields such as:

- Amount
- Category
- Merchant
- Date
- Description

The extracted OCR output is attached to the expense record so approvers can compare submitted values against receipt-derived values.

## RAG Policy Compliance Engine

HisabAI includes a lightweight RAG-style policy compliance engine. It retrieves the most relevant policy section from the local company policy markdown based on expense category and description, then evaluates the claim against policy-specific rules.

The engine currently supports policy context for areas such as:

- Meals
- Travel
- Equipment
- Software
- General compliance and duplicate-claim guidance

Policy findings are stored with each expense, including compliance status, retrieved policy text, and any detected violations.

## Fraud Detection Engine

The fraud detection layer screens new expenses against historical records and behavioral indicators. It can flag:

- Potential duplicate claims
- Suspicious round-dollar amounts
- Weekend submissions
- Monthly user spending limit risk

Each fraud report includes flags, a numeric risk score, a risk level, and duplicate details when applicable. This gives the review agent and human approver transparent context for decision-making.

## Security Layer

Before an expense reaches LLM-assisted review, HisabAI applies a security checkpoint that:

- Redacts sensitive PII patterns such as SSNs and credit card numbers.
- Detects common prompt-injection attempts in expense descriptions.
- Routes suspicious input to human approval instead of blindly trusting the submitted text.
- Emits structured security logs for operational visibility.

This layer is designed to demonstrate responsible AI workflow design for enterprise finance use cases.

## Human Approval Workflow

Expenses requiring manual review pause the ADK workflow through a human-in-the-loop request. The dashboard can resume the paused session by submitting an approval or rejection decision through the manager action API.

The final decision updates the local store, records the status, and notifies the submitter.

## Analytics Dashboard

The browser dashboard provides an operational view for finance reviewers. It surfaces expense records, approval status, policy findings, fraud risk, OCR data, and notification history through the static frontend served by FastAPI.

Dashboard route:

```text
GET /dashboard
```

## Email Notification System

HisabAI includes an email notification layer for:

- Pending manager review alerts.
- Submitter approval notifications.
- Submitter rejection notifications.

When SMTP credentials are configured, notifications are sent through SMTP. When SMTP is not configured, notifications are written to a local log file for development and capstone demo validation.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Agent framework | Google ADK 2.0 |
| AI model access | Google GenAI / Gemini |
| Backend API | FastAPI, Uvicorn |
| Workflow runtime | Google ADK Workflow and App runtime |
| Receipt OCR | Gemini multimodal structured extraction |
| Policy engine | Local markdown policy retrieval and rule checks |
| Fraud engine | Python risk scoring against local expense history |
| Dashboard | HTML, CSS, JavaScript served by FastAPI |
| Persistence | Local JSON artifact store |
| Notifications | SMTP with local log fallback |
| Testing | Pytest |
| Tooling | uv, Ruff, ty, Google Agents CLI |
| License | Apache License 2.0 |

## Repository Structure

```text
.
├── expense_agent/
│   ├── agent.py              # ADK workflow, routing, review agent, HITL approval
│   ├── config.py             # Runtime configuration and model/auth defaults
│   ├── fast_api_app.py       # FastAPI entry point, dashboard, and custom APIs
│   ├── fraud.py              # Fraud detection and risk scoring
│   ├── notifications.py      # SMTP/local email notification handling
│   ├── ocr.py                # Gemini receipt OCR extraction
│   ├── policies/
│   │   └── company_policy.md # Expense policy knowledge source
│   ├── rag.py                # Policy retrieval and compliance checks
│   ├── static/               # Dashboard frontend assets
│   └── store.py              # Local JSON-backed expense store
├── tests/
│   ├── eval/                 # Evaluation config, datasets, and trace generation
│   ├── integration/          # Workflow and security tests
│   └── unit/                 # Unit tests
├── Dockerfile                # Container entry point
├── Makefile                  # Local development commands
├── agents-cli-manifest.yaml  # Google Agents CLI project metadata
├── pyproject.toml            # Python dependencies and tool configuration
├── uv.lock                   # Locked dependency graph
└── README.md                 # Project documentation
```

## Installation

Prerequisites:

- Python 3.11 to 3.13
- `uv`
- Google Agents CLI
- Gemini API key or Google Cloud Vertex AI credentials

Install the Google Agents CLI if needed:

```bash
uv tool install google-agents-cli
```

Install project dependencies:

```bash
agents-cli install
```

## Local Development

Create a local environment file from the example:

```bash
cp .env.example .env
```

For Gemini API key authentication:

```bash
GEMINI_API_KEY=your_api_key_here
```

For Vertex AI authentication:

```bash
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_VERTEXAI=True
```

Useful development commands:

| Command | Description |
| --- | --- |
| `make install` | Install dependencies through `agents-cli install`. |
| `make playground` | Launch the local ADK playground. |
| `make run-server` | Start the FastAPI backend and dashboard. |
| `make test` | Run unit and integration tests. |
| `make generate-traces` | Generate evaluation traces. |
| `make grade` | Grade generated evaluation traces. |

## Running the Application

Start the backend:

```bash
make run-server
```

The application runs on port `8080` by default.

Open the dashboard:

```text
http://localhost:8080/dashboard
```

Run tests:

```bash
uv run pytest tests/unit tests/integration
```

## API Overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/trigger/pubsub` | ADK Pub/Sub trigger endpoint for expense events. |
| `GET` | `/dashboard` | Serves the manager approval dashboard. |
| `GET` | `/api/expenses` | Lists tracked expense records. |
| `POST` | `/api/expenses/{session_id}/action` | Approves or rejects a pending expense and resumes the ADK workflow. |
| `GET` | `/api/notifications/logs` | Returns locally logged email notifications. |

Example Pub/Sub-style expense event:

```json
{
  "data": "eyJhbW91bnQiOjQ1LCJzdWJtaXR0ZXIiOiJib2JAY29tcGFueS5jb20iLCJjYXRlZ29yeSI6Im1lYWxzIiwiZGVzY3JpcHRpb24iOiJUZWFtIGx1bmNoIiwiZGF0ZSI6IjIwMjYtMDYtMTgifQ=="
}
```

Decoded expense payload:

```json
{
  "amount": 45,
  "submitter": "bob@company.com",
  "category": "meals",
  "description": "Team lunch",
  "date": "2026-06-18"
}
```

## Dashboard Overview

The dashboard is designed for finance managers and reviewers. It presents the state of submitted expenses and supports review actions for pending claims.

Core dashboard capabilities include:

- Review pending, approved, and rejected expense records.
- Inspect policy compliance findings.
- Inspect fraud risk signals.
- View OCR-derived receipt information.
- Approve or reject expenses requiring human decision.
- Review local notification logs during development and demos.

## Screenshots

Screenshots are not currently committed. Suggested release screenshots:

```text
docs/screenshots/dashboard-overview.png
docs/screenshots/pending-approval-detail.png
docs/screenshots/policy-fraud-review.png
docs/screenshots/email-notification-log.png
```

## Future Improvements

- Replace local JSON persistence with a production database.
- Add authenticated user roles for submitters, managers, and administrators.
- Store receipt files in cloud object storage.
- Add richer policy retrieval with embeddings and versioned policy documents.
- Expand fraud detection with anomaly models and cross-user pattern analysis.
- Add audit exports for finance and compliance teams.
- Add production observability dashboards and alert policies.
- Add CI/CD deployment automation for Cloud Run or Agent Runtime.

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for details.
