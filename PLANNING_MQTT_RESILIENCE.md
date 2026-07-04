# Planung: Robuster MQTT-Betrieb

Stand: 2026-06-23

## Ausgangslage

`obs_mqtt.check_connection()` fängt Verbindungsfehler grundsätzlich ab und
liefert normalerweise `False` zurück. Es gibt keine Endlosschleife wie bei der
früheren HyTrack-Initialisierung. Dennoch kann `client.connect()` synchron bis
zum Netzwerk- oder DNS-Timeout blockieren und einige Fehlerpfade sind noch
nicht vollständig abgesichert.

## Geplante Änderungen

1. `check_connection()` darf unter keinen Umständen eine Ausnahme an den
   Gunicorn-Worker weitergeben.
2. `loop_stop()` und `disconnect()` im Fehlerfall einzeln mit `try/except`
   absichern.
3. Einen konfigurierbaren MQTT-Verbindungs-Timeout ergänzen.
4. Wiederholte fehlgeschlagene Verbindungsversuche und Logmeldungen mit einem
   Retry-Backoff drosseln.
5. Prüfen, ob `connect_async()` mit `loop_start()` den synchronen Startaufruf
   ersetzen kann.
6. Aktuellen Verbindungszustand und den Zeitpunkt der letzten erfolgreichen
   Verbindung als Laufzeitwerte führen.
7. Den Formatierungsfehler in `mqtt_on_connect()` korrigieren:

   ```python
   logger.loggeneral.error(f"Failed to connect to MQTT ({reason_code})")
   ```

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
