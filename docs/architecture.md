# Architecture

## One run, step by step

1. **Working copy.** The target repo is copied (local) or cloned (GitHub) to a temp folder. A fresh git baseline is recorded, so `git diff` always shows exactly what the agents changed. Caches are excluded through `.git/info/exclude`, never by editing the repo's own `.gitignore`.
2. **Planner** explores with read-only tools and submits a `Plan`: summary, files, steps, acceptance criteria.
3. **Developer** edits the source and submits a `DevResult`. If nothing changed, the run ends as `no_changes`.
4. **Tester** writes tests for the acceptance criteria. Its `ToolBox` only allows writes under `tests/`, so it cannot "fix" failing tests by editing source.
5. **Checks.** The orchestrator runs the test suite and a syntax check in the sandbox. This result is ground truth: it does not come from an agent.
6. **Loop.** On failure, the Developer gets the failing output and tries again, up to `max_test_loops`. On success, the **Reviewer** reads the diff. Requested changes go back to the Developer, up to `max_review_loops`.
7. **Finish.** The run ends as `solved`, `failed` (with a cause), `stopped` (budget or time) or `error`. For GitHub runs, the PR writer drafts the description and the PR is opened, as a draft if the run did not pass.

## The agent loop (`agents/base.py`)

Each agent is a frozen dataclass: name, system prompt, allowed tools, output model and optional write prefixes. `Agent.run` loops:

- check the budget, then call the model with the agent's tools plus a `submit` tool whose input schema is the output model's JSON schema
- run each tool call; errors (bad path, ambiguous edit, invalid input) go back to the model as tool results instead of crashing the run
- on `submit`, validate against the Pydantic model; invalid submissions are sent back to be corrected
- give up after `max_agent_steps`

## Interfaces that keep it testable

| Interface | Real implementation | Test implementation |
| --- | --- | --- |
| `LLMClient` | `AnthropicClient` (Messages API with tool use, retries, cost) | `ScriptedLLM` (per-agent queues of tool calls) |
| `Sandbox` | `DockerSandbox` (no network, CPU, memory and process limits) | `LocalSandbox` (subprocess, minimal environment) |
| GitHub | `GitHubClient` over httpx | `httpx.MockTransport` + a local bare git remote |

## Data

`RunRecord` holds the issue, mode, plan, every test report and review, loop counts, tokens, cost, time, the final diff and a list of timestamped events. `Store` writes one row per run to SQLite with the full record as JSON, and computes the per-mode summary used in the results table.

## Modes

| Mode | Flow | Purpose |
| --- | --- | --- |
| `single` | one agent with all tools, one test run | Baseline: is the team worth it? |
| `no-reviewer` | planner, developer, tester, test loops | What does review add? |
| `team` | the full flow | Headline configuration |
