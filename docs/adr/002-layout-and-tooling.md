# 2. Layout and tooling

Date: 2026-12-25

Status: Accepted

## Context
This project is built incrementally, one small reviewed PR at a time, to production standards. Every PR builds on the previous ones, so the tooling has to catch a regression before it reaches `main`, and the result has to be the same on any machine. The checks that CI runs must also run locally with the same commands, so a CI failure can be reproduced and fixed without guessing. The project must run without paid services, so its databases and other services run locally. Finally, the codebase relies on types and on small, testable functions, so type checking and tests are part of every change, not an afterthought.

This ADR records the baseline layout and tooling. How the application code is organized inside the package is decided in a later ADR, together with the first feature.

## Decision

### Package layout
All the code lives in one package, `src/ai_mcp_gateway/`, instead of a flat layout with the package at the root of the project. With `src/`, the package is not importable from the project root, so tests can only import the installed package. If the packaging is broken, for example a missing module or a wrong entry point, the tests fail instead of silently using the local folder. It is also a personal preference: I find this layout clean, and it is the one I am used to working with. The code is in a single package rather than several top-level folders, because a top-level `agents/` folder would clash with the import name of the OpenAI Agents SDK.

The cost is an extra level of folders, and a `uv sync` is needed before running the tests so the package is installed. That step is the price of testing what is actually shipped.

### Dependency management
I use uv instead of pip with a manually managed virtual environment. uv creates and manages the project's `.venv` itself, so there is no `python -m venv` or activation step, and installs are fast. The committed `uv.lock` pins the exact version of every dependency, including transitive ones, so local runs and CI install the same versions. CI runs `uv sync --locked`, which fails if the lockfile no longer matches `pyproject.toml`, so a forgotten lockfile update breaks the build instead of slipping through.

The cost is that uv is newer than pip, and anyone working on the project must install it first. The lockfile format is also specific to uv, although uv can export a `requirements.txt` if another tool needs one.

### Type checking
I use mypy in strict mode on both `src` and `tests`, instead of mypy's default mode or checking `src` only. I chose mypy over pyright because it is the original and most established Python type checker; for a project this size, either would work.

In default mode, mypy skips the body of any function without type annotations, so untyped code can pass without being checked at all. Strict mode requires every function to declare its types, so nothing is silently skipped. Tests are checked too, because they call the code the same way real callers do: a test that passes the wrong types or misuses a return value is a bug in the test. In PR 1, strict mode caught exactly that: the smoke test stored the result of `main()`, which never returns a value, so its assertion could never fail. The paths to check are set in `pyproject.toml` (`files = ["src", "tests"]`), and CI runs plain `mypy`, so local runs and CI always check the same files.

The cost is more annotations, including in test functions and fixture parameters. Libraries that ship without type hints will need a stub package or a targeted override instead of turning strict mode off, and some, like Pydantic, need a mypy plugin.

### Linting and formatting
I use ruff for both linting (`ruff check`) and formatting (`ruff format`), instead of separate tools like flake8, isort, and black. One tool means one configuration section in `pyproject.toml` and one fast command, and all code and tests follow the same rules. CI runs `ruff format --check`, which fails the build on unformatted code instead of rewriting it.

The lint rules are selected explicitly (`E`, `F`, `I`, `B`, `UP`, `DTZ`, `ASYNC`) instead of relying on ruff's defaults, so the enforced rules do not change silently when ruff is upgraded, and a reviewer can see them in one place. Two of them back up project rules: `DTZ` flags `datetime` objects without a timezone, supporting the UTC time invariant, and `ASYNC` flags blocking calls inside `async` functions, which matters once the gateway's I/O is async. The line length is 100 instead of ruff's default of 88, as a readability preference.

The cost is that new rules from future ruff versions are not picked up automatically; adding them is a deliberate choice. Some rules will occasionally need a targeted ignore. ruff and uv also come from the same company, Astral, so the project's tooling depends on one vendor.

### Tests
I use pytest instead of Python's built-in `unittest`. It is a simple testing library that I have experience with, tests are easy to write, and it is well documented. It is configured in the native `[tool.pytest]` table of `pyproject.toml`, with four settings:

- `strict = true` turns unknown markers, configuration typos, and unexpected `xfail` passes into errors. Without it, a typo like `@pytest.mark.intgration` is silently accepted, and the test is never selected when running integration tests.
- `--import-mode=importlib` imports test files without adding their folders to `sys.path`. The test layout has `tests/unit/`, `tests/integration/`, and `tests/chaos/`, and in the default mode two files with the same name in different folders would clash.
- `filterwarnings = ["error"]` fails a test on any warning, so a deprecation shows up the day it appears, not when a later version removes the feature.
- `testpaths = ["tests"]` limits test discovery to `tests/`.

The cost is an extra dependency, where `unittest` would need none. With importlib mode, test modules cannot import each other, so shared helpers have to be `conftest.py` fixtures. Treating warnings as errors means a warning from a third-party library can fail CI and will need a narrow, documented ignore. With strict mode, every custom marker, such as `integration`, must be registered before it is used.

### Local infrastructure
I use Docker Compose to run the project's services locally, instead of installing them on the host or using managed cloud services. Compose needs only Docker, works the same on any machine, and costs nothing. The file describes three services:

- Postgres will hold the durable state: workflow checkpoints, idempotency keys, and the outbox.
- Redis will enforce per-tenant quotas with atomic operations. It holds quota state, not a cache, so losing its data is not harmless. Whether Redis or Postgres is the source of truth for spend is decided in PR 4.
- Jaeger will store and show traces. Jaeger v2 receives OpenTelemetry data directly, so no separate Collector container is needed.

Each image is pinned to a version, so everyone runs the same versions and an upgrade is a deliberate change. Each service has a healthcheck, so it reports when it is actually ready, not just started. Ports are bound to `127.0.0.1`, so only this machine can reach the services: without the bind, Docker publishes them on every network interface and bypasses host firewall rules. Postgres credentials come from `.env`, which is not committed; `.env.example` lists the required variables, and `docker compose up` fails immediately if one is missing.

Compose is for local development only. Integration tests will start their own containers with testcontainers, so CI does not depend on a running Compose stack; that choice is covered when the first integration tests are added.

The cost is that Docker is required to work on the project, and access to Docker is effectively root on the machine. Pinned versions must be updated deliberately, and Compose and testcontainers must be kept on the same image versions. There are no named volumes and Jaeger keeps traces in memory, so local data is disposable.

### CI
CI runs on GitHub Actions, because the repository is on GitHub and Actions is free for it. It runs on every pull request targeting `main`, when the PR is opened, updated, or reopened. The `ci` check is required, so a PR cannot be merged into `main` unless it passes.

CI runs exactly the commands used locally (`uv sync --locked`, `ruff check`, `ruff format --check`, `mypy`, `pytest`), so a green local run predicts a green CI run. Each check is a separate step, ordered from cheapest to slowest, so a failure stops early and the log names the check that failed.

The job is locked down: its token has read-only access to the repository (`permissions: contents: read`), so a compromised dependency or action cannot push code, and `timeout-minutes: 10` stops a hung job instead of letting it run for GitHub's default of six hours. The third-party `setup-uv` action is pinned to a commit SHA, which cannot be moved; GitHub's own `checkout` action is pinned to its major version tag.

The cost is CI time on every push to a PR, and pinned actions that must be updated by hand or with Dependabot. CI only tests Python 3.12, while `requires-python` allows 3.12 and later, so newer versions are untested. A PR that targets another branch, such as a stacked PR, gets no CI until it is retargeted to `main`. CI does not run on pushes to `main`, so the merged result is not checked again after merging.

## Consequences
Every PR to `main` must pass lint, format, strict type checks, and tests before it can be merged, so a regression in earlier work is caught before merging, not after. Style and import order are enforced by tools, so code review can focus on logic instead of formatting.

CI only protects what the tests cover, so every PR must include tests for the code it adds. Every dependency is locked to an exact version, which keeps runs reproducible but means updates are never automatic: the lockfile, Docker images, and GitHub Actions must be updated deliberately. Setting up Dependabot would make those updates visible as PRs. The project runs locally at no cost, but with no managed services, upgrades and data are my responsibility, and the local setup does not prove how the system behaves when deployed.

These decisions commit the project to the following:

- Every new dependency must pass strict mypy, using a stub package or a targeted override; strict mode is never turned off.
- Every dependency change updates `uv.lock` in the same PR, or CI fails.
- Changing any of these decisions requires a new ADR that supersedes this one.
