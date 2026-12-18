import pytest
from todo.store import TodoList


def test_remove_returns_task() -> None:
    todos = TodoList()
    a = todos.add("a")
    todos.add("b")
    assert todos.remove(a.id).title == "a"
    assert [t.title for t in todos.all()] == ["b"]


def test_remove_unknown_raises() -> None:
    with pytest.raises(KeyError):
        TodoList().remove(1)


def test_ids_never_reused() -> None:
    todos = TodoList()
    todos.add("a")
    b = todos.add("b")
    todos.remove(b.id)
    c = todos.add("c")
    assert c.id not in {1, 2}


def test_complete_by_id_after_remove() -> None:
    todos = TodoList()
    a = todos.add("a")
    b = todos.add("b")
    todos.remove(a.id)
    assert todos.complete(b.id).title == "b"
    assert todos.pending() == []
