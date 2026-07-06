# Planung: HyTrack-Beispiele zur Verbesserung des Mock-Containers

Stand: 2026-07-06

## Ziel

Die Dateien unter `hytrack_examples/` enthalten echte Rückgaben bzw.
Logauszüge von HyTrack. Sie sollen genutzt werden, um den bestehenden
`mock_hytrack` realistischer zu machen, ohne die einfache steuerbare
Szenario-Logik zu verlieren.

Der Mock soll dadurch zwei Betriebsarten unterstützen:

1. **Szenario-Modus**: einfache, kontrollierte Testfälle wie `idle`,
   `cleaning`, `wait_for_release` oder `released`.
2. **Fixture-/Replay-Modus**: echte, anonymisierte HyTrack-Antworten werden
   direkt als Antwort für passende REST-Endpunkte verwendet.

## Gefundene Beispieldateien

| Datei | Inhalt | Relevanter Mock-Endpunkt |
| --- | --- | --- |
| `HYGET v1.3_display_endoscopes.json` | Liste von 330 Endoskopen, davon 54 aktiviert und 276 deaktiviert | `GET /ifx/v1.3/display/endoscopes` |
| `HYGET v1.json` | Liste von 5 Reprocessing-Devices, u. a. EDC Plus und ETD Double 1-4 | `GET /ifx/v1.3/display/reprocessingdevices` |
| `response_reprodevice_2_status.json` | ETD-Status `Cleaning` mit drei geladenen Endoskopen und `ExpectedEnd` | `GET /ifx/v1.3/display/reprocessingdevices/2/status` |
| `response_reprodevice_5_status_13_25.json` | EDC/Storage-ähnlicher Status mit mehreren Positionen, u. a. `drying` und `expired` | `GET /ifx/v1.3/display/reprocessingdevices/5/status` |
| `EDC.json` | Gerät mit `OperationStatus: Unknown`, leerer Load-Liste | Geräte-Status-Fixture |
| `ETD Double1.json` | ETD mit `OperationStatus: Error` | Geräte-Status-Fixture |
| `ETD Double1_2.json` | ETD mit `OperationStatus: Idle` und leeren Positionen | Geräte-Status-Fixture |
| `Endoscope_ID6_1720703226.json` | Endoskop-Status mit echtem `Progress`-Aufbau, Release/Drying/Disinfection/ManualCleaning-Stationen | `GET /ifx/v1.2/display/endoscopes/6/status` |
| `hytrack.log` | Log echter HyTrack-GETs mit abgefragten Endoskop-IDs und Device-IDs | Analyse/Fixture-Auswahl |

## Wichtige Erkenntnisse aus den Beispielen

### Endoskopliste

`HYGET v1.3_display_endoscopes.json` ist deutlich vollständiger als die
aktuelle Mock-Liste:

- 330 Endoskope insgesamt
- 54 aktivierte Endoskope
- 276 deaktivierte Endoskope
- Felder wie `CustomDescription`, `CustomFields`,
  `DepartmentAssignments`, `Identifiers`, `Status`, `IsEnabled`,
  `RetireDate`

Nutzen:

- realistischere Inventarinitialisierung
- Tests für deaktivierte Endoskope
- spätere Tests für Leihgeräte, Service/Aussonderung und Kinderklinik über
  Kommentar-/Custom-Felder

### Reprocessing-Devices

`HYGET v1.json` enthält echte Geräte:

- EDC Plus mit 12 Positionen
- ETD Double 1-4 mit jeweils 3 Positionen
- echte Device-IDs: 1, 2, 3, 5, 6
- echte Device-Zustände wie `Idle`, `Programend`, `Unknown`

Der Mock sollte diese IDs übernehmen können, damit die echten
Status-Fixtures direkt passen.

### Geräte-Status

Die Statusantworten zeigen mehrere wichtige Fälle:

- ETD `Cleaning` mit `ExpectedEnd`
- ETD `Error`
- ETD `Idle`
- EDC/Storage mit Positionen in `drying`
- Position `expired`
- `ConnectionStatus` kann nicht nur `Connected`, sondern auch ein Datum/String
  sein
- `LastUpdate` kann `null` sein

Nutzen:

- bessere Tests für ETD-Fehler
- bessere Tests für EDC-Trocknung
- bessere Tests für „unknown location/device status“
- bessere Robustheit gegen reale HyTrack-Feldwerte

### Endoskop-Progress

`Endoscope_ID6_1720703226.json` zeigt den echten `Progress`-Aufbau:

- `Station` enthält `Name`, `Profile` und boolesche Flags
- `State` kann `Name: null` enthalten
- Es können Stationen ohne `IsPending`, `IsRunning` oder `IsSuccessful`
  vorkommen
- Release/Drying/Disinfection/ManualCleaning können gemeinsam in `Progress`
  enthalten sein

Das ist besonders relevant für die bereits geänderte Logik um:

- `IsComplete`
- `IsReleased`
- `STATUS_WAIT_FOR_RELEASE`
- Wechsel von `WAIT_FOR_RELEASE` nach `AVAILABLE`

### HyTrack-Log

`hytrack.log` enthält echte Abrufe:

- Token
- ServerTime
- Reprocessingdevice-Status für IDs 1, 2, 3, 5, 6
- Endoscope-Status für viele IDs, z. B. 6, 9, 27, 31, 32, 39, 47, ...

Nutzen:

- Priorisierung, für welche Endoskop-IDs Fixtures besonders nützlich sind
- späterer Replay-Modus für eine reale Polling-Runde

## Vorgeschlagene Zielstruktur im Mock

Die vorhandene Fixture-Logik in `mock_hytrack/app.py` sucht bereits nach
Dateien unter:

```text
mock_hytrack/fixtures/
```

Diese sollte beibehalten und erweitert werden.

Vorgeschlagene Struktur:

```text
mock_hytrack/fixtures/
  real_inventory/
    v1.3_display_endoscopes.json
    v1.3_display_reprocessingdevices.json
  device_status/
    v1.3_display_reprocessingdevices_1_status_idle.json
    v1.3_display_reprocessingdevices_1_status_error.json
    v1.3_display_reprocessingdevices_2_status_cleaning.json
    v1.3_display_reprocessingdevices_5_status_drying.json
  endoscope_status/
    v1.2_display_endoscopes_6_status_incomplete.json
    v1.2_display_endoscopes_6_status_released.json
  scenarios/
    real_cleaning/
      devices.json
      endoscopes.json
      reprodevice_status.json
      endoscope_status.json
```

Alternativ kann die bestehende flache Namenslogik beibehalten werden:

```text
mock_hytrack/fixtures/v1.3_display_endoscopes.json
mock_hytrack/fixtures/v1.3_display_reprocessingdevices.json
mock_hytrack/fixtures/v1.3_display_reprocessingdevices_2_status.json
mock_hytrack/fixtures/v1.2_display_endoscopes_6_status.json
```

Für den ersten Schritt ist die flache Struktur einfacher.

## Umsetzungsvorschlag in Phasen

### Phase 1: Beispiele übernehmen und anonymisieren

Die Dateien aus `hytrack_examples/` werden nicht direkt produktiv verwendet,
sondern als Quelle behandelt.

Aufgaben:

- prüfen, ob Seriennummern, IP-Adressen, UDI, Identifier oder interne IDs
  anonymisiert werden müssen
- daraus Fixtures unter `mock_hytrack/fixtures/` erzeugen
- Originalbeispiele unter `hytrack_examples/` als Referenz behalten

Wichtig: Wenn das GitHub-Repository nicht strikt privat bleiben soll, müssen
die Beispiele vorher anonymisiert werden.

### Phase 2: Endpoints mit echten Fixtures betreiben

Die vorhandenen Fixture-Namen passen bereits gut zu den Endpunkten:

- `v1.3_display_endoscopes.json`
- `v1.3_display_reprocessingdevices.json`
- `v1.3_display_reprocessingdevices_<id>_status.json`
- `v1.2_display_endoscopes_<id>_status.json`

Der Mock sollte per Environment-Variable wählen können:

```bash
HYTRACK_MOCK_FIXTURES=real_inventory
```

oder:

```bash
HYTRACK_MOCK_MODE=fixtures
```

Wenn keine Fixture existiert, fällt der Mock auf die generierte Antwort zurück.

### Phase 3: Szenarien auf echte Fixtures mappen

Bestehende Szenarien sollten reale Fixture-Antworten verwenden können:

| Szenario | Mögliche Fixture-Basis |
| --- | --- |
| `idle` | `ETD Double1_2.json`, leere EDC/ETD-Status |
| `error` | `ETD Double1.json` |
| `cleaning` | `response_reprodevice_2_status.json` |
| `wait_for_release` | Endoscope-Status mit `IsComplete: true`, kein `IsReleased` |
| `released` | Endoscope-Status mit `IsReleased + IsSuccessful` |
| `drying` | `response_reprodevice_5_status_13_25.json` |

Für `wait_for_release` und `released` fehlen wahrscheinlich noch perfekte
echte Fixtures. Die vorhandene Datei `Endoscope_ID6_1720703226.json` ist aber
sehr gut als Vorlage für den echten `Progress`-Aufbau.

### Phase 4: Replay einer echten Polling-Runde

Aus `hytrack.log` kann später ein Replay-Szenario abgeleitet werden:

1. Token
2. ServerTime
3. Reprocessingdevices-Status für IDs 1, 2, 3, 5, 6
4. Endoscope-Status für alle im Log abgefragten IDs

Das Ziel wäre ein Szenario:

```bash
curl -X POST http://localhost:5000/mock/scenario/replay_2026_07_06
```

Damit könnte eine realistische HyTrack-Runde reproduzierbar getestet werden.

## Konkrete Verbesserungen für den Mock

### 1. Realistische Device-IDs

Aktuell nutzt der Mock künstliche IDs wie `2001` und `3001`. Mit den Beispielen
könnte er optional echte IDs nutzen:

- ETD Double 1: `1`
- ETD Double 2: `2`
- ETD Double 3: `3`
- EDC Plus: `5`
- ETD Double 4: `6`

Das erleichtert die direkte Nutzung echter Device-Status-Fixtures.

### 2. Realistische Endoskopliste

Die aktuelle Mock-Liste ist klein und künstlich. Eine optionale
`real_inventory`-Fixture würde:

- echte Typenvielfalt abbilden
- deaktivierte Endoskope abbilden
- zukünftige Lifecycle-Regeln besser testbar machen

### 3. Realistischer Progress-Builder

Der aktuelle `station_progress()` erzeugt nur die minimal notwendigen Flags.
Aus `Endoscope_ID6_1720703226.json` sollte ein realistischerer Builder
abgeleitet werden, der zusätzlich liefert:

- `Name`
- `Profile`
- vollständige Station-Objekte
- `State.Name`

### 4. EDC-/Drying-Szenario

`response_reprodevice_5_status_13_25.json` erlaubt ein neues Szenario:

```text
drying
```

Dieses sollte prüfen:

- mehrere Endoskope im EDC
- Status `drying`
- Status `expired`
- Positionen mit und ohne Endoskop
- Verhalten bei `OperationStatus: Unknown`

### 5. Error-Szenario mit echter Antwort

`ETD Double1.json` kann das bestehende `error`-Szenario ersetzen oder ergänzen.

## Risiken und offene Punkte

- Die Beispiele enthalten echte Seriennummern, Identifier, IP-Adressen und
  ggf. klinikinterne Informationen. Vor Push in ein öffentliches Repository
  müssen sie anonymisiert werden.
- Der Mock darf nicht zu stark an einen einzelnen echten Datenstand gekoppelt
  werden; die einfachen Szenarien sollen weiterhin schnell und verständlich
  bleiben.
- Manche Beispielwerte wirken semantisch ungewöhnlich, z. B.
  `ConnectionStatus` als Datum/String. Genau das ist für Robustheitstests
  nützlich, darf aber nicht versehentlich im generischen Mock als Normalfall
  missverstanden werden.
- Für die neue `wait_for_release`-/Freigabe-Logik fehlen noch ideale echte
  Paar-Fixtures:
  - abgeschlossen ohne Freigabe
  - gleiche Aufbereitung nach Benutzerfreigabe

## Empfohlener nächster Schritt

1. `hytrack_examples/` als Referenz im Repository behalten, sofern das Repo
   privat ist.
2. Eine anonymisierte Fixture-Kopie unter `mock_hytrack/fixtures/` erzeugen.
3. Den Mock um `HYTRACK_MOCK_MODE=fixtures` oder
   `HYTRACK_MOCK_FIXTURE_SET=<name>` erweitern.
4. Neues Szenario `drying` auf Basis von
   `response_reprodevice_5_status_13_25.json` ergänzen.
5. Bestehende Szenarien `cleaning` und `error` optional auf echte
   Device-Status-Fixtures umstellen.
