# Änderungen am SANA Endoskop-Dashboard

Diese Dokumentation fasst die im Projekt umgesetzten Änderungen, die aktuelle
Konfiguration und relevante Betriebshinweise zusammen.

## Aufbereitungs- und Freigabeablauf

Ein Endoskop wird nach ETD- oder EDC-Aufbereitung nicht mehr allein durch das
Aufbereitungsende automatisch `STATUS_AVAILABLE`.

1. Das Ende der Aufbereitung setzt `STATUS_WAIT_FOR_RELEASE` (Status 11).
2. Erst die durch einen Benutzer in HyTrack bestätigte Freigabe
   (`IsReleased IsSuccessful`) setzt den Status auf `STATUS_AVAILABLE`.
3. Das Ausladen aus dem EDC führt nicht mehr direkt zu `STATUS_AVAILABLE`.

Die HyTrack-Freigabe ist die führende fachliche Information für
`STATUS_AVAILABLE`. Die Benutzerfreigabe gilt als verbindliche Entscheidung,
dass das Endoskop wieder verwendbar ist. Deshalb setzt eine explizite
HyTrack-Freigabe das Endoskop auch dann auf `STATUS_AVAILABLE`, wenn vorherige
ETD- oder EDC-Stationen nicht vollständig oder nicht in der erwarteten
Reihenfolge als erfolgreich gemeldet wurden.

Eine Freigabe, die HyTrack zusammen mit dem Abschluss meldet, wird verarbeitet
und setzt das Endoskop auf `STATUS_AVAILABLE`.

`IsComplete` allein wird nicht als Freigabe interpretiert. Eine Freigabe wird
nur verarbeitet, wenn HyTrack explizit `IsReleased` mit `IsSuccessful` in
`Progress` meldet. Damit bleibt ein abgeschlossenes Reprocessing ohne
Benutzerfreigabe im Status `STATUS_WAIT_FOR_RELEASE`; eine Benutzerfreigabe in
HyTrack hebt diesen Wartezustand verbindlich auf.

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

### HyTrack-Kontaminationsmeldung

Die Kontaminationsmeldung an HyTrack verwendet ein aktualisiertes JSON-Payload
für `v1.6/management/endoscopes/<ID>/contamination`.

- `StartedAt` und `EndedAt` werden beim Funktionsaufruf mit dem aktuellen
  Zeitstempel gesetzt.
- `DocumentedBy` wird aus dem konfigurierten HyTrack-REST-Benutzer
  (`hytrack_user`) gesetzt.
- `Commenttext` enthält bei MQTT-Unplug-Ereignissen den Raum, der die
  Kontaminationsmeldung ausgelöst hat.
- Zusätzlich werden die externen Referenzfelder aus der getesteten HyTrack-
  Payload-Struktur mitgesendet.

Für einen Hotfix in einem bestehenden Container müssen sowohl
`hytrack_rest_client.py` als auch `events.py` übernommen werden, wenn der Raum
im `Commenttext` erscheinen soll. Wird nur `hytrack_rest_client.py` ersetzt,
bleibt der Fallback-Kommentar `via MQTT` erhalten.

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
