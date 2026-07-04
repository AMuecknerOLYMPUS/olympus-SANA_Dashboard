Whitelist Endoskope
-------------------

Um nur bestimmte Endiskope anzuzeigen, kann eine Liste mit den erlaubten
Seriennummern übergeben werden. Dazu wird eine MQTT-Nachricht an das Topic
`dashboard/setstatus` gesendet. Um z.B. nur die Endoskope 123 und 456
anzuzeigen sendet man:

    {
      "enable_whitelist_endoscopes": true,
      "whitelist_endoscopes": ["123", "456"]
    }

Wichtig: die Seriennummer müssen als Strings, also in Anführungszeichen
aufgelistet werden.

Whitelist deaktivieren und wieder alle Endoskope anzeigen:

    { "enable_whitelist_endoscopes": false }

