import pytest
from todo.store import TaskNotFoundError, TodoList


def make() -> TodoList:
    todos = TodoList()
    todos.add("a")
    todos.add("b")
    return todos


def test_error_type() -> None:
    assert issubclass(TaskNotFoundError, LookupError)


@pytest.mark.parametrize("bad_id", [0, -1, 3, 99])
def test_unknown_id_raises_and_changes_nothing(bad_id: int) -> None:
    todos = make()
    with pytest.raises(TaskNotFoundError):
        todos.complete(bad_id)
    assert all(not t.done for t in todos.all())


def test_valid_id_still_works() -> None:
    todos = make()
    assert todos.complete(2).title == "b"
    assert [t.title for t in todos.pending()] == ["a"]
