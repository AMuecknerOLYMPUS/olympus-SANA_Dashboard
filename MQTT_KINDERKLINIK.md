# MQTT-Schnittstelle: Kinderklinik-Endoskope

Stand: 2026-07-06  
Branch/Implementierung: `feature/mqtt-resilience`

Dieses Dokument beschreibt die MQTT-Erweiterung für Endoskope der Gruppe
`Kinderklinik`. Es ist als Schnittstellenbeschreibung für externe Entwickler
gedacht.

Die Erweiterung hat zwei Aufgaben:

1. Das Dashboard veröffentlicht Status- und Location-Änderungen von
   Kinderklinik-Endoskopen per MQTT.
2. Eine externe Anwendung kann die angezeigte Location eines Kinderklinik-
   Endoskops per MQTT ändern.

Hinweis: Diese Schnittstelle ist Bestandteil des MQTT-Resilience-/
Kinderklinik-Branches. Im `main`-Branch kann diese Erweiterung fehlen oder noch
nicht vollständig aktiv sein.

## Grundprinzip

Ein Endoskop gilt als Kinderklinik-Endoskop, wenn es durch die interne
Klassifizierungslogik der Gruppe `Kinderklinik` zugeordnet wird.

Aktuell erfolgt diese Zuordnung über `classify` aus der Dashboard-
Konfiguration. Die Implementierung unterstützt dabei folgende Filterarten:

- `serialno`
- `serialno_prefix`
- `type`
- `type_prefix`

Zukünftig soll die Kinderklinik-Zuordnung aus HyTrack `display/endoscopes`
über das Feld `CustomDescription: "Kinderklinik"` abgeleitet werden. Die
MQTT-Schnittstelle soll davon unabhängig bleiben: Entscheidend ist nur, dass
das Endoskop intern der Gruppe `Kinderklinik` zugeordnet ist.

## Konfiguration

Relevante Konfigurationswerte:

```json
{
  "mqtt_publish_kinderklinik_status": true,
  "mqtt_publish_kinderklinik_topic": "dashboard/events/endoscopes/kinderklinik",
  "mqtt_publish_kinderklinik_qos": 1,
  "mqtt_publish_kinderklinik_retain": true,
  "mqtt_command_kinderklinik_topic": "dashboard/commands/endoscopes/kinderklinik"
}
```

| Schlüssel | Bedeutung |
| --- | --- |
| `mqtt_publish_kinderklinik_status` | Aktiviert oder deaktiviert das Veröffentlichen von Kinderklinik-Statusmeldungen. |
| `mqtt_publish_kinderklinik_topic` | Basis-Topic für vom Dashboard veröffentlichte Statusmeldungen. |
| `mqtt_publish_kinderklinik_qos` | QoS für Status-Events und Acknowledgements. Default/Empfehlung: `1`. |
| `mqtt_publish_kinderklinik_retain` | Ob der letzte Status retained veröffentlicht wird. Default/Empfehlung: `true`. |
| `mqtt_command_kinderklinik_topic` | Basis-Topic für Befehle an das Dashboard. |

## Topic-Übersicht

| Richtung | Topic | QoS | Retain | Bedeutung |
| --- | --- | --- | --- | --- |
| Dashboard → extern | `dashboard/events/endoscopes/kinderklinik/<serialno>/status` | konfiguriert, Default `1` | konfiguriert, Default `true` | Status- oder Location-Änderung eines Kinderklinik-Endoskops |
| extern → Dashboard | `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set` | empfohlen `1` | nein | Externe Anwendung setzt die angezeigte Location |
| Dashboard → extern | `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/ack` | konfiguriert, Default `1` | nein | Bestätigung oder Fehlermeldung zum Location-Befehl |

Empfohlene Subscriptions für externe Anwendungen:

```text
dashboard/events/endoscopes/kinderklinik/+/status
dashboard/commands/endoscopes/kinderklinik/+/location/ack
```

Das Dashboard subscribed selbst auf:

```text
dashboard/commands/endoscopes/kinderklinik/+/location/set
```

Die tatsächlichen Basis-Topics können über die Konfiguration geändert werden.

## Status-Event

Das Dashboard veröffentlicht ein Status-Event, wenn sich bei einem
Kinderklinik-Endoskop die Statusnummer oder die Location ändert.

Topic:

```text
dashboard/events/endoscopes/kinderklinik/<serialno>/status
```

Beispiel:

```json
{
  "event": "status_changed",
  "source": "hytrack",
  "reason": "released_available",
  "serialno": "1234567",
  "hytrack_id": 1001,
  "type": "GIF-HQ190",
  "name": "567",
  "group": "Kinderklinik",
  "location": "Aufbereitung: REIN",
  "previous_location": "ETD 1",
  "status": {
    "no": 1,
    "msg": "Verwendbar",
    "submsg": "Zuletzt aufbereitet:"
  },
  "previous_status": {
    "no": 11,
    "msg": "Warten auf Freigabe",
    "submsg": "Warten seit:"
  },
  "timestamp": 1783192139,
  "timestamp_iso": "2026-07-04T21:08:59+02:00",
  "timestamp_expected_end": 1783537739,
  "timestamp_last_reprocessing": 1783192139,
  "wait_for_release_overdue": false
}
```

### Felder

| Feld | Typ | Stabilität | Bedeutung |
| --- | --- | --- | --- |
| `event` | string | stabil | Ereignistyp. Aktuell `status_changed`. |
| `source` | string | stabil | Auslöser der Änderung, z. B. `hytrack`, `mqtt`, `dashboard` oder ein externer Name. |
| `reason` | string | erweiterbar | Fachlicher Grund der Änderung. Neue Werte können ergänzt werden. |
| `serialno` | string | stabil | Seriennummer des Endoskops. |
| `hytrack_id` | number/null | optional | HyTrack-ID, falls bekannt. |
| `type` | string/null | optional | Endoskoptyp. |
| `name` | string/null | optional | Anzeigename des Endoskops. |
| `group` | string | stabil | Für diese Schnittstelle immer `Kinderklinik`. |
| `location` | string | stabil | Aktuelle Location im Dashboard. |
| `previous_location` | string | stabil | Location vor der Änderung. |
| `status` | object | stabil | Aktueller Dashboard-Status. |
| `previous_status` | object | stabil | Dashboard-Status vor der Änderung. |
| `timestamp` | number | stabil | Unix-Zeitpunkt der Veröffentlichung. |
| `timestamp_iso` | string | stabil | ISO-Zeitpunkt in Zeitzone `Europe/Berlin`. |
| `timestamp_expected_end` | number/null | optional | Erwartetes Ende eines laufenden Prozesses, falls vorhanden. |
| `timestamp_last_reprocessing` | number/null | optional | Zeitpunkt der letzten Aufbereitung, falls vorhanden. |
| `wait_for_release_overdue` | boolean | stabil | `true`, wenn der Status `Warten auf Freigabe` länger als konfiguriert besteht. |

### Statusobjekt

`status` und `previous_status` haben dieselbe Struktur:

```json
{
  "no": 11,
  "msg": "Warten auf Freigabe",
  "submsg": "Warten seit:"
}
```

`no` ist die interne Statusnummer des Dashboards. `msg` und `submsg` kommen aus
der Dashboard-Konfiguration und können daher sprach- oder standortspezifisch
sein.

## Mögliche `source`- und `reason`-Werte

Die Werte dienen der Nachvollziehbarkeit. Externe Anwendungen sollten
unbekannte `reason`-Werte tolerieren.

Aktuell verwendete `source`-Werte:

| `source` | Bedeutung |
| --- | --- |
| `hytrack` | Änderung kommt aus HyTrack, z. B. Aufbereitung, Freigabe oder Gerätefehler. |
| `mqtt` | Änderung kommt aus MQTT, z. B. mioty-/Raumereignis oder externer Location-Befehl. |
| `dashboard` | Änderung wurde durch interne Dashboard-Logik ausgelöst. |
| frei wählbar | Bei `location/set` kann eine externe Anwendung einen eigenen `source`-Wert senden, z. B. `external_app`. |

Aktuell verwendete `reason`-Werte:

| `reason` | Typischer Auslöser |
| --- | --- |
| `plug` | Endoskop wurde in einem Raum gemeldet. |
| `unplug` | Endoskop wurde aus einem Raum entfernt. |
| `unplug_timeout` | Endoskop ist zu lange ohne Reinigung. |
| `contamination` | HyTrack meldet Kontamination. |
| `manual_cleaning_successful` | Manuelle Reinigung wurde in HyTrack bestätigt. |
| `disinfection_running` | ETD-Aufbereitung läuft. |
| `drying_running` | EDC-Trocknung läuft. |
| `reprocessing_complete` | Aufbereitung/Trocknung abgeschlossen, wartet auf HyTrack-Freigabe. |
| `released_available` | HyTrack-Freigabe erfolgt, Endoskop wird verfügbar. |
| `available_timeout` | Verwendbarkeitszeit abgelaufen. |
| `device_error` | Gerätefehler betrifft Endoskop. |
| `device_error_fixed` | Gerätefehler ist behoben. |
| `dashboard_setstatus` | Status wurde über `dashboard/setstatus/<serialno>` gesetzt. |
| `external_location_set` | Location wurde über MQTT-Befehl gesetzt. |

## Location setzen

Eine externe Anwendung kann die im Dashboard angezeigte Location eines
Kinderklinik-Endoskops setzen.

Topic:

```text
dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set
```

Payload:

```json
{
  "location": "Kinderklinik OP 2",
  "source": "external_app",
  "reason": "manual_location_update"
}
```

### Felder

| Feld | Pflicht | Bedeutung |
| --- | --- | --- |
| `location` | ja | Neue Location, die im Dashboard angezeigt werden soll. |
| `source` | nein | Name der externen Anwendung oder Quelle. Default: `mqtt`. |
| `reason` | nein | Fachlicher Grund der Änderung. Default: `external_location_set`. |

### Validierung

Das Dashboard akzeptiert den Befehl nur, wenn:

- die Seriennummer bekannt ist,
- das Endoskop der Gruppe `Kinderklinik` zugeordnet ist,
- `location` ein String ist,
- `location` nach dem Trimmen nicht leer ist,
- `location` nicht länger als 120 Zeichen ist.

Bei erfolgreicher Änderung wird der Zustand mit `state.persist()` gespeichert.
Anschließend wird ein normales Status-Event veröffentlicht, sofern Status-
Publishing aktiviert ist und sich die Location tatsächlich geändert hat.

## Acknowledgement

Jeder erkannte Location-Befehl wird mit einem Acknowledgement beantwortet.

Topic:

```text
dashboard/commands/endoscopes/kinderklinik/<serialno>/location/ack
```

Erfolgreiches Beispiel:

```json
{
  "ok": true,
  "serialno": "1234567",
  "location": "Kinderklinik OP 2",
  "error": null,
  "timestamp": 1783192139,
  "timestamp_iso": "2026-07-04T21:08:59+02:00"
}
```

Fehlerbeispiel:

```json
{
  "ok": false,
  "serialno": "1234567",
  "location": null,
  "error": "not_kinderklinik_endoscope",
  "timestamp": 1783192139,
  "timestamp_iso": "2026-07-04T21:08:59+02:00"
}
```

### Fehlercodes

| Fehlercode | Bedeutung |
| --- | --- |
| `unknown_endoscope` | Die Seriennummer ist dem Dashboard nicht bekannt. |
| `not_kinderklinik_endoscope` | Das Endoskop ist bekannt, gehört aber nicht zur Gruppe `Kinderklinik`. |
| `invalid_location` | Die Location fehlt, ist kein String, leer oder zu lang. |
| `update_failed` | Die Änderung konnte intern nicht durchgeführt werden. |

## Ablauf bei externer Location-Änderung

```text
Externe Anwendung
  -> dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set

Dashboard
  -> prüft Seriennummer
  -> prüft Kinderklinik-Zuordnung
  -> prüft Location
  -> aktualisiert Location
  -> speichert Zustand
  -> veröffentlicht location/ack
  -> veröffentlicht status event
```

Das Acknowledgement bestätigt nur, ob der Befehl verarbeitet wurde. Das
Status-Event enthält den daraus entstandenen fachlichen Zustand.

## Veröffentlichungsverhalten

- Status-Events werden nur für Kinderklinik-Endoskope veröffentlicht.
- Status-Events werden nur veröffentlicht, wenn
  `mqtt_publish_kinderklinik_status` aktiv ist.
- Ein Status-Event wird veröffentlicht, wenn sich Statusnummer oder Location
  ändern.
- Reine Countdown-/Zeitänderungen erzeugen kein eigenes Event.
- Status-Events werden mit kompaktem JSON ohne zusätzliche Leerzeichen
  veröffentlicht.
- Status-Events sollten retained veröffentlicht werden, damit neue Subscriber
  sofort den letzten bekannten Zustand erhalten.
- Befehle und Acknowledgements dürfen nicht retained veröffentlicht werden.
- Wenn der MQTT-Client nicht verbunden ist, wird das Publish verworfen und im
  Log dokumentiert; der Dashboard-Zustand bleibt davon unabhängig.
- Eine erfolgreiche externe Location-Änderung löst zusätzlich ein
  Status-Event aus, wenn sich die Location geändert hat.

## Kompatibilitätsregeln

Für externe Anwendungen gelten folgende Empfehlungen:

- Unbekannte Felder im Payload ignorieren.
- Neue optionale Felder tolerieren.
- Nicht auf die Reihenfolge der JSON-Felder verlassen.
- `msg` und `submsg` nur als Anzeigetexte verwenden, nicht als technische
  Statuslogik.
- Für technische Logik `status.no`, `event`, `source`, `reason` und
  `serialno` verwenden.
- Location-Befehle nie retained senden.

Bestehende stabile Felder sollen nicht umbenannt oder entfernt werden. Neue
optionale Felder dürfen ergänzt werden, ohne die Schnittstelle zu brechen.

## Test mit Mosquitto

Subscription auf Status-Events:

```bash
mosquitto_sub -h localhost -p 1883 \
  -t 'dashboard/events/endoscopes/kinderklinik/+/status' -v
```

Subscription auf Acknowledgements:

```bash
mosquitto_sub -h localhost -p 1883 \
  -t 'dashboard/commands/endoscopes/kinderklinik/+/location/ack' -v
```

Location setzen:

```bash
mosquitto_pub -h localhost -p 1883 \
  -t 'dashboard/commands/endoscopes/kinderklinik/1234567/location/set' \
  -m '{"location":"Kinderklinik OP 2","source":"test","reason":"manual_update"}'
```

Bei Docker Compose mit eingebundenem Mosquitto-Container:

```bash
docker compose -f docker-compose.yml -f docker-compose.mock.yml exec -T mqtt-broker \
  mosquitto_pub -h localhost -p 1883 \
  -t 'dashboard/commands/endoscopes/kinderklinik/1234567/location/set' \
  -m '{"location":"Kinderklinik OP 2","source":"test","reason":"manual_update"}'
```

## Hinweise für externe Entwickler

- Die Seriennummer ist Bestandteil des Topics und zusätzlich im Payload
  enthalten.
- Externe Anwendungen sollten Acknowledgements abonnieren, wenn sie
  Location-Befehle senden.
- Externe Anwendungen sollten Status-Events abonnieren, um den tatsächlichen
  Dashboard-Zustand nach einer Änderung zu sehen.
- Für produktive Umgebungen sollte der Broker die Schreibrechte auf
  `dashboard/commands/endoscopes/kinderklinik/+/location/set` auf berechtigte
  Anwendungen begrenzen.
- Die Topic-Namen sind bewusst fachlich getrennt:
  - `events/...` für vom Dashboard veröffentlichte Ereignisse,
  - `commands/...` für Steuerbefehle an das Dashboard.

## Bezug zur HyTrack-Kinderklinik-Erkennung

Die geplante HyTrack-basierte Erkennung über
`CustomDescription: "Kinderklinik"` soll die manuelle Pflege der Kinderklinik-
Endoskope in der `config.json` ersetzen.

Für diese MQTT-Schnittstelle ändert sich dadurch idealerweise nichts. Die
Schnittstelle verwendet weiterhin die interne Gruppenzuordnung
`Kinderklinik`. Nur die Quelle dieser Zuordnung ändert sich von manueller
Konfiguration zu HyTrack-Daten.
