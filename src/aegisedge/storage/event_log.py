from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class EventLog:
    events: list[dict] = field(default_factory=list)

    def add_many(self, events: list[dict]) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        for event in events:
            item = dict(event)
            item["timestamp"] = timestamp
            self.events.append(item)

    def latest(self, limit: int = 60) -> list[dict]:
        return list(reversed(self.events[-limit:]))
