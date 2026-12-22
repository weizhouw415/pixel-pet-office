"""Hermes runs both events inline in the message handler's asyncio task."""
import asyncio
import json
import os
import time
from pathlib import Path

_path = Path(__file__).resolve().parent / 'tasks.json'
_running = set()
_timer = None


def _publish():
    global _timer
    if _timer is not None:
        _timer.cancel()
    _timer = asyncio.get_running_loop().call_later(10, _publish)
    try:
        ticks = int(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        data = dict(pid=os.getpid(), ticks=ticks, at=time.monotonic(), tasks=len(_running))
        tmp = _path.with_suffix('.next')
        tmp.write_text(json.dumps(data))
        tmp.replace(_path)
    except (OSError, IndexError, ValueError):
        # Fail closed on the observer side when the heartbeat expires.
        pass


def _finish(task):
    if task in _running:
        _running.remove(task)
        _publish()


async def handle(event_type, context):
    # Never read the message, response or session identifiers.
    task = asyncio.current_task()
    if event_type == 'gateway:startup':
        _publish()
    elif event_type == 'agent:start' and task not in _running:
        _running.add(task)
        task.add_done_callback(_finish)  # includes cancellation and early returns
        _publish()
    elif event_type == 'agent:end':
        task.remove_done_callback(_finish)
        _finish(task)
