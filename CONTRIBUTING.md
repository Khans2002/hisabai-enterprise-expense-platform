# Contributing

Thank you for improving Smart Expense Approval Agent.

## Development Setup

1. Install `uv`.
2. Install the Google Agents CLI:

   ```bash
   uv tool install google-agents-cli
   ```

3. Install project dependencies:

   ```bash
   agents-cli install
   ```

4. Run tests before opening a pull request:

   ```bash
   uv run pytest tests/unit tests/integration
   ```

## Guidelines

- Keep changes focused and easy to review.
- Add or update tests when behavior changes.
- Do not commit `.env`, credentials, generated traces, cache folders, or local virtual environments.
- Preserve the configured model unless a change explicitly requires it.
- Document any operational changes in `README.md`.
