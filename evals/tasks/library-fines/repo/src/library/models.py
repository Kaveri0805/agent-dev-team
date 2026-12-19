from dataclasses import dataclass
from datetime import date


@dataclass
class Member:
    id: int
    name: str
    membership: str = "standard"


@dataclass
class Book:
    isbn: str
    title: str
    author: str


@dataclass
class Loan:
    book: Book
    member: Member
    borrowed: date
    due: date
    returned: date | None = None
