# Smart Expense Approval Agent

An ADK-powered expense approval workflow that receives expense events, extracts structured details, applies policy-based routing, and escalates higher-risk items for human review.

The project is designed as an ambient backend agent: low-value expenses are approved automatically, while expenses at or above the configured review threshold are routed through security checks and an LLM-assisted review flow.

## What It Does

- Parses expense events from Pub/Sub-style payloads.
- Auto-approves expenses below the configured threshold.
- Routes larger expenses to a review agent.
- Scrubs sensitive data such as SSNs and credit card numbers before review.
- Detects simple prompt-injection attempts in expense descriptions.
- Emits structured logs for approvals, security alerts, and review notifications.
- Exposes a FastAPI entry point for local serving or Cloud Run deployment.

## Architecture

```text
Pub/Sub event
    |
    v
parse_expense_email
    |
    v
route_by_amount
    |-------------------------|
    |                         |
amount < threshold       amount >= threshold
    |                         |
    v                         v
auto_approve          security_checkpoint
                              |
                 |------------|-------------|
                 |                          |
              clean                 injection flagged
                 |                          |
                 v                          v
          review_agent              security response
                 |
                 v
        emit_expense_alert
```

## Repository Structure

```text
.
├── expense_agent/
│   ├── agent.py              # Expense workflow, policy routing, and review agent
│   ├── config.py             # Runtime configuration and auth defaults
│   └── fast_api_app.py       # FastAPI entry point with Pub/Sub trigger support
├── tests/
│   ├── integration/          # Workflow and security behavior tests
│   ├── unit/                 # Unit test area
│   └── eval/                 # Evaluation config, datasets, and trace generation
├── Dockerfile                # Container entry point for the FastAPI app
├── Makefile                  # Common development commands
├── agents-cli-manifest.yaml  # agents-cli project metadata
├── pyproject.toml            # Python dependencies and tool configuration
└── uv.lock                   # Locked dependency graph
```

## Requirements

- Python 3.11 to 3.13
- [uv](https://docs.astral.sh/uv/) for dependency management
- [Google Agents CLI](https://google.github.io/agents-cli/)
- Google Cloud credentials or a Gemini API key

Install the Agents CLI if needed:

```bash
uv tool install google-agents-cli
```

## Configuration

The agent supports either Gemini API key authentication or Vertex AI authentication.

For local Gemini API usage, create a `.env` file:

```bash
GEMINI_API_KEY=your_api_key_here
```

If no Gemini API key is present, the app falls back to Google Application Default Credentials and Vertex AI. In that mode, make sure your environment has:

```bash
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_VERTEXAI=True
```

The default review threshold is `$100.00` and is configured in `expense_agent/config.py`.

## Quick Start

Install dependencies:

```bash
agents-cli install
```

Run the local ADK playground:

```bash
agents-cli playground
```

Run the FastAPI backend directly:

```bash
make run-server
```

The backend starts on port `8080` by default.

## Example Expense Event

The workflow expects a Pub/Sub-style message where `data` contains a base64-encoded JSON expense payload.

```json
{
  "data": "eyJhbW91bnQiOjQ1LCJzdWJtaXR0ZXIiOiJib2JAY29tcGFueS5jb20iLCJjYXRlZ29yeSI6Im1lYWxzIiwiZGVzY3JpcHRpb24iOiJUZWFtIGx1bmNoIiwiZGF0ZSI6IjIwMjYtMDYtMTgifQ=="
}
```

Decoded payload:

```json
{
  "amount": 45,
  "submitter": "bob@company.com",
  "category": "meals",
  "description": "Team lunch",
  "date": "2026-06-18"
}
```

## Development Commands

| Command | Description |
| --- | --- |
| `make install` | Install dependencies through `agents-cli install`. |
| `make playground` | Launch the local ADK playground. |
| `make run-server` | Start the FastAPI backend. |
| `make test` | Run unit and integration tests. |
| `make generate-traces` | Generate evaluation traces. |
| `make grade` | Grade generated evaluation traces. |
| `agents-cli lint` | Run configured lint checks. |

## Testing

Run the test suite:

```bash
uv run pytest tests/unit tests/integration
```

The integration tests cover:

- Auto-approval for expenses below the threshold.
- PII redaction for SSNs and credit card numbers.
- Prompt-injection keyword detection.
- Security checkpoint routing for clean and flagged expense descriptions.

## Evaluations

Evaluation assets live under `tests/eval/`.

Generate traces:

```bash
make generate-traces
```

Grade traces:

```bash
make grade
```

Custom datasets can be added under `tests/eval/datasets/`. See `tests/eval/datasets/README.md` for the expected dataset format.

## Container Usage

Build the container:

```bash
docker build -t smart-expense-approval-agent .
```

Run locally:

```bash
docker run --env-file .env -p 8080:8080 smart-expense-approval-agent
```

## Deployment

Set the target Google Cloud project:

```bash
gcloud config set project your-project-id
```

Deploy with Agents CLI:

```bash
agents-cli deploy
```

For production infrastructure and CI/CD scaffolding, use:

```bash
agents-cli scaffold enhance
agents-cli infra cicd
```

## Security Notes

- Do not commit `.env`, local credentials, generated traces, or evaluation artifacts.
- Review prompt-injection and PII redaction behavior before using the workflow with production data.
- Treat LLM review output as a decision-support signal, not a final financial control.
- Configure Cloud Logging alerts for `security_violation` and `expense_review` structured log events.

## License

This project uses the Apache License 2.0. See `LICENSE` for details.
