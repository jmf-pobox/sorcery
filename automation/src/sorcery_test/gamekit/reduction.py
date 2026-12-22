"""Reduce reproducible failures without interpreting game-specific state."""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Failure:
    """Associate a failure identity with its retained evidence."""

    directory: Path
    identity: tuple[object, ...]


def _untried[T: Hashable](options: Iterable[T], tried: set[T]) -> Iterable[T]:
    for candidate in options:
        if candidate not in tried:
            tried.add(candidate)
            yield candidate


def shrink[T: Hashable](
    case: T,
    candidates: Callable[[T], Iterable[T]],
    evaluate: Callable[[T], Failure | None],
) -> tuple[T, list[Path], int]:
    """Keep the first smaller case with the same failure until none remains."""
    failure = evaluate(case)
    if failure is None:
        raise ValueError("Expected a failing case")
    history = [failure.directory]
    tried = {case}
    while True:
        for candidate in _untried(candidates(case), tried):
            result = evaluate(candidate)
            if result and result.identity == failure.identity:
                case = candidate
                history.append(result.directory)
                break
        else:
            return case, history, len(tried)
