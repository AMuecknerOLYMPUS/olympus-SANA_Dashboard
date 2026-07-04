# Planung: Robuster Betrieb bei HyTrack-Ausfall

Stand: 2026-06-23

## Ziel

Der Gunicorn-Worker startet auch ohne erreichbares HyTrack. Das Dashboard zeigt
den zuletzt gespeicherten Zustand; nach Wiederherstellung der Verbindung werden
Inventar und Status automatisch aktualisiert.

## Bereits umgesetzt: Quick Fix

Der Start lädt nun zuerst den gespeicherten Zustand. Ist HyTrack beim Start
nicht erreichbar, beendet die Initialisierung nach einem einzelnen Versuch
kontrolliert und Gunicorn startet weiter. Ein Inventarabgleich erfolgt nur bei
einer erfolgreichen HyTrack-Antwort. Der reguläre Status-Refresh gibt bei
Fehlern `None` zurück; `collect_data.py` behält dann den aktuellen Zustand und
führt keine Persistenz aus.

Dies ist noch keine vollständige Offline-/Wiederherstellungslogik: Backoff,
Dashboard-Statusanzeige und Health-Endpunkte bleiben Teil des folgenden
Umbaus.

## Kernentscheidung

Die HyTrack-Abfrage wird vom Modulimport entkoppelt. Insbesondere darf
`state.init(obs_hytrack.init())` nicht mehr beim Gunicorn-Workerstart in einer
Endlosschleife auf HyTrack warten.

## Geplanter Umbau

1. `state.py` in getrennte Schritte aufteilen:
   - Persistierten Zustand laden, ohne Einträge zu entfernen.
   - Inventar erst nach erfolgreicher vollständiger HyTrack-Abfrage abgleichen.
2. `hytrack_rest_client.py` mit klaren Fehlerklassen für Netzwerk, HTTP,
   Authentifizierung und ungültige API-Antworten versehen.
3. `obs_hytrack.py` um aktuellen Verbindungsstatus, Fehlerzähler und
   zeitlich begrenzte Wiederholungsversuche erweitern.
4. Die blockierende Endlosschleife aus `obs_hytrack.init()` entfernen.
5. Scheduler so anpassen, dass er zuerst ein Inventar sicherstellt und danach
   Einzelstatus abfragt.
6. Exponentiellen Retry-Backoff einführen: 15 s, 30 s, 60 s, maximal 300 s.
7. Dashboard-Antwort um den aktuellen HyTrack-Verbindungsstatus ergänzen.
8. Frontend im Offline-Fall mit „HyTrack nicht erreichbar – letzter bekannter
   Stand“ kennzeichnen.
9. Health-Endpunkte ergänzen:
   - `/health/live`: Prozess läuft.
   - `/health/ready`: HyTrack-Inventar erfolgreich initialisiert.

## Wichtige Regeln

- Ohne erfolgreiche vollständige Inventarabfrage werden keine Endoskope aus
  dem gespeicherten Zustand entfernt.
- Der erste Verbindungsfehler wird vollständig geloggt; Wiederholungen werden
  gedrosselt. Eine Wiederherstellung wird einmalig geloggt.
- MQTT bleibt unabhängig von der HyTrack-Erreichbarkeit aktiv.
- Alte `savestate.json`-Dateien werden beim Laden mit Standardwerten ergänzt.

## Testfälle

1. Start mit erreichbarem HyTrack.
2. Start ohne erreichbares HyTrack; Gunicorn und Dashboard bleiben verfügbar.
3. Wiederherstellung der Verbindung während des Betriebs.
4. Ausfall während des Betriebs ohne Log-Flut.
5. Alte `savestate.json` laden.
6. Inventarabgleich mit entfernten Endoskopen erst nach erfolgreicher Antwort.
7. MQTT-Ereignisse bei gleichzeitig nicht erreichbarem HyTrack.
