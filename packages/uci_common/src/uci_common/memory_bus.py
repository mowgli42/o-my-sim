"""In-process pub/sub for local MVP when Redis is unavailable."""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable

_subscribers: dict[str, list[Callable[[str, str], None]]] = defaultdict(list)
_lock = threading.Lock()


def memory_publish(topic: str, xml_body: str) -> None:
    with _lock:
        handlers = list(_subscribers.get(topic, []))
    for handler in handlers:
        try:
            handler(topic, xml_body)
        except Exception:
            pass


def memory_subscribe(topics: list[str], handler: Callable[[str, str], None]) -> None:
    with _lock:
        for topic in topics:
            _subscribers[topic].append(handler)
