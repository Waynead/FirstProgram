from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass
class Message:
    message_id: str
    step: int
    scene_id: str
    sender: str
    topic: str
    content: str
    target: str | None = None
    payload: dict[str, Any] | None = None


class MessageBus:
    def __init__(self) -> None:
        self._messages_by_scene: dict[str, list[Message]] = defaultdict(list)

    def broadcast(
        self,
        step: int,
        scene_id: str,
        sender: str,
        topic: str,
        content: str,
        payload: dict[str, Any] | None = None,
    ) -> Message:
        message = Message(
            message_id=f"msg-{step}-{sender}-{len(self._messages_by_scene[scene_id])}",
            step=step,
            scene_id=scene_id,
            sender=sender,
            topic=topic,
            content=content,
            payload=payload or {},
        )
        self._messages_by_scene[scene_id].append(message)
        return message

    def publish_direct(
        self,
        step: int,
        scene_id: str,
        sender: str,
        target: str,
        topic: str,
        content: str,
        payload: dict[str, Any] | None = None,
    ) -> Message:
        message = Message(
            message_id=f"msg-{step}-{sender}-{target}",
            step=step,
            scene_id=scene_id,
            sender=sender,
            target=target,
            topic=topic,
            content=content,
            payload=payload or {},
        )
        self._messages_by_scene[scene_id].append(message)
        return message

    def consume_for_agent(self, scene_id: str, agent_id: str) -> list[dict[str, Any]]:
        rows = []
        for message in self._messages_by_scene.get(scene_id, []):
            if message.target in (None, agent_id) and message.sender != agent_id:
                rows.append(
                    {
                        "message_id": message.message_id,
                        "sender": message.sender,
                        "topic": message.topic,
                        "content": message.content,
                        "payload": message.payload or {},
                    }
                )
        return rows

    def snapshot(self, scene_id: str) -> list[dict[str, Any]]:
        return [
            {
                "message_id": message.message_id,
                "sender": message.sender,
                "topic": message.topic,
                "content": message.content,
                "target": message.target,
            }
            for message in self._messages_by_scene.get(scene_id, [])
        ]

    def clear_scene(self, scene_id: str) -> None:
        self._messages_by_scene[scene_id] = []
