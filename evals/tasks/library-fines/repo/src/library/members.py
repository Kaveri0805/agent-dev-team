import itertools

from library.models import Member


class MemberRegistry:
    def __init__(self) -> None:
        self._members: dict[int, Member] = {}
        self._ids = itertools.count(1)

    def register(self, name: str, membership: str = "standard") -> Member:
        member = Member(id=next(self._ids), name=name, membership=membership)
        self._members[member.id] = member
        return member

    def get(self, member_id: int) -> Member:
        return self._members[member_id]
