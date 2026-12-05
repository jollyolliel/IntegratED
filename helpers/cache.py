"""A short-lived, per-process cache for reads that may be a little out of date.

Every query is a network round trip to Neon in production, so a public page
that shows the same programme numbers to every visitor should not count them
again for each one. This keeps such values in the process's memory for a few
minutes.

What that means on Cloud Run:

- Each instance has its own copy. With several instances running, a write
  refreshes the instance that served it (`invalidate`) and the others catch up
  when their entry expires — so the expiry is the most a page can lag behind,
  and only values that may lag that long belong here.
- An instance that scaled to zero starts empty, so its first visitor pays for
  the queries as before. Nothing here assumes a warm cache.
- Expiry reads the wall clock, not a monotonic one: an instance that sits
  idle with its CPU throttled must still see its entries as old once it wakes.
- Values must be plain data (numbers, strings, dicts, lists), never ORM rows:
  a row outlives the session that loaded it and fails on its first lazy load,
  and the same object would be shared between gunicorn's threads.

Two threads that miss at the same moment both compute the value and the last
one is kept, which is harmless for reads; the lock guards the dict only and is
never held across a query.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Hashable
from typing import Any

__all__ = ["cached", "clear", "invalidate"]

_entries: dict[Hashable, tuple[float, Any]] = {}
_lock = threading.Lock()


def _now() -> float:
    return time.time()


def cached[T](key: Hashable, ttl: float, compute: Callable[[], T]) -> T:
    """The value stored under `key`, or `compute()`'s result, kept for `ttl` seconds.

    Args:
        key (Hashable): Names the value; a tuple whose first item is the group name
            lets `invalidate` drop every variant of it (e.g. `("programme_stats", school_id)`).
        ttl (float): Seconds the value may be served before it is computed again.
        compute (Callable[[], T]): Produces the value on a miss; must return plain data.

    Returns:
        T: The cached or freshly computed value.
    """
    now = _now()
    entry = _entries.get(key)
    if entry is not None and entry[0] > now:
        return entry[1]
    value = compute()
    with _lock:
        _entries[key] = (now + ttl, value)
    return value


def invalidate(group: str) -> None:
    """Drop `group` and every `(group, ...)` key, so this process recomputes it on next use.

    Args:
        group (str): The key, or the first item of the tuple keys, to drop.
    """
    with _lock:
        for key in [k for k in _entries if k == group or (isinstance(k, tuple) and k and k[0] == group)]:
            del _entries[key]


def clear() -> None:
    """Drop everything (tests reset it between cases)."""
    with _lock:
        _entries.clear()
