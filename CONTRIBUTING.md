# Contributing

Thank you for improving **HisabAI - Enterprise AI Expense Management Platform**.

HisabAI was developed as a Google Kaggle 5-Day AI Agents Capstone project using Antigravity IDE. Contributions should preserve the project as a clear, reviewable enterprise AI expense management demo.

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
- Add or update tests when application behavior changes.
- Do not commit `.env`, credentials, generated traces, cache folders, local databases, artifacts, or virtual environments.
- Preserve the configured model unless a change explicitly requires it.
- Document operational or user-facing changes in `README.md`.
- Keep documentation consistent with the project name: **HisabAI - Enterprise AI Expense Management Platform**.
