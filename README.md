# 🧹 Haushaltsplaner für Home Assistant

Wiederkehrende Haushaltsaufgaben smart im Blick behalten – vom Rückspülfilter bis zum Rauchmelder.

## Funktionen

- **Eigene Dashboard-Karte** im modernen Stil: Überfällig / Diese Woche / Demnächst, Fortschrittsringe, Erledigen mit einem Tipp (inkl. Rückgängig), Verschieben, Anlegen und Bearbeiten direkt in der Karte
- **33 Vorlagen** (Wasser & Technik, Bad, Küche, Wäsche, Sicherheit, Heizung, Saugroboter, Wohnen, Außen & Auto)
- **Drei Auslöser**
  - *Zeit*: alle X Tage/Wochen/Monate/Jahre – wahlweise ab Erledigung oder im festen Rhythmus
  - *Verbrauch*: fällig nach einer Menge auf einem Zähler (z. B. m³ Wasser)
  - *Sensorwert*: fällig, wenn ein Sensor eine Schwelle unter-/überschreitet (z. B. verbleibende Sensorzeit des Saugroboters)
- **Saison**: Aufgaben nur in bestimmten Monaten aktiv (z. B. Heizkörper entlüften im Herbst)
- **Personen**: Aufgaben zuweisen, optional abwechselnd; Erinnerungen an das Gerät der zuständigen Person
- **Push-Erinnerungen** mit den Aktionen *Erledigt*, *Morgen*, *Nächste Woche*
- **NFC-Tags**: Tag am Gerät scannen → Aufgabe erledigt
- **Einkaufsliste**: benötigtes Material landet automatisch auf deiner To-do-Einkaufsliste
- **Urlaubsmodus** pausiert alle Erinnerungen
- **Entitäten**: Sensor pro Aufgabe, Zähler „Überfällig“ / „Bald fällig“, Briefing-Text für Sprachansagen, To-do-Liste „Fällige Aufgaben“ (auch für Assist), Kalender mit allen Terminen

## Installation

1. Marketplace (HACS) → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/phaerke/ha-haushaltsplaner`, Typ *Integration*
2. **Haushaltsplaner** installieren und Home Assistant neu starten
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → Haushaltsplaner*
4. Im Dashboard eine Karte hinzufügen: **Haushaltsplaner** (wird automatisch geladen, keine Ressource nötig)

```yaml
type: custom:haushaltsplaner-card
title: Haushalt          # optional
person: person.philip    # optional: nur Aufgaben dieser Person
upcoming: 4              # Anzahl Einträge unter „Demnächst“
show_people: true        # Personen-Filter im Kopf (ab 2 Personen)
```

## Dienste

| Dienst | Zweck |
|---|---|
| `haushaltsplaner.complete_task` | Aufgabe (Name oder ID) erledigen |
| `haushaltsplaner.snooze_task` | Aufgabe um X Tage verschieben |
| `haushaltsplaner.add_task` | Aufgabe per Automation/Skript anlegen |
| `haushaltsplaner.send_reminders` | Erinnerungen sofort senden |
| `haushaltsplaner.get_briefing` | Ansagetext + Aufgaben nach Status (Antwort) |

### Beispiel: Morgen-Briefing über einen Lautsprecher

```yaml
triggers:
  - trigger: time
    at: "07:30:00"
actions:
  - action: haushaltsplaner.get_briefing
    response_variable: hp
  - action: tts.speak
    target:
      entity_id: tts.home_assistant_cloud
    data:
      media_player_entity_id: media_player.kuche
      message: "{{ hp.text }}"
```

## Events

- `haushaltsplaner_task_completed` – `task_id`, `name`, `by`, `next_due`
- `haushaltsplaner_task_due` – wenn eine Aufgabe bald/heute fällig wird

## Datenschutz

Alle Aufgaben und der Verlauf werden ausschließlich lokal in Home Assistant gespeichert (`.storage/haushaltsplaner.*`) und sind Teil deiner normalen Backups.
