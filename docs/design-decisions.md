# Design decisions

## Control flow in code, not in an agent

A "manager" agent that decides who works next is popular, but it makes runs hard to predict and expensive to debug, and limits become suggestions. Here the orchestrator is a small state machine. Every transition, limit and failure cause is explicit and covered by a test. Agents do the judgment work; code decides what happens next.

## Typed outputs through a `submit` tool

Each agent finishes by calling `submit`, whose schema is a Pydantic model. Downstream code never parses free text. When a model sends a malformed result, the validation error goes back as a tool result and the model corrects it; a test covers this.

## Trust the test run, not the agent

The Tester writes tests, but whether they pass is decided by actually running them. The Tester can only write under `tests/`, so it cannot make tests pass by editing source. For the benchmark, "solved" means hidden tests pass, because an agent's own tests can be too weak. `tests/test_evaluation.py` contains a run that passes its own tests and still fails the hidden ones.

## A baseline, so the multi-agent claim can be checked

Multi-agent systems cost more tokens than one agent. The `single` and `no-reviewer` modes exist so the benchmark shows whether the extra agents pay for themselves. If they don't on some tasks, that belongs in the README too.

## Isolation by default

Code written by a model is untrusted. `DockerSandbox` runs it with no network, capped CPU, memory and processes, and no privilege escalation, in a throwaway container. The local runner exists for tests and is labelled as not isolated.

## A fake model as a first-class part of the design

`ScriptedLLM` lets the full pipeline, including retries, budget stops and the GitHub flow, run in CI with no API key and no cost. It also powers `agent-team demo`, so anyone can see the system work in seconds.

## Small dependency surface

Pydantic, Typer, httpx and the Anthropic SDK. Storage is the standard library's `sqlite3`, and logging is the standard library's with a JSON formatter. Fewer dependencies keep the project easy to read and easy to run.

## Failure modes seen, and how they are handled

| Failure | Handling |
| --- | --- |
| Edit snippet not found, or found twice | `replace_in_file` refuses and says why; the model retries |
| Agent talks but never finishes | Nudge after a text-only turn; error after `max_agent_steps` |
| Fix loops without converging | `max_test_loops` and `max_review_loops`, then a draft PR |
| Run gets expensive | Cost and time checked before every model call |
| Reviewer nitpicks forever | Prompt limits rejections to real problems; loop limit backs it up |

## What I would build next

- Retrieval over the codebase for larger repos, instead of a full file map
- Running benchmark tasks in parallel with a job queue
- A comparison of models on quality against cost
- Packaging the tool as a GitHub Action other repos can install
