# Planung: Robuster MQTT-Betrieb

Stand: 2026-06-23

## Ausgangslage

`obs_mqtt.check_connection()` fängt Verbindungsfehler grundsätzlich ab und
liefert normalerweise `False` zurück. Es gibt keine Endlosschleife wie bei der
früheren HyTrack-Initialisierung. Dennoch kann `client.connect()` synchron bis
zum Netzwerk- oder DNS-Timeout blockieren und einige Fehlerpfade sind noch
nicht vollständig abgesichert.

## Geplante Änderungen

1. [x] `check_connection()` darf unter keinen Umständen eine Ausnahme an den
   Gunicorn-Worker weitergeben.
2. [x] `loop_stop()` und `disconnect()` im Fehlerfall einzeln mit `try/except`
   absichern.
3. [ ] Einen konfigurierbaren MQTT-Verbindungs-Timeout ergänzen.
4. [x] Wiederholte fehlgeschlagene Verbindungsversuche und Logmeldungen mit einem
   Retry-Backoff drosseln.
5. [ ] Prüfen, ob `connect_async()` mit `loop_start()` den synchronen Startaufruf
   ersetzen kann.
6. [x] Aktuellen Verbindungszustand und den Zeitpunkt der letzten erfolgreichen
   Verbindung als Laufzeitwerte führen.
7. [x] Den Formatierungsfehler in `mqtt_on_connect()` korrigieren:

   ```python
   logger.loggeneral.error(f"Failed to connect to MQTT ({reason_code})")
   ```

## Umgesetzt auf Branch `feature/mqtt-resilience`

- `mqtt_on_connect()` loggt den Reason-Code korrekt.
- `mqtt_on_disconnect()` dokumentiert unerwartete Trennungen.
- `check_connection()` ist außen vollständig abgesichert und gibt bei Fehlern
  `False` zurück.
- `loop_stop()` und `disconnect()` laufen über abgesicherte Hilfsfunktionen.
- Nach fehlgeschlagenem Verbindungsversuch wird der Client verworfen und beim
  nächsten zulässigen Versuch neu erstellt.
- Wiederholte Verbindungsversuche werden über
  `mqtt_connect_retry_seconds` gedrosselt.
- Wiederholte identische Fehlerlogs werden über `mqtt_error_log_seconds`
  gedrosselt.

Neue Konfigurationswerte:

```json
"mqtt_connect_retry_seconds": 30,
"mqtt_error_log_seconds": 300
```

## Erweiterung: Kinderklinik Status-/Location-MQTT

Ebenfalls umgesetzt:

- Gemeinsame Klassifizierung in `backend/classification.py`, damit Dashboard
  und MQTT-Publishing dieselbe Gruppenzuordnung verwenden.
- Neues Modul `backend/mqtt_status.py` für ausgehende Kinderklinik-Status-
  Events und Location-Acks.
- Status- und Location-Änderungen von Kinderklinik-Endoskopen werden retained
  auf `dashboard/events/endoscopes/kinderklinik/<serialno>/status`
  veröffentlicht.
- Externe Applikationen können über
  `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/set` die
  Location setzen.
- Das Dashboard beantwortet Location-Commands über
  `dashboard/commands/endoscopes/kinderklinik/<serialno>/location/ack`.
- Commands werden validiert: bekannte Seriennummer, Gruppe `Kinderklinik`,
  nicht leere Location mit maximal 120 Zeichen.
- Akzeptierte Location-Änderungen werden persistiert.
- In der Mock-Umgebung ist Endoskop `1001` mit Seriennummer `1234567` als
  Kinderklinik-Testendoskop eingerichtet.

## Erwartetes Verhalten nach Umsetzung

- Der Container startet auch ohne erreichbaren MQTT-Broker sofort.
- MQTT verbindet sich im Hintergrund, sobald der Broker wieder verfügbar ist.
- Der Dashboard-Betrieb und HyTrack-Aktualisierungen bleiben unabhängig davon
  verfügbar.
- Fehler werden klar, aber nicht bei jedem Scheduler-Durchlauf vollständig
  wiederholt geloggt.

## Testfälle

1. Broker beim Start nicht erreichbar.
2. Broker fällt während des Betriebs aus.
3. Broker wird später wieder erreichbar.
4. DNS-Fehler und falscher Port.
5. Nicht erreichbarer Broker darf keinen Gunicorn-Workerabbruch verursachen.
