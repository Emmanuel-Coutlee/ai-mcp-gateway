# 2. Layout and tooling

Date: 2026-12-25

Status: Proposed

## Context
<!-- What forces shape these choices? Small PRs, pure domain core, typed code, no paid services, CI must match local runs. -->

## Decision
<!-- For each: what you chose, instead of what, and why. One line for defaults, a short paragraph for real trade-offs. -->

### Package layout
<!-- src/ai_mcp_gateway/, one package -->

### Code organization
<!-- domain.py (pure) + adapters/ per feature -->

### Dependency management
<!-- uv, uv.lock committed, uv sync --locked in CI -->

### Type checking
<!-- mypy strict on src and tests -->

### Linting and formatting
<!-- ruff check + ruff format, explicit rule selection -->

### Tests
<!-- pytest native config, strict mode, importlib import mode -->

### Local infrastructure
<!-- Docker Compose: Postgres, Redis, Jaeger; ports on 127.0.0.1; secrets in .env -->

### CI
<!-- GitHub Actions on pull_request: lint, format, type check, test -->

## Consequences
<!-- What gets easier, what it costs, what you are now committed to. -->
