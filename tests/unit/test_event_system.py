"""Unit tests for the three-layer event system (fixed + dynamic + external)."""
import sys
import logging
from pathlib import Path
from queue import Queue, Empty

logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s:%(message)s")

ROOT = Path(__file__).resolve().parent.parent.parent
SIM_CORE = ROOT / "packages" / "simulation-core"
if str(SIM_CORE) not in sys.path:
    sys.path.append(str(SIM_CORE))

from events.trigger_engine import EventTriggerEngine


# ── Helpers ──────────────────────────────────────────────────────────────────

class FakePsychology:
    """Matches PsychologicalState interface used by trigger_engine."""
    def __init__(self, stress=0.0, loneliness=0.0, anxiety=0.0, self_esteem=1.0,
                 mood_valence=0.0, energy=0.6, support=0.45):
        self.stress = stress
        self.loneliness = loneliness
        self.anxiety = anxiety
        self.self_esteem = self_esteem
        self.mood_valence = mood_valence
        self.energy = energy
        self.support = support


class FakeAgent:
    """Minimal agent stub for testing dynamic conditions."""
    def __init__(self, agent_id, stress=0.0, loneliness=0.0, anxiety=0.0,
                 self_esteem=1.0, mood_valence=0.0, energy=0.6, support=0.45):
        self.agent_id = agent_id
        self.psychology = FakePsychology(
            stress=stress, loneliness=loneliness, anxiety=anxiety,
            self_esteem=self_esteem, mood_valence=mood_valence,
            energy=energy, support=support,
        )


# ── Test 1: Fixed events still work (backward compat) ───────────────────────

def test_fixed_events_from_list():
    """Old-style flat list config should still work."""
    plan = [
        {"step": 2, "event": "exam_failure", "type": "academic", "scope": "group"},
        {"step": 5, "event": "dorm_conflict", "type": "social", "scope": "local"},
    ]
    engine = EventTriggerEngine(plan)
    assert engine.events_for_step(0) == []
    assert len(engine.events_for_step(2)) == 1
    assert engine.events_for_step(2)[0]["event"] == "exam_failure"
    assert engine.events_for_step(5)[0]["event"] == "dorm_conflict"
    assert engine.events_for_step(3) == []
    print("  [PASS] Fixed events from flat list")


def test_fixed_events_from_dict():
    """New-style dict config with fixed key."""
    plan = {
        "fixed": [
            {"step": 1, "event": "rumor_spread", "type": "social", "scope": "digital"},
        ],
        "dynamic_rules": [],
    }
    engine = EventTriggerEngine(plan)
    assert len(engine.events_for_step(1)) == 1
    assert engine.events_for_step(1)[0]["event"] == "rumor_spread"
    assert engine.events_for_step(0) == []
    print("  [PASS] Fixed events from dict format")


# ── Test 2: Dynamic event condition evaluation ──────────────────────────────

def test_dynamic_stress_condition():
    """Dynamic rule fires when enough agents exceed stress threshold."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "classroom_tension",
            "description": "Class tension",
            "condition": {
                "metric": "agent_stress",
                "operator": ">",
                "threshold": 0.72,
                "min_count": 3,
            },
            "event": "classroom_tension",
            "type": "social",
            "scope": "group",
            "cooldown": 4,
        }],
    }
    engine = EventTriggerEngine(plan)

    # Only 2 agents above threshold → should NOT fire
    agents = [
        FakeAgent("a1", stress=0.80),
        FakeAgent("a2", stress=0.75),
        FakeAgent("a3", stress=0.50),
        FakeAgent("a4", stress=0.30),
    ]
    result = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="classroom")
    assert result == [], f"Expected no events, got {result}"

    # 3 agents above threshold → SHOULD fire
    agents[2].psychology.stress = 0.85
    result = engine.check_dynamic_events(step=1, agents=agents, current_scene_id="classroom")
    assert len(result) == 1
    assert result[0]["event"] == "classroom_tension"
    assert result[0]["source"] == "dynamic"
    print("  [PASS] Dynamic stress condition fires at min_count")


def test_dynamic_cooldown():
    """Same dynamic rule should not fire again within cooldown period."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "tension",
            "description": "Tension",
            "condition": {"metric": "agent_stress", "operator": ">", "threshold": 0.5, "min_count": 1},
            "event": "tension_event",
            "type": "social",
            "scope": "local",
            "cooldown": 3,
        }],
    }
    engine = EventTriggerEngine(plan)
    agents = [FakeAgent("a1", stress=0.9)]

    # Step 0: fires
    r0 = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="classroom")
    assert len(r0) == 1

    # Step 1, 2: cooldown active
    r1 = engine.check_dynamic_events(step=1, agents=agents, current_scene_id="classroom")
    assert r1 == []
    r2 = engine.check_dynamic_events(step=2, agents=agents, current_scene_id="classroom")
    assert r2 == []

    # Step 3: cooldown expired (3 steps since last fire at step 0)
    r3 = engine.check_dynamic_events(step=3, agents=agents, current_scene_id="classroom")
    assert len(r3) == 1
    print("  [PASS] Cooldown prevents re-triggering")


def test_dynamic_once_flag():
    """once=true rule should fire only once ever."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "once_event",
            "description": "Once only",
            "condition": {"metric": "agent_stress", "operator": ">", "threshold": 0.1, "min_count": 1},
            "event": "once_trigger",
            "type": "custom",
            "scope": "local",
            "cooldown": 0,
            "once": True,
        }],
    }
    engine = EventTriggerEngine(plan)
    agents = [FakeAgent("a1", stress=0.9)]

    r0 = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="any")
    assert len(r0) == 1

    # Should never fire again
    for s in range(1, 10):
        rs = engine.check_dynamic_events(step=s, agents=agents, current_scene_id="any")
        assert rs == [], f"once rule fired again at step {s}"
    print("  [PASS] once=True prevents any re-trigger")


def test_dynamic_scene_filter():
    """Scene-specific rule should only fire in matching scene."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "class_only",
            "description": "Classroom only",
            "condition": {
                "metric": "agent_stress",
                "operator": ">",
                "threshold": 0.5,
                "min_count": 1,
                "scene": "classroom",
            },
            "event": "class_event",
            "type": "social",
            "scope": "group",
            "cooldown": 0,
        }],
    }
    engine = EventTriggerEngine(plan)
    agents = [FakeAgent("a1", stress=0.9)]

    # Wrong scene
    r1 = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="dormitory")
    assert r1 == []

    # Correct scene
    r2 = engine.check_dynamic_events(step=1, agents=agents, current_scene_id="classroom")
    assert len(r2) == 1
    print("  [PASS] Scene filter works")


def test_dynamic_loneliness():
    """Loneliness metric condition works."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "iso",
            "description": "Isolation",
            "condition": {"metric": "agent_loneliness", "operator": ">", "threshold": 0.65, "min_count": 2},
            "event": "social_isolation_alert",
            "type": "social",
            "scope": "local",
            "cooldown": 5,
        }],
    }
    engine = EventTriggerEngine(plan)

    agents = [FakeAgent("a1", loneliness=0.7), FakeAgent("a2", loneliness=0.3)]
    r = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="any")
    assert r == [], "Only 1 above threshold, min_count=2"

    agents[1].psychology.loneliness = 0.8
    r = engine.check_dynamic_events(step=1, agents=agents, current_scene_id="any")
    assert len(r) == 1
    assert r[0]["event"] == "social_isolation_alert"
    print("  [PASS] Loneliness metric condition")


def test_dynamic_average_mood():
    """Average mood condition works across all agents."""
    plan = {
        "fixed": [],
        "dynamic_rules": [{
            "id": "low_mood",
            "description": "Collective low",
            "condition": {"metric": "average_mood", "operator": "<", "threshold": -0.3},
            "event": "collective_low_mood",
            "type": "social",
            "scope": "group",
            "cooldown": 0,
        }],
    }
    engine = EventTriggerEngine(plan)

    agents = [FakeAgent("a1", mood_valence=0.1), FakeAgent("a2", mood_valence=-0.1), FakeAgent("a3", mood_valence=0.0)]
    # avg = 0.0 → not < -0.3
    r = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="any")
    assert r == []

    agents[0].psychology.mood_valence = -0.5
    agents[1].psychology.mood_valence = -0.4
    agents[2].psychology.mood_valence = -0.2
    # avg = -0.367 → < -0.3
    r = engine.check_dynamic_events(step=1, agents=agents, current_scene_id="any")
    assert len(r) == 1
    print("  [PASS] Average mood condition")


def test_dynamic_operators():
    """Test >=, <=, == operators."""
    plan = {
        "fixed": [],
        "dynamic_rules": [
            {
                "id": "gte",
                "condition": {"metric": "agent_stress", "operator": ">=", "threshold": 0.5, "min_count": 1},
                "event": "gte_event", "type": "custom", "scope": "local", "cooldown": 0,
            },
            {
                "id": "lte",
                "condition": {"metric": "agent_self_esteem", "operator": "<=", "threshold": 0.3, "min_count": 1},
                "event": "lte_event", "type": "custom", "scope": "local", "cooldown": 0,
            },
        ],
    }
    engine = EventTriggerEngine(plan)

    agents = [FakeAgent("a1", stress=0.5, self_esteem=0.3)]
    r = engine.check_dynamic_events(step=0, agents=agents, current_scene_id="any")
    events = {e["event"] for e in r}
    assert "gte_event" in events, "stress=0.5 >= 0.5 should fire"
    assert "lte_event" in events, "self_esteem=0.3 <= 0.3 should fire"
    print("  [PASS] >= and <= operators")


# ── Test 3: External injection queue ────────────────────────────────────────

def test_inject_queue_basic():
    """Events injected via Queue are retrievable."""
    q = Queue()
    q.put({"event": "exam_failure", "type": "academic", "description": "midterm"})

    collected = []
    while True:
        try:
            item = q.get_nowait()
            item["source"] = "external"
            collected.append(item)
        except Empty:
            break

    assert len(collected) == 1
    assert collected[0]["event"] == "exam_failure"
    assert collected[0]["source"] == "external"
    print("  [PASS] Inject queue basic operation")


def test_inject_queue_multiple():
    """Multiple events can be injected and drained in one step."""
    q = Queue()
    q.put({"event": "e1", "type": "custom"})
    q.put({"event": "e2", "type": "custom"})
    q.put({"event": "e3", "type": "custom"})

    collected = []
    while True:
        try:
            collected.append(q.get_nowait())
        except Empty:
            break

    assert len(collected) == 3
    assert [e["event"] for e in collected] == ["e1", "e2", "e3"]
    print("  [PASS] Multiple inject queue drain")


def test_inject_queue_empty():
    """Empty queue returns nothing."""
    q = Queue()
    collected = []
    while True:
        try:
            collected.append(q.get_nowait())
        except Empty:
            break
    assert collected == []
    print("  [PASS] Empty inject queue")


# ── Test 4: Mixed event sources ─────────────────────────────────────────────

def test_three_layer_merge():
    """Fixed + dynamic + external events all appear in the same step."""
    plan = {
        "fixed": [
            {"step": 3, "event": "exam_failure", "type": "academic", "scope": "group"},
        ],
        "dynamic_rules": [{
            "id": "tension",
            "description": "Tension",
            "condition": {"metric": "agent_stress", "operator": ">", "threshold": 0.5, "min_count": 1},
            "event": "classroom_tension",
            "type": "social",
            "scope": "group",
            "cooldown": 0,
        }],
    }
    engine = EventTriggerEngine(plan)
    agents = [FakeAgent("a1", stress=0.8)]

    step = 3
    # Layer A: fixed
    fixed = engine.events_for_step(step)
    assert len(fixed) == 1
    assert fixed[0]["event"] == "exam_failure"

    # Layer B: dynamic
    dynamic = engine.check_dynamic_events(step=step, agents=agents, current_scene_id="classroom")
    assert len(dynamic) == 1
    assert dynamic[0]["event"] == "classroom_tension"

    # Layer C: external
    q = Queue()
    q.put({"event": "custom_bomb", "type": "custom", "description": "surprise"})
    external = []
    while True:
        try:
            ext = q.get_nowait()
            ext["source"] = "external"
            ext["step"] = step
            external.append(ext)
        except Empty:
            break
    assert len(external) == 1

    # All three merged
    all_events = fixed + dynamic + external
    assert len(all_events) == 3
    sources = {e.get("source", "fixed") for e in all_events}
    assert sources == {"fixed", "dynamic", "external"}
    print("  [PASS] Three-layer event merge")


# ── Run all ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Event System Unit Tests ===\n")

    test_fixed_events_from_list()
    test_fixed_events_from_dict()
    test_dynamic_stress_condition()
    test_dynamic_cooldown()
    test_dynamic_once_flag()
    test_dynamic_scene_filter()
    test_dynamic_loneliness()
    test_dynamic_average_mood()
    test_dynamic_operators()
    test_inject_queue_basic()
    test_inject_queue_multiple()
    test_inject_queue_empty()
    test_three_layer_merge()

    print("\n=== All 13 tests passed ===")
