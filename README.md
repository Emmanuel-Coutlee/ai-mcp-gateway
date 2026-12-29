# ai-mcp-gateway

A multi-tenant AI inference & MCP (Model Context Protocol) gateway in Python 3.12+.
It runs locally for $0 with Docker Compose (Postgres, Redis, Jaeger). It needs no cloud accounts and no paid LLM API keys.

> **Status:** PR 1 done.

## Plan

| PR | Scope |
|----|-------|
| 1 | Bootstrap: `pyproject.toml` (uv), ruff + mypy + pytest, CI, `docker-compose.yml`, `CLAUDE.md` |
| 2a | MCP server: one read-only tool, strict Pydantic schemas, in-memory test client |
| 2b | Allowlist policy: a pure, deny-by-default check enforced on every tool call |
| 2c | One write tool, gated by the policy |
| 3 | Agent workflow: checkpointed state, max-turn cap, human approval gate before mutations, mocked-LLM trajectory tests |
| 4 | FastAPI gateway and per-tenant quotas: atomic Redis Lua token bucket in integer micro-cents |
| 5 | Idempotency keys (`STARTED → COMPLETED / FAILED`, payload hash) and transactional outbox with DLQ |
| 6 | Resilience (circuit breaker, full-jitter backoff, load shedding), OpenTelemetry tracing, testcontainers chaos tests, k6 benchmarks |

PRs 3 to 6 are split the same way when they start, if they are more than about a day of work.

**Done when:**
- **PR 2a:** a pytest MCP client calls the read-only tool. Invalid input is rejected.
- **PR 2b:** calls to tools that aren't on the allowlist are rejected, including unknown tools.
- **PR 2c:** the write tool runs only when the policy allows it. A denied call changes nothing.
- **PR 3:** the agent loop stops at the turn cap. A mutating tool never runs without approval. The run resumes from a checkpoint after a crash. All of this is tested with scripted LLM responses.
- **PR 4:** 50 parallel requests from one tenant never overspend its budget (tested against a real Redis).
- **PR 5:** two concurrent requests with the same `Idempotency-Key` execute once. Reusing a key with a different payload is rejected. An event is never lost if the process crashes between the database write and the publish. Poison messages go to the DLQ.
- **PR 6:** SSE streaming works end to end. Upstream timeouts trip the circuit breaker. Overload returns `429`/`503` instead of queueing without limit. Traces are visible in Jaeger. A noisy-neighbor k6 test reports p50/p95/p99 latency per tenant, and those numbers are committed.

Each significant design choice gets a short ADR in `docs/adr/`.

## Ground rules

- **Contract first:** define the models, invariants and failure modes before writing the implementation.
- **Invariants:** money is stored as `int` micro-cents (never floats). Time is `int` UTC epoch milliseconds.
- **Pure domain core:** quota math, state machines and policy checks are pure functions. Redis, Postgres and HTTP code stays in thin adapters.
- **Small PRs:** about one day of work and 200 to 400 lines each, with tests in the same PR. No real LLM calls in CI.

## Target layout

This is where the code is headed. Each folder is created by the PR that first needs it.

```
ai-mcp-gateway/
├── .github/workflows/ci.yml        # PR 1: ruff, mypy --strict, pytest
├── docker-compose.yml              # PR 1: Postgres, Redis, Jaeger
├── pyproject.toml                  # PR 1: uv-managed, uv.lock committed
├── src/ai_mcp_gateway/             # one installable package (src layout)
│   ├── mcp_server/                 # PR 2a: MCP tools, PR 2b: allowlist policy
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

## Getting started

**Prerequisites:** Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/), Docker with Compose, and `gh` (optional, for PRs).
To install uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`

```bash
git clone https://github.com/Emmanuel-Coutlee/ai-mcp-gateway.git
cd ai-mcp-gateway
cp .env.example .env          # then set POSTGRES_PASSWORD
uv sync                       # creates .venv and installs the package and dev tools
docker compose up -d          # Postgres, Redis, Jaeger (UI on http://localhost:16686)
docker compose ps             # all three should show (healthy)
```

Run the same checks as CI:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

Versions are pinned in `uv.lock` (Python packages), `docker-compose.yml` (images), and `.github/workflows/ci.yml` (actions).

## Decisions

Significant decisions are recorded as ADRs in [`docs/adr/`](docs/adr/). One working rule is not an ADR: each dependency is added in the PR that first uses it.

**Open questions to settle at the start of each PR:**
- PR 2a: check the current MCP Python SDK API (`mcp` package) against the official docs. Don't trust remembered import paths.
- PR 2b: confirm the code organization (`domain.py` plus `adapters/` per feature) against the first real feature, `mcp_server/`, and record it in ADR-003.
- PR 3: choose Pydantic AI or LangGraph, and record the choice in an ADR. Pydantic AI is the likely pick: its `TestModel`/`FunctionModel` give repeatable LLM tests, and it supports approval-required tools.
- PR 4: decide whether Redis or Postgres is the source of truth for spend, and how the two reconcile.
