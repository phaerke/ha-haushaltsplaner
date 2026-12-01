"""Konstanten für den Haushaltsplaner."""

from __future__ import annotations

DOMAIN = "haushaltsplaner"
VERSION = "0.1.0"

STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1

SIGNAL_UPDATED = f"{DOMAIN}_updated"
SIGNAL_TASK_ADDED = f"{DOMAIN}_task_added"

EVENT_TASK_COMPLETED = f"{DOMAIN}_task_completed"
EVENT_TASK_DUE = f"{DOMAIN}_task_due"

FRONTEND_URL = f"/{DOMAIN}_static"
CARD_FILENAME = "haushaltsplaner-card.js"

# Optionen
CONF_NOTIFY_SERVICES = "notify_services"
CONF_NOTIFY_TIME = "notify_time"
CONF_SHOPPING_LIST = "shopping_list"
CONF_PERSON_NOTIFY = "person_notify"
DEFAULT_NOTIFY_TIME = "18:00:00"

# Auslöser
TRIGGER_TIME = "time"
TRIGGER_USAGE = "usage"
TRIGGER_SENSOR = "sensor"
TRIGGERS = [TRIGGER_TIME, TRIGGER_USAGE, TRIGGER_SENSOR]

MODE_AFTER_COMPLETION = "after_completion"
MODE_FIXED = "fixed"

UNITS = ["days", "weeks", "months", "years"]
PRIORITIES = ["low", "normal", "high"]

# Status
STATUS_OK = "ok"
STATUS_SOON = "soon"
STATUS_DUE = "due"
STATUS_OVERDUE = "overdue"
STATUS_PAUSED = "paused"
STATUSES = [STATUS_OVERDUE, STATUS_DUE, STATUS_SOON, STATUS_OK, STATUS_PAUSED]

STATUS_LABELS = {
    STATUS_OK: "Im Plan",
    STATUS_SOON: "Bald fällig",
    STATUS_DUE: "Heute fällig",
    STATUS_OVERDUE: "Überfällig",
    STATUS_PAUSED: "Pausiert",
}

HISTORY_LIMIT = 50

NOTIFY_ACTION_PREFIX = "HHP"
