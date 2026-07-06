# MQTT-Schnittstelle: Kinderklinik-Endoskope

Stand: 2026-07-06

Dieses Dokument beschreibt die MQTT-Erweiterungen für Endoskope der Gruppe
`Kinderklinik`. Es dient als technische Schnittstellenbeschreibung für andere
Entwickler und externe Anwendungen.

Die Erweiterung hat zwei Aufgaben:

1. Das Dashboard veröffentlicht Status- und Location-Änderungen von
   Kinderklinik-Endoskopen per MQTT.
2. Eine externe Anwendung kann die angezeigte Location eines Kinderklinik-
   Endoskops per MQTT ändern.

## Grundprinzip

Ein Endoskop gilt als Kinderklinik-Endoskop, wenn es durch die
Klassifizierungslogik der Gruppe `Kinderklinik` zugeordnet wird.

Aktuell kann diese Zuordnung noch aus der Konfiguration kommen. Zukünftig soll
sie aus HyTrack `display/endoscopes` über das Feld
`CustomDescription: "Kinderklinik"` abgeleitet werden. Die MQTT-Schnittstelle
soll davon unabhängig bleiben: Entscheidend ist nur, dass das Endoskop intern
der Gruppe `Kinderklinik` zugeordnet ist.

## Konfiguration

Vorgesehene Konfigurationswerte:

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
| `mqtt_publish_kinderklinik_status` | Aktiviert oder deaktiviert das Veröffentlichen der Kinderklinik-Statusmeldungen. |
| `mqtt_publish_kinderklinik_topic` | Basis-Topic für vom Dashboard veröffentlichte Statusmeldungen. |
| `mqtt_publish_kinderklinik_qos` | QoS für Status-Events und Acknowledgements. Empfohlen: `1`. |
| `mqtt_publish_kinderklinik_retain` | Ob der letzte Status retained veröffentlicht wird. Empfohlen: `true`. |
| `mqtt_command_kinderklinik_topic` | Basis-Topic für Befehle an das Dashboard. |

## Topic-Übersicht

| Richtung | Topic | Retain | Bedeutung |
| --- | --- | --- | --- |
| Dashboard → extern | `dashboard/events/endoscopes/kinderklinik/<serialno>/status` | ja, konfigurierbar | Status- oder Location-Änderung eines Kinderklinik-Endoskops |
| extern → Dashboard | `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set` | nein | Externe Anwendung setzt die angezeigte Location |
| Dashboard → extern | `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/ack` | nein | Bestätigung oder Fehlermeldung zum Location-Befehl |

Empfohlene Subscriptions für externe Anwendungen:

```text
dashboard/events/endoscopes/kinderklinik/+/status
dashboard/commands/endoscopes/kinderklinik/+/location/ack
```

## Status-Event

Das Dashboard veröffentlicht ein Status-Event, wenn sich bei einem
Kinderklinik-Endoskop der Status oder die Location ändert.

Topic:

```text
dashboard/events/endoscopes/kinderklinik/<serialno>/status
```

Beispiel:

```json
{
  "event": "status_changed",
  "source": "hytrack",
  "reason": "release_successful",
  "serialno": "1234567",
  "hytrack_id": 1001,
  "type": "GIF-HQ190",
  "name": "567",
  "group": "Kinderklinik",
  "location": "Kinderklinik OP 2",
  "previous_location": "ETD 1",
  "status": {
    "no": 1,
    "msg": "Available",
    "submsg": "Last reprocessed:"
  },
  "previous_status": {
    "no": 11,
    "msg": "Waiting for release",
    "submsg": "Waiting since:"
  },
  "timestamp": 1783192139,
  "timestamp_iso": "2026-07-04T21:08:59+02:00",
  "timestamp_expected_end": 1783192085,
  "timestamp_last_reprocessing": 1783192085,
  "wait_for_release_overdue": false
}
```

### Felder

| Feld | Typ | Bedeutung |
| --- | --- | --- |
| `event` | string | Ereignistyp. Aktuell `status_changed`. |
| `source` | string | Auslöser der Änderung, z. B. `hytrack`, `mqtt`, `mioty`, `test`. |
| `reason` | string | Fachlicher Grund der Änderung, z. B. `release_successful`, `manual_update`, `external_location_set`. |
| `serialno` | string | Seriennummer des Endoskops. |
| `hytrack_id` | number/null | HyTrack-ID, falls bekannt. |
| `type` | string | Endoskoptyp. |
| `name` | string | Anzeigename des Endoskops. |
| `group` | string | Für diese Schnittstelle immer `Kinderklinik`. |
| `location` | string | Aktuelle Location im Dashboard. |
| `previous_location` | string | Location vor der Änderung. |
| `status` | object | Aktueller Dashboard-Status. |
| `previous_status` | object | Dashboard-Status vor der Änderung. |
| `timestamp` | number | Unix-Zeitpunkt der Änderung. |
| `timestamp_iso` | string | ISO-Zeitpunkt der Änderung. |
| `timestamp_expected_end` | number/null | Erwartetes Ende eines laufenden Prozesses, falls vorhanden. |
| `timestamp_last_reprocessing` | number/null | Zeitpunkt der letzten Aufbereitung, falls vorhanden. |
| `wait_for_release_overdue` | boolean | `true`, wenn der Status `Waiting for release` länger als konfiguriert besteht. |

### Statusobjekt

Das Feld `status` und `previous_status` haben dieselbe Struktur:

```json
{
  "no": 11,
  "msg": "Waiting for release",
  "submsg": "Waiting since:"
}
```

`no` ist die interne Statusnummer des Dashboards. `msg` und `submsg` sind die
zugehörigen Anzeigetexte aus der Dashboard-Konfiguration.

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

Bei erfolgreicher Änderung wird der Zustand gespeichert und anschließend ein
normales Status-Event veröffentlicht.

## Acknowledgement

Jeder Location-Befehl wird mit einem Acknowledgement beantwortet.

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

## Veröffentlichungsverhalten

- Status-Events werden nur für Kinderklinik-Endoskope veröffentlicht.
- Ein Status-Event wird veröffentlicht, wenn sich Statusnummer oder Location
  ändern.
- Reine Countdown-/Zeitänderungen erzeugen kein eigenes Event.
- Status-Events sollten retained veröffentlicht werden, damit neue Subscriber
  sofort den letzten bekannten Zustand erhalten.
- Befehle und Acknowledgements dürfen nicht retained veröffentlicht werden.
- Eine erfolgreiche externe Location-Änderung löst zusätzlich ein
  Status-Event aus.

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

Bei Docker Compose mit dem eingebundenen Mosquitto-Container kann der Befehl
auch im Broker-Container ausgeführt werden:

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
- Externe Anwendungen sollten keine retained Messages für
  `location/set` senden.
- Für produktive Umgebungen sollte der Broker die Schreibrechte auf
  `dashboard/commands/endoscopes/kinderklinik/+/location/set` auf die
  berechtigte externe Anwendung begrenzen.
- Die Topic-Namen sind bewusst fachlich getrennt:
  - `events/...` für vom Dashboard veröffentlichte Ereignisse,
  - `commands/...` für Steuerbefehle an das Dashboard.

## Bezug zur HyTrack-Kinderklinik-Erkennung

Die zukünftige HyTrack-basierte Erkennung über
`CustomDescription: "Kinderklinik"` soll die manuelle Pflege der Kinderklinik-
Endoskope in der `config.json` ersetzen.

Für diese MQTT-Schnittstelle ändert sich dadurch idealerweise nichts. Die
Schnittstelle verwendet weiterhin die interne Gruppenzuordnung
`Kinderklinik`. Nur die Quelle dieser Zuordnung ändert sich von manueller
Konfiguration zu HyTrack-Daten.
