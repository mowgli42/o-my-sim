import os
from collections.abc import Callable

from uci_common.topics import TOPIC_ENTITY, TOPIC_ENTITY_NOTIFICATION


class RedisBus:
    def __init__(self, redis_url: str | None = None) -> None:
        self._url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self._memory = self._url.startswith("memory://")

    def publish(self, topic: str, xml_body: str) -> None:
        if self._memory:
            from uci_common.memory_bus import memory_publish

            memory_publish(topic, xml_body)
            return
        import redis

        redis.from_url(self._url, decode_responses=True).publish(topic, xml_body)

    def subscribe(self, topics: list[str], handler: Callable[[str, str], None]) -> None:
        if self._memory:
            from uci_common.memory_bus import memory_subscribe

            memory_subscribe(topics, handler)
            return
        import redis

        client = redis.from_url(self._url, decode_responses=True)
        pubsub = client.pubsub(ignore_subscribe_messages=True)
        pubsub.subscribe(*topics)
        for message in pubsub.listen():
            if message["type"] != "message":
                continue
            channel = message["channel"]
            data = message["data"]
            if isinstance(data, bytes):
                data = data.decode("utf-8")
            handler(channel, data)
