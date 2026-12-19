# agent-dev-team

[![CI](https://github.com/Kaveri0805/agent-dev-team/actions/workflows/ci.yml/badge.svg)](https://github.com/Kaveri0805/agent-dev-team/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Typed](https://img.shields.io/badge/mypy-strict-informational)

**A multi-agent system that reads a GitHub issue, plans the change, writes the code, tests it in a locked-down Docker sandbox, and opens a pull request.** Every run is measured: a benchmark with hidden tests compares the agent team against a single-agent baseline on solve rate, cost and time.

```
# illustrative output
$ agent-team solve-github https://github.com/you/repo/issues/12
[     planner] agent_start
[   developer] tool_call tool=replace_in_file
[      tester] tool_call tool=write_file
[orchestrator] checks passed=False      <- tests caught a bug
[   developer] agent_start              <- sent back with the failing output
[orchestrator] checks passed=True
[    reviewer] agent_start
status: solved   loops: 1   cost: $0.21
PR: https://github.com/you/repo/pull/13
```

## Results

Benchmark run on 19 December 2026 with Claude Haiku 5.5: 16 tasks (2 easy, 7 medium, 7 hard), 3 modes, 1 run each ([workflow run](https://github.com/Kaveri0805/agent-dev-team/actions/runs/50524410143)). Total cost: about $0.32.

| Mode | Solved | Avg cost per task | Avg time | Avg retry loops |
| --- | ---: | ---: | ---: | ---: |
| single agent (baseline) | 16/16 (100%) | $0.002 | 10.3s | 0.0 |
| team, no reviewer | 16/16 (100%) | $0.010 | 28.2s | 0.0 |
| team | 16/16 (100%) | $0.008 | 29.5s | 0.1 |

**What this shows:** on this benchmark, the multi-agent team is not worth its cost. Every mode solved every task, including the hard ones, and the single agent did it about 4 times cheaper and 3 times faster. An earlier run on the first 6 tasks gave the same picture ([run](https://github.com/Kaveri0805/agent-dev-team/actions/runs/50517443283)).

The likely reason is that every issue states its rules clearly, so a capable model can implement them in one pass: the team's test and review loops almost never had anything to catch (one retry across 16 team runs). Where a team could still earn its cost is work this benchmark does not yet cover: vague issues, large unfamiliar codebases, and changes that need several rounds of feedback. The honest next step is real issues from open-source projects, which nobody here wrote, rather than more tasks designed by the author.

A task counts as solved only when **hidden tests** pass. The agents never see them, so a team cannot "solve" a task by writing weak tests of its own. That case has its own test in `tests/test_evaluation.py`.

## How it works

```mermaid
flowchart LR
    I[GitHub issue] --> P[Planner]
    P --> D[Developer]
    D --> T[Tester]
    T --> C{tests pass?}
    C -- no, max 3 --> D
    C -- yes --> R[Reviewer]
    R -- changes, max 2 --> D
    R -- approved --> PR[Open PR]
    O[Orchestrator: budget, loop limits, logs] -. limit hit .-> DR[Draft PR or report]
```

| Agent | Does | Tools |
| --- | --- | --- |
| Planner | Reads the issue and the repo, writes a plan with testable acceptance criteria | `repo_map`, `read_file`, `search` |
| Developer | Implements the plan; fixes it when tests or review fail | read and edit tools, `run_tests` |
| Tester | Writes pytest tests for each criterion. **May only write under `tests/`** | read tools, `write_file`, `run_tests` |
| Reviewer | Checks the diff against the plan | `read_file`, `git_diff` |
| PR writer | Writes the PR title and description | `git_diff` |

- **Control flow is plain Python** (`orchestrator/pipeline.py`), not an agent. Limits on loops, cost and time are explicit and tested.
- **Every agent returns a typed Pydantic model** through a `submit` tool. Invalid output goes back to the model to fix, never downstream.
- **Test results come from running the suite**, never from what an agent claims.
- **Agent code runs in Docker** with no network, 1 CPU, 1 GB of memory, a process limit and no privilege escalation.
- **Every step is logged** (JSON) with tokens and cost, and every run is stored in SQLite.

More detail: [docs/architecture.md](docs/architecture.md) · [docs/design-decisions.md](docs/design-decisions.md)

## Quickstart

```bash
git clone https://github.com/Kaveri0805/agent-dev-team && cd agent-dev-team
uv sync

uv run agent-team demo            # offline: scripted model, no API key, no cost
```

`docker compose up` runs the same demo in a container.

With an API key:

```bash
export ANTHROPIC_API_KEY=...
docker compose --profile build build sandbox     # the isolated test image

# a local repo (works on a copy, never changes yours)
uv run agent-team solve --repo path/to/repo --issue issue.md

# a real GitHub issue: pushes a branch and opens a PR (draft if it did not pass)
export GITHUB_TOKEN=...   # fine-grained token: contents + pull requests on that repo
uv run agent-team solve-github https://github.com/you/repo/issues/12

# the benchmark: all modes, hidden tests, results table
uv run agent-team eval --model claude-haiku-5-5 --max-cost 0.25   # cheapest
```

| Command | What it does |
| --- | --- |
| `demo` | Full team on a benchmark task with a scripted model |
| `solve` | Solve an issue file against a local repo |
| `solve-github` | Issue URL in, pull request out |
| `eval` | Run the benchmark over modes and tasks, write `evals/results.md` |
| `report` | Print the results table for a stored evaluation |
| `validate-tasks` | Check that hidden tests fail before and pass after each reference fix |

## Benchmark

`evals/tasks/` holds 16 tasks: 2 easy, 7 medium and 7 hard. The first 6 are small one-file fixes. The 10 harder ones were added after the first run showed the easy set could not separate the modes. They include fixes spread across several files, issues that describe a symptom far from the real bug, edge cases (time, rounding, mutation, concurrency during iteration) and a six-module repo where finding the right code is part of the job. Each task has the starting code, the issue, hidden tests and a reference solution. CI checks every task is valid: its hidden tests fail on the starting code and pass with the reference fix, and the repo's own tests pass both before and after. See [evals/README.md](evals/README.md) to add more.

## Development

```bash
uv sync
uv run pytest --cov=agent_team    # 59 tests (2 need the Docker image), no API key needed
uv run ruff check . && uv run mypy
uv run pre-commit install
```

The whole pipeline is tested with `ScriptedLLM`, a fake model that replays scripted tool calls. That covers retry loops, budget stops, invalid outputs, permission limits and the GitHub flow (against a local git remote and a mocked API) in CI at no cost.

## Project layout

```
src/agent_team/
  agents/         agent definitions, prompts, the shared tool-use loop
  orchestrator/   the state machine: loops, budgets, modes
  tools/          repo tools and the git-backed working copy
  sandbox/        Docker and local command runners
  llm/            provider interface, Claude client, scripted fake
  github/         REST client and the issue-to-PR flow
  evaluation.py   benchmark harness and report
  storage.py      SQLite run history
  cli.py          the `agent-team` command
evals/tasks/      benchmark tasks
tests/            unit and integration tests
```

## Limitations

- Built for small Python repos with pytest. Large repos need retrieval over the code instead of a full file map.
- The orchestrator's loop and cost limits keep failures cheap, but a model can still write a plausible fix that misses an edge case. That is why the benchmark uses hidden tests.
- Cost figures use per-model prices in `llm/anthropic_client.py` (Haiku, Sonnet and Opus 5.5, checked December 2026). Override them with `AGENT_TEAM_PRICE_INPUT` and `AGENT_TEAM_PRICE_OUTPUT` if prices change.

## License

MIT
