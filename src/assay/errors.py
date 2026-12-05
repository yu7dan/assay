"""Errors at the edge: a code and one sentence, never a stack trace."""

from __future__ import annotations


class AssayError(Exception):
    def __init__(self, code: int, sentence: str) -> None:
        self.code = code
        self.sentence = sentence
        super().__init__(sentence)


__all__ = ["AssayError"]
