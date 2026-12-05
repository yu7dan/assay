"""Session failures are user-facing sentences with exit code 2."""

from __future__ import annotations


class SessionError(Exception):
    """A workspace/session problem the CLI maps to exit 2."""

    exit_code = 2

    def __init__(self, sentence: str) -> None:
        self.sentence = sentence
        super().__init__(sentence)


class SessionLocked(SessionError):
    pass


class RecordError(SessionError):
    pass


class JournalError(SessionError):
    pass


__all__ = ["JournalError", "RecordError", "SessionError", "SessionLocked"]
