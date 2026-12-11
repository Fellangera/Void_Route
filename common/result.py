from __future__ import annotations

from typing import NamedTuple


class Result(NamedTuple):
    ok: bool
    message: str = ""

    @classmethod
    def success(cls, message: str = "") -> Result:
        return cls(True, message)

    @classmethod
    def failure(cls, message: str) -> Result:
        return cls(False, message)

    def __bool__(self) -> bool:
        return self.ok
