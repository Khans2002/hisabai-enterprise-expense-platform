# Makefile for ambient-expense-agent

.PHONY: install playground test run-server generate-traces grade

install:
	agents-cli install

playground:
	agents-cli playground

test:
	uv run pytest tests/unit tests/integration

run-server:
	uv run python -m expense_agent.fast_api_app

generate-traces:
	uv run python tests/eval/generate_traces.py

grade:
	GOOGLE_CLOUD_PROJECT=$$(gcloud config get-value project) agents-cli eval grade --traces artifacts/traces/generated_traces.json --config tests/eval/eval_config.yaml
