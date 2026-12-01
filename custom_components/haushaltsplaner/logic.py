"""Reine Berechnungslogik (ohne Home-Assistant-Abhängigkeiten, gut testbar)."""

from __future__ import annotations

import calendar
import copy
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable
import uuid

from .const import (
    MODE_AFTER_COMPLETION,
    MODE_FIXED,
    PRIORITIES,
    STATUS_DUE,
    STATUS_OK,
    STATUS_OVERDUE,
    STATUS_PAUSED,
    STATUS_SOON,
    TRIGGER_SENSOR,
    TRIGGER_TIME,
    TRIGGER_USAGE,
    TRIGGERS,
    UNITS,
)

# ---------------------------------------------------------------- Datum


def add_interval(start: date, value: int, unit: str) -> date:
    """Addiert ein Intervall auf ein Datum (Monate/Jahre kalendertreu)."""
    value = int(value)
    if unit == "days":
        return start + timedelta(days=value)
    if unit == "weeks":
        return start + timedelta(weeks=value)
    months = value * 12 if unit == "years" else value
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def interval_days(value: int, unit: str) -> int:
    """Ungefähre Länge eines Intervalls in Tagen (für Fortschritt)."""
    factor = {"days": 1, "weeks": 7, "months": 30.44, "years": 365.25}[unit]
    return max(1, round(int(value) * factor))


def parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- Aufgabe

DEFAULTS: dict[str, Any] = {
    "name": "",
    "icon": "mdi:checkbox-marked-circle-outline",
    "area_id": None,
    "trigger": TRIGGER_TIME,
    "interval_value": 1,
    "interval_unit": "months",
    "mode": MODE_AFTER_COMPLETION,
    "next_due": None,
    "lead_days": 3,
    "usage_entity": None,
    "usage_amount": None,
    "usage_baseline": None,
    "sensor_entity": None,
    "sensor_operator": "below",
    "sensor_threshold": None,
    "season_months": [],
    "assignees": [],
    "rotate": False,
    "current_assignee": 0,
    "priority": "normal",
    "notes": "",
    "notify": True,
    "briefing": True,
    "nfc_tag": None,
    "shopping_item": None,
    "shopping_added_cycle": None,
    "snoozed_until": None,
    "last_done": None,
    "history": [],
}

EDITABLE = [k for k in DEFAULTS if k not in ("history", "shopping_added_cycle", "current_assignee")]


class TaskError(ValueError):
    """Ungültige Aufgabendaten."""


def normalize_task(data: dict, existing: dict | None = None, today: date | None = None) -> dict:
    """Validiert und vervollständigt Aufgabendaten."""
    today = today or date.today()
    task = copy.deepcopy(existing) if existing else copy.deepcopy(DEFAULTS)
    for key in EDITABLE:
        if key in data:
            task[key] = data[key]
    for key, value in DEFAULTS.items():
        task.setdefault(key, value if not isinstance(value, list) else list(value))

    task["id"] = task.get("id") or uuid.uuid4().hex[:12]
    task["name"] = str(task["name"] or "").strip()
    if not task["name"]:
        raise TaskError("Name fehlt")
    if task["trigger"] not in TRIGGERS:
        raise TaskError("Unbekannter Auslöser")
    if task["interval_unit"] not in UNITS:
        raise TaskError("Unbekannte Intervall-Einheit")
    try:
        task["interval_value"] = max(1, int(task["interval_value"]))
        task["lead_days"] = max(0, int(task["lead_days"] or 0))
    except (TypeError, ValueError) as err:
        raise TaskError("Intervall ungültig") from err
    if task["mode"] not in (MODE_AFTER_COMPLETION, MODE_FIXED):
        task["mode"] = MODE_AFTER_COMPLETION
    if task["priority"] not in PRIORITIES:
        task["priority"] = "normal"
    task["season_months"] = sorted({int(m) for m in task["season_months"] or [] if 1 <= int(m) <= 12})
    task["assignees"] = [a for a in task["assignees"] or [] if isinstance(a, str) and a]
    for key in ("usage_amount", "sensor_threshold", "usage_baseline"):
        task[key] = _to_float(task[key])
    for key in ("nfc_tag", "shopping_item", "usage_entity", "sensor_entity", "area_id"):
        task[key] = (str(task[key]).strip() or None) if task[key] else None
    task["next_due"] = (parse_date(task["next_due"]) or today).isoformat()
    task["snoozed_until"] = d.isoformat() if (d := parse_date(task["snoozed_until"])) else None
    task["last_done"] = d.isoformat() if (d := parse_date(task["last_done"])) else None

    if task["trigger"] == TRIGGER_USAGE and (not task["usage_entity"] or not task["usage_amount"]):
        raise TaskError("Für Verbrauch werden Sensor und Menge benötigt")
    if task["trigger"] == TRIGGER_SENSOR and (not task["sensor_entity"] or task["sensor_threshold"] is None):
        raise TaskError("Für Sensorwert werden Sensor und Schwelle benötigt")
    if task["sensor_operator"] not in ("below", "above"):
        task["sensor_operator"] = "below"
    return task


# ---------------------------------------------------------------- Status


@dataclass
class TaskState:
    status: str
    due_date: date | None
    days: int | None
    progress: float | None
    detail: str


def in_season(task: dict, today: date) -> bool:
    months = task.get("season_months") or []
    return not months or today.month in months


def compute_state(task: dict, today: date, get_value: Callable[[str], Any]) -> TaskState:
    """Berechnet Status, Fälligkeit und Fortschritt einer Aufgabe."""
    snoozed = parse_date(task.get("snoozed_until"))
    if snoozed and snoozed <= today:
        snoozed = None
    trigger = task.get("trigger", TRIGGER_TIME)

    if trigger == TRIGGER_TIME:
        due = parse_date(task.get("next_due")) or today
        if snoozed and snoozed > due:
            due = snoozed
        days = (due - today).days
        length = interval_days(task["interval_value"], task["interval_unit"])
        progress = min(1.0, max(0.0, 1 - days / length))
        status = _status_from_days(days, task.get("lead_days", 3))
        detail = _days_text(days)
        if snoozed and due == snoozed and days > 0:
            status = STATUS_OK
            detail = f"Verschoben auf {snoozed.strftime('%d.%m.')}"
    else:
        entity = task.get("usage_entity") if trigger == TRIGGER_USAGE else task.get("sensor_entity")
        value = _to_float(get_value(entity)) if entity else None
        due, days = None, None
        if value is None:
            status, progress, detail = STATUS_OK, None, "Sensor nicht verfügbar"
        elif trigger == TRIGGER_USAGE:
            baseline = task.get("usage_baseline")
            baseline = value if baseline is None else baseline
            used = value - baseline
            amount = task["usage_amount"] or 1
            progress = max(0.0, used / amount)
            if progress >= 1.1:
                status = STATUS_OVERDUE
            elif progress >= 1:
                status = STATUS_DUE
            elif progress >= 0.85:
                status = STATUS_SOON
            else:
                status = STATUS_OK
            rest = amount - used
            detail = f"noch {_fmt(rest)} bis fällig" if rest > 0 else f"{_fmt(-rest)} drüber"
            progress = min(1.0, progress)
        else:
            threshold = task["sensor_threshold"]
            below = task.get("sensor_operator") == "below"
            hit = value <= threshold if below else value >= threshold
            status = STATUS_DUE if hit else STATUS_OK
            progress = 1.0 if hit else None
            detail = f"Aktuell {_fmt(value)} (Schwelle {_fmt(threshold)})"
        if snoozed and status != STATUS_OK:
            status, detail = STATUS_OK, f"Verschoben bis {snoozed.strftime('%d.%m.')}"

    if not in_season(task, today):
        status = STATUS_PAUSED
        detail = "Außerhalb der Saison"
    return TaskState(status, due, days, progress, detail)


def _status_from_days(days: int, lead: int) -> str:
    if days < 0:
        return STATUS_OVERDUE
    if days == 0:
        return STATUS_DUE
    if days <= lead:
        return STATUS_SOON
    return STATUS_OK


def _days_text(days: int) -> str:
    if days < -1:
        return f"{-days} Tage überfällig"
    if days == -1:
        return "Seit gestern fällig"
    if days == 0:
        return "Heute fällig"
    if days == 1:
        return "Morgen fällig"
    return f"in {days} Tagen"


def _fmt(value: float) -> str:
    return f"{value:.0f}" if abs(value) >= 10 else f"{value:.1f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- Aktionen


def complete_task(task: dict, today: date, by: str | None, get_value: Callable[[str], Any]) -> dict:
    """Markiert eine Aufgabe als erledigt und plant die nächste Fälligkeit."""
    prev = {
        "next_due": task.get("next_due"),
        "usage_baseline": task.get("usage_baseline"),
        "last_done": task.get("last_done"),
        "snoozed_until": task.get("snoozed_until"),
        "current_assignee": task.get("current_assignee", 0),
    }
    unit, value = task["interval_unit"], task["interval_value"]
    if task.get("mode") == MODE_FIXED:
        nxt = parse_date(task.get("next_due")) or today
        while nxt <= today:
            nxt = add_interval(nxt, value, unit)
    else:
        nxt = add_interval(today, value, unit)
    task["next_due"] = nxt.isoformat()
    task["last_done"] = today.isoformat()
    task["snoozed_until"] = None
    if task.get("trigger") == TRIGGER_USAGE and task.get("usage_entity"):
        current = _to_float(get_value(task["usage_entity"]))
        if current is not None:
            task["usage_baseline"] = current
    if task.get("rotate") and task.get("assignees"):
        task["current_assignee"] = (task.get("current_assignee", 0) + 1) % len(task["assignees"])
    history = list(task.get("history") or [])
    history.insert(0, {"date": today.isoformat(), "by": by, "prev": prev})
    task["history"] = history
    return task


def undo_completion(task: dict) -> bool:
    """Macht die letzte Erledigung rückgängig."""
    history = list(task.get("history") or [])
    if not history:
        return False
    entry = history.pop(0)
    for key, val in (entry.get("prev") or {}).items():
        task[key] = val
    task["history"] = history
    return True


def snooze_task(task: dict, today: date, days: int) -> dict:
    task["snoozed_until"] = (today + timedelta(days=max(1, int(days)))).isoformat()
    return task


def current_assignee(task: dict) -> str | None:
    assignees = task.get("assignees") or []
    if not assignees:
        return None
    if task.get("rotate"):
        return assignees[task.get("current_assignee", 0) % len(assignees)]
    return assignees[0]


def shopping_cycle(task: dict) -> str:
    """Schlüssel für den aktuellen Zyklus (damit Material nur einmal auf die Liste kommt)."""
    return f"{len(task.get('history') or [])}:{task.get('next_due')}"
