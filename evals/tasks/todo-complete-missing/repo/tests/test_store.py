from todo.store import TodoList


def test_add_and_complete() -> None:
    todos = TodoList()
    first = todos.add("write tests")
    todos.add("ship it")
    todos.complete(first.id)
    assert [t.title for t in todos.pending()] == ["ship it"]
