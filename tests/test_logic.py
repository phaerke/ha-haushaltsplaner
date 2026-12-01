from datetime import date

import pytest

from custom_components.haushaltsplaner import logic


def val(_):
    return None


def test_add_interval_months_clamps_day():
    assert logic.add_interval(date(2026, 1, 31), 1, "months") == date(2026, 2, 28)
    assert logic.add_interval(date(2026, 11, 15), 2, "months") == date(2027, 1, 15)
    assert logic.add_interval(date(2024, 2, 29), 1, "years") == date(2025, 2, 28)


def test_status_and_complete_after_completion():
    today = date(2026, 12, 1)
    t = logic.normalize_task({"name": "Filter", "interval_value": 2, "interval_unit": "months", "next_due": "2026-11-28"}, today=today)
    st = logic.compute_state(t, today, val)
    assert st.status == "overdue" and st.days == -3 and st.detail == "3 Tage überfällig"
    logic.complete_task(t, today, "person.philip", val)
    assert t["next_due"] == "2027-02-01"
    assert logic.compute_state(t, today, val).status == "ok"
    assert logic.undo_completion(t)
    assert t["next_due"] == "2026-11-28"


def test_fixed_mode_keeps_rhythm():
    today = date(2026, 12, 10)
    t = logic.normalize_task({"name": "X", "interval_value": 1, "interval_unit": "weeks", "mode": "fixed", "next_due": "2026-12-01"}, today=today)
    logic.complete_task(t, today, None, val)
    assert t["next_due"] == "2026-12-15"


def test_soon_and_snooze():
    today = date(2026, 12, 1)
    t = logic.normalize_task({"name": "X", "next_due": "2026-12-03", "lead_days": 3}, today=today)
    assert logic.compute_state(t, today, val).status == "soon"
    logic.snooze_task(t, today, 7)
    st = logic.compute_state(t, today, val)
    assert st.status == "ok" and st.due_date == date(2026, 12, 8) and st.detail == "Verschoben auf 08.12."


def test_usage_trigger():
    today = date(2026, 12, 1)
    values = {"sensor.wasser": "105"}
    t = logic.normalize_task({"name": "W", "trigger": "usage", "usage_entity": "sensor.wasser", "usage_amount": 10, "usage_baseline": 100}, today=today)
    assert logic.compute_state(t, today, values.get).status == "ok"
    values["sensor.wasser"] = "110.5"
    assert logic.compute_state(t, today, values.get).status == "due"
    logic.complete_task(t, today, None, values.get)
    assert t["usage_baseline"] == 110.5
    assert logic.compute_state(t, today, values.get).status == "ok"


def test_sensor_trigger_and_season():
    today = date(2026, 12, 1)
    values = {"sensor.s8": "3"}
    t = logic.normalize_task({"name": "S", "trigger": "sensor", "sensor_entity": "sensor.s8", "sensor_threshold": 5}, today=today)
    assert logic.compute_state(t, today, values.get).status == "due"
    t["season_months"] = [3, 4]
    assert logic.compute_state(t, today, values.get).status == "paused"


def test_validation():
    with pytest.raises(logic.TaskError):
        logic.normalize_task({"name": ""})
    with pytest.raises(logic.TaskError):
        logic.normalize_task({"name": "x", "trigger": "usage"})


def test_rotation():
    today = date(2026, 12, 1)
    t = logic.normalize_task({"name": "R", "assignees": ["person.a", "person.b"], "rotate": True}, today=today)
    assert logic.current_assignee(t) == "person.a"
    logic.complete_task(t, today, None, val)
    assert logic.current_assignee(t) == "person.b"
