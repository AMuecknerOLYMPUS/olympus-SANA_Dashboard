# HyTrack REST Mock

Dieser Container stellt eine kleine lokale HyTrack-kompatible REST-API bereit,
damit das Dashboard auch ohne echte HyTrack-Gegenstelle gestartet und getestet
werden kann.

## Start mit Dashboard

Aus dem Projektverzeichnis:

```bash
docker compose -f docker-compose.yml -f docker-compose.mock.yml up --build
```

Das Dashboard ist danach unter Port `5001` erreichbar. Der Mock läuft auf Port
`5000`. Zusätzlich läuft in der Mock-Umgebung ein Mosquitto-Broker auf Port
`1883`.

Die Mock-Konfiguration des Dashboards liegt in:

```text
backend/config.mock.json
```

Dort ist die HyTrack-URL auf den Compose-Service gesetzt:

```json
"hytrack_base_uri": "http://hytrack-mock:5000/ifx/"
```

Für MQTT nutzt die Mock-Konfiguration den Compose-Service:

```json
"mqtt_ip": "mqtt-broker"
```

Der Broker ist vom Host aus unter `localhost:1883` erreichbar.

## Aktuelle Mock-Endpunkte

```text
POST /ifx/v1.3/security/tokens
GET  /ifx/v1.3/display/serverTime
GET  /ifx/v1.3/display/endoscopes
GET  /ifx/v1.3/display/reprocessingdevices
GET  /ifx/v1.3/display/reprocessingdevices/<id>/status
GET  /ifx/v1.2/display/endoscopes/<id>/status
POST /ifx/v1.2/management/endoscopes/<id>/contamination
```

## Szenarien

Das Start-Szenario kann über die Environment-Variable
`HYTRACK_MOCK_SCENARIO` gesetzt werden. Aktuell verfügbar:

- `idle`: Geräte leer, Endoskope ohne aktive HyTrack-Station
- `cleaning`: Kinderklinik-Endoskop `1001` / `1234567` läuft in der Mock-ETD
- `long_etd`: Kinderklinik-Endoskop `1001` / `1234567` läuft in einem langen ETD-Programm
- `error`: Mock-ETD meldet Fehler
- `wait_for_release`: Trocknung/Aufbereitung für Kinderklinik-Endoskop `1001` / `1234567` ist abgeschlossen, aber HyTrack meldet keine Freigabe
- `released`: Kinderklinik-Endoskop `1001` / `1234567` meldet HyTrack-Freigabe

Beispiel:

```bash
HYTRACK_MOCK_SCENARIO=cleaning docker compose -f docker-compose.yml -f docker-compose.mock.yml up --build
```

Nach dem Start kann das Szenario ohne Container-Neustart per HTTP geändert
werden.

Aktuelles Szenario anzeigen:

```bash
curl http://localhost:5000/mock/scenario
```

Szenario per URL setzen:

```bash
curl -X POST http://localhost:5000/mock/scenario/cleaning
```

Szenario per JSON setzen:

```bash
curl -X POST http://localhost:5000/mock/scenario \
  -H "Content-Type: application/json" \
  -d '{"scenario":"long_etd"}'
```

Vom Entwicklungsrechner aus kann statt `localhost` die IP des Docker-Hosts
verwendet werden, z. B.:

```bash
curl -X POST http://192.168.200.54:5000/mock/scenario/error
```

Das Dashboard fragt HyTrack periodisch ab. Je nach `refresh_hytrack_seconds`
in `backend/config.mock.json` kann es einige Sekunden dauern, bis die Änderung
im Dashboard sichtbar wird.

Für das Szenario `wait_for_release` ist die Warnschwelle in
`backend/config.mock.json` bewusst auf 30 Sekunden gesetzt:

```json
"wait_for_release_warning_seconds": 30
```

Damit kann die Dashboard-Warnung für eine vergessene Freigabe schnell geprüft
werden. In der normalen `backend/config.json` bleibt der produktive Standard
bei 15 Minuten.

Wenn das Endoskop aus einem vorherigen Test bereits als freigegeben gespeichert
wurde, kann der persistierte Dashboard-Zustand den Test verfälschen. Für einen
sauberen Testlauf den Stack einmal neu erzeugen:

```bash
docker compose -f docker-compose.yml -f docker-compose.mock.yml down
docker compose -f docker-compose.yml -f docker-compose.mock.yml up --build
```

Danach:

```bash
curl -X POST http://localhost:5000/mock/scenario/wait_for_release
```

Nach dem nächsten HyTrack-Refresh sollte Endoskop `1001` im Status
`Warten auf Freigabe` stehen. Nach weiteren 30 Sekunden sollte die
Überfällig-Warnung sichtbar werden.

## MQTT-Tests mit Kinderklinik-Endoskop

Das Mock-Endoskop `1001` hat die Seriennummer `1234567` und wird dadurch von
der Default-Klassifizierung der Gruppe `Kinderklinik` zugeordnet.

Statusevents abonnieren:

```bash
mosquitto_sub -h localhost -p 1883 -t 'dashboard/events/endoscopes/kinderklinik/+/status' -v
```

Szenario auslösen:

```bash
curl -X POST http://localhost:5000/mock/scenario/cleaning
```

Location per MQTT setzen:

```bash
mosquitto_pub -h localhost -p 1883 \
  -t 'dashboard/commands/endoscopes/kinderklinik/1234567/location/set' \
  -m '{"location":"Kinderklinik OP 2","source":"test","reason":"manual_update"}'
```

Ack abonnieren:

```bash
mosquitto_sub -h localhost -p 1883 -t 'dashboard/commands/endoscopes/kinderklinik/+/location/ack' -v
```

## Vorbereitung für spätere echte Fixtures

Der Mock sucht optional nach JSON-Dateien im Verzeichnis:

```text
mock_hytrack/fixtures/
```

Wenn dort eine passende Datei liegt, wird sie statt der generierten Antwort
verwendet. Beispiele:

```text
v1.3_display_endoscopes.json
v1.3_display_reprocessingdevices.json
v1.3_display_reprocessingdevices_2001_status.json
v1.2_display_endoscopes_1001_status.json
```

Damit können später anonymisierte echte HyTrack-Antworten als Replay-Fixtures
ergänzt werden.
