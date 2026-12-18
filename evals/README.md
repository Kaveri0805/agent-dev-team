# Benchmark tasks

Each folder in `tasks/` is one task:

```
tasks/<task-id>/
  task.json        {"id", "difficulty", "kind", "issue": {"title", "body"}}
  repo/            the starting code (src/ layout, pytest tests in tests/)
  hidden_tests/    tests the agents never see; they decide "solved"
  solution/        reference fix: files laid over repo/
```

## Adding a task

1. Copy an existing task folder and give it a new id (folder name = `id` in `task.json`).
2. Write the issue as a user would: the problem and the expected behaviour, not the fix.
3. Write hidden tests that check the behaviour, including edge cases the issue mentions.
4. Put the minimal correct fix in `solution/`.
5. Run `uv run agent-team validate-tasks`. Every task must show `ok`: its hidden tests fail on `repo/` and pass with `solution/`.

Aim for a mix of bugs and features at three difficulty levels. The goal is 30 tasks.

## Running

```bash
uv run agent-team eval                          # all modes, all tasks
uv run agent-team eval --mode team --task money-split-remainder --repeats 3
uv run agent-team report                        # table for the latest evaluation
```

Results go to `.agent-team/runs.db` and `evals/results.md`.
