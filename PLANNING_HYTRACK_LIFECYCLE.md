# Planung: HyTrack-Lebenszyklus und Kinderklinik-Zuordnung

Stand: 2026-07-06

## Ziel

HyTrack ist die führende Quelle für Eigenschaften und Dokumentation eines
Endoskops. Das Dashboard führt keine eigene Lebenszyklus-Historie, sondern
stellt den aktuellen Zustand dar und protokolliert Änderungen im Log.

## Geplante Regeln für deaktivierte Endoskope

| HyTrack-Zustand | Dashboard-Aktion | Log-Ereignis |
| --- | --- | --- |
| Aktiv | Aufnehmen oder aktualisieren | Nur bei neuer Erkennung oder Reaktivierung |
| Deaktiviert, Leihgerät | Aus Laufzeitstatus und Dashboard entfernen | Leihgerät deaktiviert und entfernt |
| Deaktiviert, Klinikbesitz, Service | Mit `STATUS_IN_SERVICE` anzeigen | Für Service deaktiviert |
| Deaktiviert, Klinikbesitz, ausgemustert | Aus Laufzeitstatus und Dashboard entfernen | Ausgemustert und entfernt |
| Deaktiviert, Klinikbesitz, unklar | Nicht automatisch entfernen | Warnung: HyTrack-Dokumentation prüfen |

## Kinderklinik

Die feste Seriennummernliste soll entfallen. Stattdessen soll HyTrack als
Quelle der Wahrheit genutzt werden. In der echten Antwort von
`GET /ifx/v1.3/display/endoscopes` wurde das relevante Feld bestätigt:

```text
CustomDescription: Kinderklinik
```

In `hytrack_examples/HYGET v1.3_display_endoscopes.json` sind aktuell 5 aktive
Endoskope mit dieser Kennzeichnung enthalten:

| HyTrack-ID | Seriennummer | Typ | CustomDescription | Aktiv |
| ---: | --- | --- | --- | --- |
| 92 | 2112436 | BF-XP190 | Kinderklinik | ja |
| 112 | 2242769 | BF-P180 | Kinderklinik | ja |
| 117 | 2763096 | BF-1T60 | Kinderklinik | ja |
| 171 | 2203392 | GIF-Q180 | Kinderklinik | ja |
| 304 | 2516141 | BF-P190 | Kinderklinik | ja |

### Zielverhalten

- Die Zuordnung zur Gruppe `Kinderklinik` kommt aus HyTrack
  `CustomDescription`.
- Manuelle Seriennummern in `config.json` sollen dafür nicht mehr notwendig
  sein.
- Änderungen in HyTrack werden beim nächsten Endoskop-Inventarrefresh
  übernommen.
- Das Dashboard führt keine eigene Historie über diese Zuordnung.
- Änderungen sollen nur im Log nachvollziehbar sein, z. B. wenn ein Endoskop
  neu als Kinderklinik erkannt wird oder diese Zuordnung verliert.

### Vorgeschlagene Datenübernahme

`obs_hytrack.find_endoscopes()` übernimmt zusätzlich zum Typ das Feld
`CustomDescription` in die Laufzeitstruktur:

```python
hytrack_endos[hytrack_id] = {
    "serialno": serialno,
    "type": typename,
    "custom_description": e.get("CustomDescription", ""),
}
```

`state.restart()` übernimmt diese Eigenschaft in `state.endo_status`:

```python
e["custom_description"] = he.get("custom_description", "")
```

Damit steht die Information überall zur Verfügung:

- Dashboard-Gruppierung
- MQTT-Kinderklinik-Events
- spätere Lifecycle-Entscheidungen

### Vorgeschlagene Klassifizierungsregel

Die Gruppierungsregeln sollen dafür einen neuen Filter unterstützen:

```python
{
    "name": "Kinderklinik",
    "filter": [{"custom_description_contains": "Kinderklinik"}]
}
```

Die Suche soll Groß-/Kleinschreibung ignorieren.

Die bisherige statische Seriennummernliste kann danach entfernt werden:

```python
{
    "name": "Kinderklinik",
    "filter": [
        { "serialno": "1234567" },
        { "serialno": "1234568" },
        { "serialno": "1234569" },
        { "serialno": "1234570" },
    ]
}
```

Für eine Übergangsphase kann beides parallel erlaubt werden:

```python
{
    "name": "Kinderklinik",
    "filter": [
        { "custom_description_contains": "Kinderklinik" },
        { "serialno": "1234567" }
    ]
}
```

Das ist hilfreich, falls in HyTrack noch nicht alle Geräte sauber gepflegt sind.

### Auswirkungen auf MQTT-Kinderklinik-Events

Die MQTT-Logik für Kinderklinik-Statusänderungen soll dieselbe
Klassifizierungsfunktion verwenden wie das Dashboard. Sobald
`custom_description_contains` unterstützt wird, gilt automatisch:

- Statusänderungen dieser HyTrack-markierten Endoskope werden published.
- Location-Commands werden nur für diese Endoskope akzeptiert.
- Die manuelle Pflege von Kinderklinik-Seriennummern entfällt auch für MQTT.

### Empfohlene Implementierungsphasen

1. `CustomDescription` aus HyTrack-Inventar in `hytrack_endos` übernehmen.
2. `state.restart()` um `custom_description` erweitern.
3. Gemeinsame Klassifizierung um `custom_description_contains` erweitern.
4. Default-Konfiguration von Kinderklinik-Seriennummern auf
   `custom_description_contains` umstellen.
5. Mock-Daten und Fixture-Planung anpassen, sodass mindestens ein
   Mock-Endoskop `CustomDescription: "Kinderklinik"` enthält.
6. Tests:
   - Endoskop mit `CustomDescription: "Kinderklinik"` erscheint in Gruppe
     Kinderklinik.
   - Entfernen der Beschreibung in HyTrack entfernt die Gruppenzuordnung beim
     nächsten Inventarrefresh.
   - MQTT-Statuspublish erfolgt nur für so klassifizierte Endoskope.
   - MQTT-Location-Command wird für andere Endoskope abgelehnt.

## Vorschlag für Service und Ausmusterung

Falls HyTrack kein eigenes Feld bietet, können strukturierte Kommentar-Marker
verwendet werden:

```text
[dashboard:service]
[dashboard:ausgesondert]
```

Freitext wie `Service` oder `Ausgeschieden` ist ebenfalls möglich, aber weniger
robust gegen Tippfehler und Missverständnisse.

## Noch durchzuführende HyTrack-API-Tests

Vor der Implementierung werden anonymisierte Beispielantworten aus dem
HyTrack-Endoskopinventar benötigt. Zu prüfen sind:

1. Exakter JSON-Schlüssel und Wertebereich für „Leihgerät“.
2. ~~Exakter JSON-Schlüssel für den Kommentar.~~
   Für Kinderklinik bestätigt: `CustomDescription`.
3. Vorhandensein eines separaten Felds für Service, Ausmusterung oder einen
   vergleichbaren Lebenszyklus.
4. Verhalten bei aktiv → deaktiviert → aktiv.
5. Ob `CustomDescription` beim normalen Inventar-Endpunkt sofort aktualisiert
   geliefert wird, wenn der Wert in HyTrack geändert wird.

Erst danach werden die konkreten Felder und Übergangsregeln implementiert.

## Nicht Teil der Änderung

- Keine Historientabelle oder Audit-Datenbank im Dashboard.
- Keine Pflege von Service- oder Ausmusterungsentscheidungen im Dashboard.
- Keine automatische Aussonderung anhand von Zeitabläufen oder Vermutungen.
