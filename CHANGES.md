# Änderungen am SANA Endoskop-Dashboard

Diese Dokumentation fasst die im Projekt umgesetzten Änderungen, die aktuelle
Konfiguration und relevante Betriebshinweise zusammen.

## Aufbereitungs- und Freigabeablauf

Ein Endoskop wird nach ETD- oder EDC-Aufbereitung nicht mehr automatisch
`STATUS_AVAILABLE`.

1. Das Ende der Aufbereitung setzt `STATUS_WAIT_FOR_RELEASE` (Status 11).
2. Erst die durch einen Benutzer in HyTrack bestätigte Freigabe
   (`IsReleased IsSuccessful`) setzt den Status auf `STATUS_AVAILABLE`.
3. Das Ausladen aus dem EDC führt nicht mehr direkt zu `STATUS_AVAILABLE`.

Eine Freigabe, die HyTrack zusammen mit dem Abschluss meldet, wird vorgemerkt
und nach dem Abschluss verarbeitet.

`IsComplete` allein wird nicht als Freigabe interpretiert. Eine Freigabe wird
nur verarbeitet, wenn HyTrack explizit `IsReleased` mit `IsSuccessful` in
`Progress` meldet. Damit bleibt ein abgeschlossenes Reprocessing ohne
Benutzerfreigabe im Status `STATUS_WAIT_FOR_RELEASE`.

### Lange ETD-Programme

Liegt das erwartete Ende eines ETD-Programms mehr als
`etd_drying_program_seconds` in der Zukunft, gilt die Trocknung als im ETD
enthalten. Ein separates EDC ist dann nicht erforderlich. Nach der HyTrack-
Freigabe wird die volle `available_seconds`-Verfügbarkeitszeit gesetzt.

### Warnung bei ausstehender Freigabe

Beim Aufbereitungsende wird `timestamp_wait_for_release` gespeichert.
Überschreitet die Wartezeit `wait_for_release_warning_seconds`, liefert
`/sana/dashboard` für dieses Endoskop `wait_for_release_overdue: true`.
Das Dashboard stellt Status und Standort rot mit Warnsymbol dar und zeigt die
Wartezeit unter „Warten seit:“ an.

## Datenerfassung und Persistenz

### HyTrack-Start bei Verbindungsfehlern

Der Gunicorn-Worker startet auch dann, wenn HyTrack beim Containerstart nicht
erreichbar ist. Zuerst wird `savestate.json` geladen. Der Inventarabgleich
findet nur statt, wenn HyTrack eine vollständige Antwort liefert; bei einem
Fehler bleibt der gespeicherte Dashboard-Zustand unverändert.

Die blockierende HyTrack-Endlosschleife beim Start wurde entfernt. Der
Hintergrund-Scheduler versucht die Aktualisierung später erneut. Fehler bei
Token, HTTP-Antwort, JSON oder Statusabfrage werden kontrolliert geloggt und
beenden den Worker nicht.

### MQTT

Änderungen durch mioty-An-/Abstecken sowie
`dashboard/setstatus/<Seriennummer>` werden direkt in
`logger/savestate.json` gespeichert. Konfigurations- und Heartbeat-Nachrichten
schreiben keinen Endoskopzustand.

Die MQTT-Verbindung ist robuster gegen nicht erreichbare Broker:

- `check_connection()` gibt bei Fehlern kontrolliert `False` zurück und lässt
  keine MQTT-Ausnahme bis zum Gunicorn-Worker durch.
- `loop_stop()` und `disconnect()` sind in Fehler- und Reconnect-Pfaden einzeln
  abgesichert.
- Wiederholte Verbindungsversuche werden über
  `mqtt_connect_retry_seconds` gedrosselt.
- Wiederholte identische MQTT-Fehlerlogs werden über
  `mqtt_error_log_seconds` gedrosselt.
- Der MQTT-Connect-Callback loggt den Reason-Code korrekt.

### MQTT-Statusevents und Commands für Kinderklinik

Status- und Location-Änderungen von Endoskopen der Gruppe `Kinderklinik`
werden per MQTT veröffentlicht. Die Gruppenzuordnung nutzt dieselbe
Klassifizierung wie das Dashboard.

Default-Topic:

```text
dashboard/events/endoscopes/kinderklinik/<serialno>/status
```

Die Nachricht wird als JSON veröffentlicht, mit QoS 1 und retained. Sie
enthält u. a. Seriennummer, HyTrack-ID, Typ, aktuelle und vorherige
Statusnummer, Statusmeldung, aktuelle und vorherige Location, Zeitstempel,
Expected-End und `wait_for_release_overdue`.

Es wird nur bei echten Statusnummer- oder Location-Änderungen veröffentlicht,
nicht bei jedem Countdown-Refresh.

Externe Applikationen können die Location eines Kinderklinik-Endoskops setzen.
Das Dashboard abonniert:

```text
dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set
```

Payload:

```json
{
  "location": "Kinderklinik OP 2",
  "source": "kinderklinik-dashboard",
  "reason": "manual_update"
}
```

Das Command wird nur akzeptiert, wenn die Seriennummer bekannt ist, das
Endoskop als `Kinderklinik` klassifiziert ist und `location` ein nicht leerer
String mit maximal 120 Zeichen ist. Nach erfolgreicher Änderung wird der
Zustand persistiert und ein Statusevent veröffentlicht.

Zusätzlich wird ein nicht-retained Ack gesendet:

```text
dashboard/commands/endoscopes/kinderklinik/<serialno>/location/ack
```

Fehler enthalten `ok: false` und einen Fehlercode, z. B.
`unknown_endoscope`, `not_kinderklinik_endoscope` oder `invalid_location`.

### HyTrack-Inventar

Die Liste aktivierter Endoskope wird beim Start und regelmäßig aktualisiert.
Neue Endoskope werden ergänzt, bestehende behalten ihren Status und nicht mehr
als aktiv gelieferte Endoskope werden aus dem Laufzeitstatus entfernt.

Meldet eine ETD oder EDC eine unbekannte Endoskop-ID, wird die Inventarabfrage
zusätzlich ausgelöst. Wiederholte Auslösungen werden per Cooldown begrenzt.

### Scheduler

Der Scheduler startet beim Import von `collect_data.py`, da Gunicorn das Modul
importiert und nicht als `__main__` ausführt. Er führt zwei getrennte Jobs aus:

- HyTrack-Statusaktualisierung
- Aktualisierung des HyTrack-Endoskopinventars

Änderungen der Intervallwerte über `PUT /sana/config` werden auf die
existierenden Jobs angewendet; ein zweiter Scheduler wird nicht erzeugt.

## Dashboard-Seitenwechsel

Die angezeigte Seite wird zeitbasiert aus der HyTrack-Zeit berechnet, nicht bei
jeder HTTP-Anfrage weitergeschaltet. Dadurch sehen alle Browser im gleichen
Zeitfenster dieselbe Seite. Eine leere Seitenkonfiguration beantwortet
`/sana/dashboard` mit HTTP 500 und einer klaren Fehlermeldung.

Als bewährte Seitenstandzeit ist `page_switch_seconds` auf 20 Sekunden
gesetzt. Das vom Backend an das Frontend gelieferte `refresh_seconds` wird
zusätzlich gegen diese Seitenstandzeit abgesichert: Ist
`refresh_display_seconds` zu groß, wird für das Browser-Polling automatisch
ein kürzeres Intervall verwendet. Bei 20 Sekunden Seitenwechsel ergibt sich so
ein Polling von maximal 5 Sekunden. Dadurch kann der Browser den Seitenwechsel
nicht mehr dauerhaft verpassen, auch wenn eine alte oder ungünstige
Konfiguration gemountet wird.

## Konfiguration

| Schlüssel | Standard | Bedeutung |
| --- | ---: | --- |
| `refresh_display_seconds` | 5 | Abrufintervall des Frontends, wird bei Bedarf automatisch begrenzt |
| `page_switch_seconds` | 20 | Zeitbasierter Wechsel der Dashboard-Seite |
| `refresh_hytrack_seconds` | 60 | HyTrack-Statusaktualisierung |
| `refresh_endoscopes_seconds` | 3600 | Aktualisierung aktivierter Endoskope |
| `refresh_unknown_endoscope_seconds` | 300 | Cooldown bei unbekannter Maschinenladung |
| `mqtt_connect_retry_seconds` | 30 | Mindestabstand zwischen MQTT-Verbindungsversuchen |
| `mqtt_error_log_seconds` | 300 | Mindestabstand für identische MQTT-Fehlerlogs |
| `mqtt_publish_kinderklinik_status` | true | Status-/Location-Events für Kinderklinik publishen |
| `mqtt_publish_kinderklinik_topic` | dashboard/events/endoscopes/kinderklinik | Basis-Topic für Statusevents |
| `mqtt_publish_kinderklinik_qos` | 1 | QoS für Statusevents und Acks |
| `mqtt_publish_kinderklinik_retain` | true | Letzten Status retained veröffentlichen |
| `mqtt_command_kinderklinik_topic` | dashboard/commands/endoscopes/kinderklinik | Basis-Topic für Kinderklinik-Commands |
| `etd_drying_program_seconds` | 7200 | Schwelle für im ETD enthaltene Trocknung |
| `wait_for_release_warning_seconds` | 900 | Warnschwelle für ausstehende Freigabe |
| `available_seconds` | 345600 | Maximale Verfügbarkeitszeit |

Die Einstellungen stehen in `backend/config.json`; Standards und Typprüfung
stehen in `backend/config.py`. Ganzzahlige Werte können per `PUT /sana/config`
aktualisiert werden.

## Entwicklung und Betrieb

### HyTrack REST Mock

Für Entwicklungsumgebungen ohne echte HyTrack-Gegenstelle gibt es einen
separaten Mock-Container unter `mock_hytrack/`. Er stellt die vom Dashboard
benötigten HyTrack-Endpunkte bereit: Token, Serverzeit, Endoskopliste,
Reinigungsgeräte, Gerätestatus, Endoskopstatus und Kontaminationsmeldung.

Gestartet wird das Dashboard mit Mock über ein Compose-Overlay:

```bash
docker compose -f docker-compose.yml -f docker-compose.mock.yml up --build
```

Dabei wird `backend/config.mock.json` nach `/app/config.json` gemountet. Diese
Konfiguration setzt `hytrack_base_uri` auf den Compose-Service
`http://hytrack-mock:5000/ifx/`.

Der Mock unterstützt einfache Szenarien wie `idle`, `cleaning`, `long_etd`,
`error`, `wait_for_release` und `released`. Das Start-Szenario kann über
`HYTRACK_MOCK_SCENARIO` gesetzt werden. Zusätzlich kann das Szenario im
laufenden Container ohne Neustart per HTTP geändert werden:

```bash
curl http://localhost:5000/mock/scenario
curl -X POST http://localhost:5000/mock/scenario/cleaning
curl -X POST http://localhost:5000/mock/scenario \
  -H "Content-Type: application/json" \
  -d '{"scenario":"long_etd"}'
```

Später können echte, anonymisierte HyTrack-Antworten als JSON-Fixtures unter
`mock_hytrack/fixtures/` ergänzt werden.

Das Szenario `wait_for_release` simuliert eine abgeschlossene
Trocknung/Aufbereitung ohne HyTrack-Freigabe. In `backend/config.mock.json` ist
`wait_for_release_warning_seconds` auf 30 Sekunden gesetzt, damit die Warnung
im Dashboard schnell sichtbar wird.

### MQTT-Broker für die Mock-Umgebung

Das Compose-Overlay `docker-compose.mock.yml` startet zusätzlich einen
Mosquitto-Broker:

```text
mqtt-broker:1883
```

`backend/config.mock.json` verwendet diesen Servicenamen als `mqtt_ip`. Damit
kann die Entwicklungsumgebung ohne externen MQTT-Broker betrieben werden. Der
Broker ist für Tests zusätzlich auf dem Host-Port `1883` erreichbar.

Test:

```bash
mosquitto_sub -h localhost -p 1883 -t 'dashboard/#' -v
mosquitto_pub -h localhost -p 1883 -t 'dashboard/heartbeat' -m '{"ts":0}'
```

Kinderklinik-Statusevents testen:

```bash
mosquitto_sub -h localhost -p 1883 -t 'dashboard/events/endoscopes/kinderklinik/+/status' -v
curl -X POST http://localhost:5000/mock/scenario/cleaning
```

Location-Command testen:

```bash
mosquitto_sub -h localhost -p 1883 -t 'dashboard/commands/endoscopes/kinderklinik/+/location/ack' -v
mosquitto_pub -h localhost -p 1883 \
  -t 'dashboard/commands/endoscopes/kinderklinik/1234567/location/set' \
  -m '{"location":"Kinderklinik OP 2","source":"test","reason":"manual_update"}'
```

### Python und Pylance

Die Python-Pakete müssen für Pylance lokal installiert sein; Docker-Pakete
sind nicht automatisch im Editor verfügbar. Python 3.14 ist für Pylance
verwendbar, Python 3.12 entspricht der Container-Laufzeit und ist für lokale
Tests vorzuziehen.

Für lokale Imports wie `import config` kann VS Code diese Einstellung erhalten:

```json
{
  "python.analysis.extraPaths": ["${workspaceFolder}/backend"]
}
```

### Logger

`backend/logger.py` lädt `logger.yaml` relativ zu seiner eigenen Datei. Damit
funktioniert der Start aus dem Projekt-Root ebenso wie aus `backend` und im
Container.

### Frontend-Build

Nach Änderungen im Verzeichnis `frontend/` muss das Build nach
`backend/htmlBuild/` übernommen werden:

```bash
cd frontend
npm run build
cd ..
cp -a frontend/build/. backend/htmlBuild/
```

Falls Dateien in `backend/htmlBuild/static` einem anderen Nutzer gehören:

```bash
sudo chown -R iobroker:iobroker backend/htmlBuild
```

### Container-Build

Das Image wird direkt gebaut mit:

```bash
docker build -t sana-dashboard:latest -f dockerfile .
```

`docker compose build` ist derzeit nicht verwendbar: In
`docker-compose.yml` steht `image` innerhalb von `build`. Compose erwartet
`image` auf Ebene des Service.
