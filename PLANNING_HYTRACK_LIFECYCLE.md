# Planung: HyTrack-Lebenszyklus und Kinderklinik-Zuordnung

Stand: 2026-06-21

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

Die feste Seriennummernliste soll entfallen. Stattdessen soll der
HyTrack-Kommentar ausgewertet werden:

```text
Kommentar enthält: Kinderklinik
```

Die Gruppierungsregeln sollen dafür `comment_contains` unterstützen:

```python
{
    "name": "Kinderklinik",
    "filter": [{"comment_contains": "Kinderklinik"}]
}
```

Die Suche soll Groß-/Kleinschreibung ignorieren.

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
2. Exakter JSON-Schlüssel für den Kommentar.
3. Vorhandensein eines separaten Felds für Service, Ausmusterung oder einen
   vergleichbaren Lebenszyklus.
4. Verhalten bei aktiv → deaktiviert → aktiv.
5. Ob Kommentar und Eigenschaften beim normalen Inventar-Endpunkt sofort
   aktualisiert geliefert werden.

Erst danach werden die konkreten Felder und Übergangsregeln implementiert.

## Nicht Teil der Änderung

- Keine Historientabelle oder Audit-Datenbank im Dashboard.
- Keine Pflege von Service- oder Ausmusterungsentscheidungen im Dashboard.
- Keine automatische Aussonderung anhand von Zeitabläufen oder Vermutungen.
