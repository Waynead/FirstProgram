from __future__ import annotations


class EventTriggerEngine:
    def __init__(self, event_plan: list[dict] | list[str]) -> None:
        self.event_plan = event_plan or []

    def events_for_step(self, step: int) -> list[dict]:
        if not self.event_plan:
            return []

        if self.event_plan and isinstance(self.event_plan[0], str):
            event_name = self.event_plan[step % len(self.event_plan)]
            return [
                {
                    "step": step,
                    "event": event_name,
                    "type": event_name,
                    "description": f"{event_name} triggered by default cyclic event plan.",
                    "scope": "group",
                }
            ]

        return [event for event in self.event_plan if int(event.get("step", -1)) == step]
