Konfiguration des SANA Endoskop Dashboards
==========================================

Die gesamte Konfiguration ist in einer JSON-Struktur abgespeichert, die
beispielsweise so aussieht:

    {
      "mqtt_ip": "192.168.178.196",
      "mqtt_port": 1883,
      "hytrack_base_uri": "http://192.168.178.91:5000/ifx/",
      "hytrack_user": "Admin",
      "hytrack_pw": "Admin",
      "hytrack_timeout_seconds": 20,
      "refresh_display_seconds": 60,
      "page_switch_seconds": 10,
      "refresh_hytrack_seconds": 60,
      "refresh_endoscopes_seconds": 3600,
      "refresh_unknown_endoscope_seconds": 300,
      "available_seconds": 345600,
      "disable_seconds": 1814400,
      "drying_duration_seconds": 1800,
      "etd_drying_program_seconds": 7200,
      "wait_for_release_warning_seconds": 900,
      "mqtt_timeout_seconds": 300,
      "status_msg": [
        "",
        "Available",
        "",
        "Intra procedure",
        "Ready for cleaning",
        "Cleaning",
        "Drying",
        "Reprocessing needed",
        "In service",
        "Contaminated"
      ],
      "status_submsg": [
        "",
        "Last reprocessed:",
        "",
        "",
        "Unused for:",
        "",
        "",
        "Last reprocessed:",
        "",
        ""
      ],
      "groups": [
        {
          "name": "Colonoscopes",
          "prefixes": [
            "CF",
            "PCF"
          ]
        },
        {
          "name": "Bronchoscopes",
          "prefixes": [
            "BF"
          ]
        },
        {
          "name": "Gastroscopes",
          "prefixes": [
            "GIF"
          ]
        },
        {
          "name": "Duodenoscopes",
          "prefixes": [
            "TJF"
          ]
        }
      ],
      "heading": "Endoscope Dashboard",
      "clean_location": "Reprocessing: clean side"
    }

Die Konfiguration wir automatisch in der Datei `config.json` abgespeichert. Sie
kann per REST API oder MQTT verändert werden. Es muss nicht immer die ganze
Struktur übertragen werden, es reicht auch nur ausgewählte Schlüssel-Wert-Paare
zu ändern.

Beispielsweise wird durch

    { 'refresh_display_seconds': 30 }

das Dashboard alle 30 Sekunden aktualisiert oder durch

    {
      "column_titles": [
        "Typ",
        "Name/SN",
        "Zustand",
        "Ort"
      ]
    }

werden die Titel der Spalten abgeändert.




REST API
--------

Die REST API steht unter Port 5000 zur Verfügung. Mit einem GET auf den Endpoint
`/sana/config` erhält man die gegenwärtige Konfiguration in JSON-Format.

Um die Konfiguration zu ändern, führt man eine PUT auf `/sana/config` aus. Die
Payload enthält die Änderungen im oben beschriebenen JSON-Format.



MQTT
----

Durch einen PUBLISH an das Topic `dashboard/setstatus` kann ebenfalls die
gesamte Konfiguration oder Teile davon geändert werden. Wiederum wird hierfür
das oben beschriebenen JSON-Format verwendet.



Bedeutung der einzelnen Schlüsselwörter
---------------------------------------

### mqtt_ip

IP Adresse des MQTT Brokers. Dieser Wert sollte nur über die REST-API geändert
werden und nicht per MQTT um Problem zu vermeiden.

### mqtt_port

Port des MQTT Brokers (typischerweise 1883). Dieser Wert sollte nur über die
REST-API geändert werden und nicht per MQTT um Problem zu vermeiden.

### hytrack_base_uri

Adresse des Hytrack Servers inklusive Port und Endpoint, z.B.

    { "hytrack_base_uri": "http://192.168.178.91:5000/ifx/" }

### hytrack_user

Benutzername des Hytrack-Servers

### hytrack_pw

Passwort des Hytrack-Servers. Achtung: wird im Klartext übertragen und gespeichert.

### hytrack_timeout_seconds

Wieviele Sekunden auf eine Antwort vom Hytrack-Server gewartet werden soll.

### refresh_display_seconds

Anzahl Sekunden, nach denen das Dashboard aktualisiert wird. Default: 10

### page_switch_seconds

Anzahl Sekunden, nach denen die angezeigte Dashboard-Seite wechselt. Die
Auswahl ist zeitbasiert, daher sehen alle Browser im selben Zeitfenster dieselbe
Seite. Default: 10.

### refresh_hytrack_seconds

Anzahl Sekunden, nach denen der Status von HyTrack aktualisiert wird. Default: 60

### refresh_endoscopes_seconds

Anzahl Sekunden, nach denen die Liste der aktivierten Endoskope von HyTrack
aktualisiert wird. Default: 3600 Sekunden (eine Stunde).

### refresh_unknown_endoscope_seconds

Mindestabstand in Sekunden zwischen zwei zusätzlich durch eine unbekannte
Endoskop-ID in einer Maschine ausgelösten Listenaktualisierungen. Default: 300.

### availabe_seconds

Nach dieser Anzahl Sekunden muss ein aufbereitetes Endoskop erneut aufbereitet
werden.
Default: 345600 Sekunden = 4 Tage

### disable_seconds

Wenn nach der letzten Aufbereitung diese Anzahl Sekunden vergangen ist, wird
das Endoskop nicht mehr am Dashboard angezeigt.
Default: 1814400 Sekunden = 21 Tage

### drying_duration_seconds

Wenn keine Endzeit von der Trocknungsstation kommt, wird diese Zeit in Sekunden
angenommen.
Default: 1800 Sekunden = 30 Minuten

### etd_drying_program_seconds

Überschreitet die erwartete Dauer eines ETD-Programms diesen Wert, wird
angenommen, dass die Trocknung im ETD erfolgt. Das Endoskop wartet dann nur
noch auf die Freigabe und benötigt keinen EDC. Default: 7200 Sekunden = 2 Stunden.

### wait_for_release_warning_seconds

Nach dieser Zeit im Status „Warten auf Freigabe“ zeigt das Dashboard eine
rote Warnung an. Default: 900 Sekunden = 15 Minuten.

### mqtt_timeout_seconds

Sind soviele Sekunden nach der letzten MQTT Nachricht eines Endoskops vergangen,
wird angenommen, dass die Untersuchung abgeschlossen ist.
Default: 300 Sekunden = 5 Minuten

### status_msg

Liste mit den Bezeichnungen der einzelnen Status. Es muss immer die ganze Liste
abgeändert werden, einzelne Einträge können nicht bearbeitet werden. Default:

    "status_msg": [
      "",
      "Available",
      "",
      "Intra procedure",
      "Ready for cleaning",
      "Cleaning",
      "Drying",
      "Reprocessing needed",
      "In Service",
      "Contaminated"
    ]

### status_submsg

Einige Status haben "Untertitel" diese können hiermit angepasst werden. Es
muss immer die ganze Liste übertragen werden.

    "status_submsg": [
      "",
      "Last reprocessed:",
      "",
      "",
      "Unused for:",
      "",
      "",
      "Last reprocessed:",
      "",
      ""
    ]

### groups

Bezeichnungen der einzelnen Endoskoparten. Die Prefixe werden verwendet, um
Anhand der Typbezeichnung die Gruppe zu identifizieren. Nur als ganzes 
abänderbar.

### column_titles

Bezeichnungen der Spalten. Nur als ganzes abänderbar.

    "column_titles": [
      "Type",
      "Name/SN",
      "Status",
      "Location"
    ]

### heading

Text in der Titelzeile des Dashboards

### clean_location

Bezeichnung des Ortes, wenn die Reinigung eines Endoskops angeschlossen ist.

    'clean_location': "Reprocessing: clean side"

### dirty_location

Bezeichnung des Ortes, wenn eine manuelle Reinigung durchgeführt wird.

    'clean_location': "Reprocessing: clean side"
