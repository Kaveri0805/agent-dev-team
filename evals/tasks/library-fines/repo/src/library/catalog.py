from library.models import Book


class Catalog:
    def __init__(self) -> None:
        self._books: dict[str, Book] = {}

    def add(self, book: Book) -> None:
        self._books[book.isbn] = book

    def find_by_title(self, text: str) -> list[Book]:
        text = text.lower()
        return [b for b in self._books.values() if text in b.title.lower()]

    def get(self, isbn: str) -> Book:
        return self._books[isbn]
