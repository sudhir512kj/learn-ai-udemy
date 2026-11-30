"""
In-memory session store — replaces st.session_state for the FastAPI layer.
Each thread_id gets its own isolated state dict.
"""

from threading import Lock
from typing import Any

_store: dict[str, dict[str, Any]] = {}
_lock = Lock()


def get(thread_id: str, key: str, default: Any = None) -> Any:
    with _lock:
        return _store.get(thread_id, {}).get(key, default)


def set(thread_id: str, key: str, value: Any) -> None:
    with _lock:
        if thread_id not in _store:
            _store[thread_id] = {}
        _store[thread_id][key] = value


def get_all(thread_id: str) -> dict:
    with _lock:
        return dict(_store.get(thread_id, {}))


def update(thread_id: str, data: dict) -> None:
    with _lock:
        if thread_id not in _store:
            _store[thread_id] = {}
        _store[thread_id].update(data)


def delete(thread_id: str, key: str) -> None:
    with _lock:
        _store.get(thread_id, {}).pop(key, None)


def clear(thread_id: str) -> None:
    with _lock:
        _store.pop(thread_id, None)
