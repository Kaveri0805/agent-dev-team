"""An in-memory to-do list."""

from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False


class TodoList:
    def __init__(self) -> None:
        self._tasks: dict[int, Task] = {}
        self._next_id = 1

    def add(self, title: str) -> Task:
        task = Task(id=self._next_id, title=title)
        self._next_id += 1
        self._tasks[task.id] = task
        return task

    def complete(self, task_id: int) -> Task:
        task = self._tasks[task_id]
        task.done = True
        return task

    def remove(self, task_id: int) -> Task:
        return self._tasks.pop(task_id)

    def pending(self) -> list[Task]:
        return [t for t in self._tasks.values() if not t.done]

    def all(self) -> list[Task]:
        return list(self._tasks.values())
