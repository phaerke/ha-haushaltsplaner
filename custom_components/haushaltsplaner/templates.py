"""Vorlagen für typische wiederkehrende Haushaltsaufgaben.

Intervalle sind übliche Richtwerte – Herstellerangaben gehen vor.
"""

from __future__ import annotations

TEMPLATES: list[dict] = [
    # Wasser & Technik
    {"category": "Wasser & Technik", "name": "Rückspülfilter spülen", "icon": "mdi:filter-outline",
     "interval_value": 2, "interval_unit": "months",
     "notes": "Eimer unterstellen, Spülventil öffnen und ca. 30 Sekunden spülen. Herstellerangabe beachten (meist alle 2–6 Monate)."},
    {"category": "Wasser & Technik", "name": "Wasserfilter-Kartusche wechseln", "icon": "mdi:water-check-outline",
     "interval_value": 6, "interval_unit": "months", "shopping_item": "Wasserfilter-Kartusche"},
    {"category": "Wasser & Technik", "name": "Perlatoren entkalken", "icon": "mdi:faucet",
     "interval_value": 3, "interval_unit": "months"},
    {"category": "Wasser & Technik", "name": "Siphons reinigen", "icon": "mdi:pipe",
     "interval_value": 6, "interval_unit": "months"},
    {"category": "Wasser & Technik", "name": "Home-Assistant-Backup prüfen", "icon": "mdi:backup-restore",
     "interval_value": 1, "interval_unit": "months"},
    # Bad
    {"category": "Bad", "name": "Duschkopf entkalken", "icon": "mdi:shower-head",
     "interval_value": 3, "interval_unit": "months", "shopping_item": "Entkalker"},
    {"category": "Bad", "name": "Abfluss Dusche reinigen", "icon": "mdi:shower",
     "interval_value": 1, "interval_unit": "months"},
    {"category": "Bad", "name": "Duschvorhang / Fugen reinigen", "icon": "mdi:spray-bottle",
     "interval_value": 2, "interval_unit": "months"},
    # Küche
    {"category": "Küche", "name": "Spülmaschinensieb reinigen", "icon": "mdi:dishwasher",
     "interval_value": 4, "interval_unit": "weeks"},
    {"category": "Küche", "name": "Spülmaschine Maschinenpflege", "icon": "mdi:dishwasher-alert",
     "interval_value": 3, "interval_unit": "months", "shopping_item": "Maschinenpfleger Spülmaschine"},
    {"category": "Küche", "name": "Dunstabzugsfilter reinigen", "icon": "mdi:fan",
     "interval_value": 2, "interval_unit": "months"},
    {"category": "Küche", "name": "Kaffeemaschine entkalken", "icon": "mdi:coffee-maker-outline",
     "interval_value": 2, "interval_unit": "months", "shopping_item": "Entkalker Kaffeemaschine"},
    {"category": "Küche", "name": "Kühlschrank auswischen", "icon": "mdi:fridge-outline",
     "interval_value": 2, "interval_unit": "months"},
    {"category": "Küche", "name": "Gefrierschrank abtauen", "icon": "mdi:snowflake-melt",
     "interval_value": 1, "interval_unit": "years"},
    {"category": "Küche", "name": "Backofen reinigen", "icon": "mdi:stove",
     "interval_value": 3, "interval_unit": "months"},
    # Wäsche
    {"category": "Wäsche", "name": "Flusensieb Waschmaschine reinigen", "icon": "mdi:washing-machine",
     "interval_value": 2, "interval_unit": "months"},
    {"category": "Wäsche", "name": "Waschmaschine heiß durchlaufen lassen", "icon": "mdi:thermometer-high",
     "interval_value": 1, "interval_unit": "months"},
    {"category": "Wäsche", "name": "Trockner: Kondensator reinigen", "icon": "mdi:tumble-dryer",
     "interval_value": 1, "interval_unit": "months"},
    # Sicherheit
    {"category": "Sicherheit", "name": "Rauchmelder testen", "icon": "mdi:smoke-detector-variant",
     "interval_value": 1, "interval_unit": "years"},
    {"category": "Sicherheit", "name": "Feuerlöscher prüfen lassen", "icon": "mdi:fire-extinguisher",
     "interval_value": 2, "interval_unit": "years"},
    {"category": "Sicherheit", "name": "Verbandskasten prüfen", "icon": "mdi:medical-bag",
     "interval_value": 1, "interval_unit": "years"},
    # Heizung & Lüftung
    {"category": "Heizung & Lüftung", "name": "Heizkörper entlüften", "icon": "mdi:radiator",
     "interval_value": 1, "interval_unit": "years", "season_months": [9, 10, 11]},
    {"category": "Heizung & Lüftung", "name": "Heizkörper-Batterien prüfen", "icon": "mdi:battery-alert-variant-outline",
     "interval_value": 1, "interval_unit": "years", "season_months": [9, 10]},
    {"category": "Heizung & Lüftung", "name": "Lüftungsfilter wechseln", "icon": "mdi:air-filter",
     "interval_value": 6, "interval_unit": "months", "shopping_item": "Lüftungsfilter"},
    # Saugroboter
    {"category": "Saugroboter", "name": "Saugroboter: Sensoren reinigen", "icon": "mdi:robot-vacuum",
     "interval_value": 1, "interval_unit": "months"},
    {"category": "Saugroboter", "name": "Saugroboter: Hauptbürste reinigen", "icon": "mdi:robot-vacuum-variant",
     "interval_value": 2, "interval_unit": "weeks"},
    {"category": "Saugroboter", "name": "Saugroboter: Filter wechseln", "icon": "mdi:air-filter",
     "interval_value": 3, "interval_unit": "months", "shopping_item": "Filter Saugroboter"},
    # Wohnen
    {"category": "Wohnen", "name": "Matratze wenden", "icon": "mdi:bed-outline",
     "interval_value": 3, "interval_unit": "months"},
    {"category": "Wohnen", "name": "Bettdecken & Kissen waschen", "icon": "mdi:bed-double-outline",
     "interval_value": 6, "interval_unit": "months"},
    {"category": "Wohnen", "name": "Fenster putzen", "icon": "mdi:window-closed-variant",
     "interval_value": 3, "interval_unit": "months", "season_months": [3, 4, 5, 6, 7, 8, 9, 10]},
    # Außen & Auto
    {"category": "Außen & Auto", "name": "Dachrinne reinigen", "icon": "mdi:home-roof",
     "interval_value": 1, "interval_unit": "years", "season_months": [11]},
    {"category": "Außen & Auto", "name": "Reifen wechseln (Winter)", "icon": "mdi:car-tire-alert",
     "interval_value": 1, "interval_unit": "years", "mode": "fixed", "season_months": [10, 11]},
    {"category": "Außen & Auto", "name": "Reifen wechseln (Sommer)", "icon": "mdi:car-tire-alert",
     "interval_value": 1, "interval_unit": "years", "mode": "fixed", "season_months": [3, 4]},
]
