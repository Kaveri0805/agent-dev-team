"""An in-memory to-do list."""

from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False


class TodoList:
    def __init__(self) -> None:
        self._tasks: list[Task] = []

    def add(self, title: str) -> Task:
        task = Task(id=len(self._tasks) + 1, title=title)
        self._tasks.append(task)
        return task

    def complete(self, task_id: int) -> Task:
        task = self._tasks[task_id - 1]
        task.done = True
        return task

    def pending(self) -> list[Task]:
        return [t for t in self._tasks if not t.done]

    def all(self) -> list[Task]:
        return list(self._tasks)
