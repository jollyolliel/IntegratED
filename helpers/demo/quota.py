"""The public demo's ration of real assistant answers: each one costs model tokens, and anyone on
the internet can ask. A sandbox gets `PER_SANDBOX` messages a `WINDOW_SECONDS`, and the whole demo
`PER_DAY` a day, whoever asks. Counted in this process's memory: the demo runs as one Cloud Run
instance (`--max-instances=1`), and a restart forgetting the counts only ever errs towards a few
more answers. Nothing here runs outside `APP_ENV=demo`.
"""

from __future__ import annotations

import threading
import time
from collections import deque

__all__ = ["PER_DAY", "PER_SANDBOX", "WINDOW_SECONDS", "reset", "take"]

#: Messages one visitor's sandbox may send in `WINDOW_SECONDS`.
PER_SANDBOX = 20
WINDOW_SECONDS = 60 * 60
#: Messages the whole demo may send in a day.
PER_DAY = 400
_DAY_SECONDS = 24 * 60 * 60

_lock = threading.Lock()
_by_sandbox: dict[int, deque[float]] = {}
_everyone: deque[float] = deque()


def _trim(stamps: deque[float], since: float) -> None:
    while stamps and stamps[0] <= since:
        stamps.popleft()


def take(sandbox_id: int) -> bool:
    """Count one assistant message for `sandbox_id`, if both rations allow it.

    Args:
        sandbox_id (int): The visitor's sandbox school id.

    Returns:
        bool: True when the message may go to the model (and was counted); False when a ration
        is spent, in which case nothing was counted.
    """
    now = time.monotonic()
    with _lock:
        mine = _by_sandbox.setdefault(sandbox_id, deque())
        _trim(mine, now - WINDOW_SECONDS)
        _trim(_everyone, now - _DAY_SECONDS)
        if len(mine) >= PER_SANDBOX or len(_everyone) >= PER_DAY:
            return False
        mine.append(now)
        _everyone.append(now)
        return True


def reset() -> None:
    """Forget every count (for tests)."""
    with _lock:
        _by_sandbox.clear()
        _everyone.clear()
