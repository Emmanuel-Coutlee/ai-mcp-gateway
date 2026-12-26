# ai-mcp-gateway

A multi-tenant AI inference & MCP (Model Context Protocol) gateway in Python 3.12+.
It runs locally for $0 with Docker Compose (Postgres, Redis, Jaeger). It needs no cloud accounts and no paid LLM API keys.

> **Status:** PR 1 started.

## Plan

| PR | Scope |
|----|-------|
| 1 | Bootstrap: `pyproject.toml` (uv), ruff + mypy + pytest, CI, `docker-compose.yml`, `CLAUDE.md` |
| 2 | MCP server: one read-only tool and one gated write tool, strict Pydantic schemas, allowlist policy |
| 3 | Agent workflow: checkpointed state, max-turn cap, human approval gate before mutations, mocked-LLM trajectory tests |
| 4 | FastAPI gateway and per-tenant quotas: atomic Redis Lua token bucket in integer micro-cents |
| 5 | Idempotency keys (`STARTED → COMPLETED / FAILED`, payload hash) and transactional outbox with DLQ |
| 6 | Resilience (circuit breaker, full-jitter backoff, load shedding), OpenTelemetry tracing, testcontainers chaos tests, k6 benchmarks |

**Done when:**
- **PR 2:** a pytest MCP client calls both tools. Invalid input and tools that aren't on the allowlist are rejected.
- **PR 3:** the agent loop stops at the turn cap. A mutating tool never runs without approval. The run resumes from a checkpoint after a crash. All of this is tested with scripted LLM responses.
- **PR 4:** 50 parallel requests from one tenant never overspend its budget (tested against a real Redis).
- **PR 5:** two concurrent requests with the same `Idempotency-Key` execute once. Reusing a key with a different payload is rejected. An event is never lost if the process crashes between the database write and the publish. Poison messages go to the DLQ.
- **PR 6:** SSE streaming works end to end. Upstream timeouts trip the circuit breaker. Overload returns `429`/`503` instead of queueing without limit. Traces are visible in Jaeger. A noisy-neighbor k6 test reports p50/p95/p99 latency per tenant, and those numbers are committed.

Each significant design choice gets a short ADR in `docs/adr/`.

## Ground rules

- **Contract first:** define the models, invariants and failure modes before writing the implementation.
- **Invariants:** money is stored as `int` micro-cents (never floats). Time is `int` UTC epoch milliseconds.
- **Pure domain core:** quota math, state machines and policy checks are pure functions. Redis, Postgres and HTTP code stays in thin adapters.
- **Small PRs:** about 200 to 400 lines each, with tests in the same PR. No real LLM calls in CI.

## Target layout

This is where the code is headed. Each folder is created by the PR that first needs it.

```
ai-mcp-gateway/
├── .github/workflows/ci.yml        # PR 1: ruff, mypy --strict, pytest
├── docker-compose.yml              # PR 1: Postgres, Redis, Jaeger
├── pyproject.toml                  # PR 1: uv-managed, uv.lock committed
├── src/ai_mcp_gateway/             # one installable package (src layout)
│   ├── mcp_server/                 # PR 2: MCP tools + allowlist policy
│   ├── workflows/                  # PR 3: agent loop, checkpoints, approval gate
│   └── gateway/                    # PR 4+: FastAPI app
│       ├── rate_limit/             #   PR 4: Redis Lua token bucket
│       ├── idempotency/            #   PR 5
│       ├── outbox/                 #   PR 5
│       ├── resilience/             #   PR 6: circuit breaker, backoff, shedding
│       └── telemetry/              #   PR 6: OpenTelemetry
├── tests/
│   ├── unit/                       # pure, fast, no Docker
│   ├── integration/                # testcontainers (real Postgres/Redis)
│   └── chaos/                      # concurrency + failure injection
├── benchmarks/                     # PR 6: k6 noisy-neighbor script + results
└── docs/
    ├── ARCHITECTURE.md
    └── adr/                        # 001-record-architecture-decisions.md, ...
```

Each feature folder has a `domain.py`, which holds pure logic and makes no I/O or framework imports. Next to it, an `adapters/` folder holds the Redis, Postgres and HTTP code.

## Getting started (when ready)

**Prerequisites:** Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/), Docker with Compose, and `gh` (optional, for PRs).
To install uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`

**PR 1 checklist (branch `chore/bootstrap`):**
1. `uv init --package --name ai-mcp-gateway`, then move the package into `src/ai_mcp_gateway/`.
2. `uv add --dev ruff mypy pytest pytest-cov`, then configure them in `pyproject.toml`
   (useful ruff rules: `DTZ` bans naive datetimes and `ASYNC` catches blocking calls in coroutines).
3. Add `docker-compose.yml`. Bind the ports to `127.0.0.1` and add a healthcheck for each service.
4. Add `.github/workflows/ci.yml`: checkout, `astral-sh/setup-uv`, then `uv sync --locked`, then ruff, mypy and pytest.
5. Add one smoke test so pytest has something to run (pytest exits with code 5 when it collects no tests).
6. Write ADR-001 (record decisions) and ADR-002 (layout and tooling).

**Versions checked on 2026-12-13.** Check them again when you start.

| Tool | Version |
|------|---------|
| Python | 3.12 (local) |
| ruff / mypy / pytest | 0.17.7 / 2.4.1 / 9.2.0 |
| `actions/checkout` / `astral-sh/setup-uv` | v7 / v10 |
| Docker images | `postgres:18-alpine`, `redis:8.6-alpine`, `jaegertracing/jaeger:2.23.0` |

**Decisions already made:**
- Use one `src/` package rather than a top-level `agents/` folder, because `agents` clashes with the OpenAI Agents SDK import name.
- Use Jaeger v2 alone, without a separate OpenTelemetry Collector container. Jaeger v2 is built on the Collector and accepts OTLP directly on ports 4317/4318, with its UI on port 16686.
- Add each dependency in the PR that first uses it.

**Open questions to settle at the start of each PR:**
- PR 2: check the current MCP Python SDK API (`mcp` package) against the official docs. Don't trust remembered import paths.
- PR 2: confirm the code organization (`domain.py` plus `adapters/` per feature) against the first real feature, `mcp_server/`, and record it in ADR-003.
- PR 3: choose Pydantic AI or LangGraph, and record the choice in an ADR. Pydantic AI is the likely pick: its `TestModel`/`FunctionModel` give repeatable LLM tests, and it supports approval-required tools.
- PR 4: decide whether Redis or Postgres is the source of truth for spend, and how the two reconcile.
