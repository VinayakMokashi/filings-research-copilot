"""One copilot run at a time in a process (see `copilot.api.services`), without tying up
the server's worker threads, and stopped once nobody reads it.

- **Waiting for the turn** happens on the event loop: a question tries the lock every
  `POLL_S`, so visitors queued behind a run hold none of the worker threads that every
  other request needs (a cited page, a health check, a quota check).
- **A run** happens in a thread of its own, which holds the lock from the moment its
  question took it until the run has stopped. Its events reach the request through a
  queue on the event loop, so a running answer needs no worker thread either.
- **Stopping:** once the reader has gone (the visitor hung up, or the request ran out of
  time), the run stops at its next event, and its thread closes it and releases the lock;
  nothing is left for the garbage collector. A node already running finishes first, since
  LangGraph waits for it when its stream is closed.
"""

from __future__ import annotations

import asyncio
import math
import threading
import time
from collections.abc import AsyncIterator, Callable, Generator
from typing import Final, cast

import anyio

from copilot.logs import get_logger

log = get_logger(__name__)

POLL_S = 0.05  # how often a waiting question tries the lock
_END: Final = object()  # the run has stopped and released the lock
_LATE: Final = object()  # nothing came before the reader's time ran out


async def wait_for_turn(lock: threading.Lock, seconds: float) -> bool:
    """Take `lock` within `seconds`, trying it every `POLL_S` rather than blocking a worker
    thread; whether it was taken."""
    deadline = time.monotonic() + seconds
    while not lock.acquire(blocking=False):
        left = deadline - time.monotonic()
        if left <= 0:
            return False
        await anyio.sleep(min(POLL_S, left))
    return True


class Run[T]:
    """A run that holds `lock`, already taken, in a thread of its own; see the module
    docstring. `start` it on the event loop, read what `steps` yields with `events`, and
    `stop` it once nobody reads any more."""

    def __init__(self, lock: threading.Lock, steps: Callable[[], Generator[T]]) -> None:
        self._lock = lock
        self._steps = steps
        self._stop = threading.Event()
        self._queue: asyncio.Queue[object] = asyncio.Queue()
        self.timed_out = False

    def start(self) -> None:
        """Start the run's thread, which from now on releases the lock."""
        loop = asyncio.get_running_loop()
        worker = threading.Thread(target=self._work, args=(loop,), name="copilot-run", daemon=True)
        try:
            worker.start()
        except BaseException:
            self._lock.release()
            raise

    def stop(self) -> None:
        """Ask the run to stop at its next event; returns at once."""
        self._stop.set()

    async def events(self, within: float = math.inf) -> AsyncIterator[T]:
        """What the run yields, as it comes, until the run has stopped or `within` seconds
        have passed; then `timed_out` is set, and the run is left to `stop`."""
        deadline = time.monotonic() + within
        while True:
            item = _LATE
            with anyio.move_on_after(deadline - time.monotonic()):
                item = await self._queue.get()
            if item is _END:
                return
            if item is _LATE:
                self.timed_out = True
                return
            yield cast(T, item)

    def _work(self, loop: asyncio.AbstractEventLoop) -> None:
        steps = self._steps()
        try:
            for item in steps:
                if self._stop.is_set() or not _hand_over(loop, self._queue, item):
                    break
        except Exception:  # the steps report their own failures as events
            log.exception("api.run_failed")
        finally:
            try:
                steps.close()  # a run cut short stops here, once a running node has ended
            except Exception:
                log.exception("api.run_close_failed")
            finally:
                self._lock.release()
                _hand_over(loop, self._queue, _END)


def _hand_over(loop: asyncio.AbstractEventLoop, queue: asyncio.Queue[object], item: object) -> bool:
    """Put `item` on the event loop's queue without waiting; False once the loop is closed."""
    try:
        loop.call_soon_threadsafe(queue.put_nowait, item)
    except RuntimeError:
        return False
    return True
