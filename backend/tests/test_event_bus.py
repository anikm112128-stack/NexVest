import os
import unittest

# Test configuration must be set before importing Store/Orchestrator, which create
# the module-level SQLAlchemy engine during import.
os.environ["DATABASE_URL"] = "sqlite:///./nexvest_test.db"
os.environ["AI_PROVIDER"] = "demo"

from app.orchestration import Orchestrator
from app.store import EventBus, MAX_EVENT_HISTORY


class EventBusTests(unittest.TestCase):
    def test_event_history_is_bounded(self):
        bus = EventBus()
        for index in range(MAX_EVENT_HISTORY + 25):
            bus.publish("case-1", {"id": str(index)})

        retained = bus.events["case-1"]
        self.assertEqual(len(retained), MAX_EVENT_HISTORY)
        self.assertEqual(retained[0]["id"], "25")
        self.assertEqual(retained[-1]["id"], str(MAX_EVENT_HISTORY + 24))

    def test_unsubscribe_releases_empty_subscriber_group(self):
        bus = EventBus()
        queue = bus.subscribe("case-1")
        bus.unsubscribe("case-1", queue)
        self.assertNotIn("case-1", bus.subscribers)

    def test_orchestrator_event_history_is_bounded(self):
        class FakeBus:
            def publish(self, _investigation_id, _event):
                pass

        class FakeStore:
            def __init__(self):
                self.bus = FakeBus()
                self.investigations = {"case-1": {"events": []}}

        store = FakeStore()
        orchestrator = Orchestrator(store)
        for index in range(MAX_EVENT_HISTORY + 25):
            orchestrator._emit("case-1", "test", f"event {index}")

        events = store.investigations["case-1"]["events"]
        self.assertEqual(len(events), MAX_EVENT_HISTORY)
        self.assertEqual(events[0]["message"], "event 25")


if __name__ == "__main__":
    unittest.main()
