# Changelog

## 2.3.0

### Neu
- **Mikrofon-Klang (EQ):** Je Mikrofon-Gruppe mit gesetztem EQ-Tag gibt es drei `number`-Entities für die Verstärkung (Gain) eines Parametric-EQ-Bausteins: `number.tesira_<gruppe>_tiefen`, `..._praesenz`, `..._hoehen` („Tesira Mikrofon 1 Präsenz“ usw.). Gruppen und Standard-Tags: `mikrofon_1` = `EQMic1`, `mikrofon_2` = `EQMic2`, `aussen` = leer (keine Entities, keine Logzeilen). Das sind sechs Entities, standardmäßig aktiviert.
- Gelesen und gesetzt wird nur `gain` mit Bandnummer (`get|set gain <Band>`, z. B. `"EQMic1" set gain 3 2.0`). Frequenz, Bandbreite, Filter und Bypass sowie Band 1 und 5 werden nie angefasst. Mic-Pegel, Gate und Ducker bleiben unabhängig.
- Bereich −10 bis +10 dB, Schritt 1 dB, Modus Eingabefeld. Werte außerhalb lehnt Home Assistant ab, die Integration sendet sie nie. Die Grenzen sind einstellbar, aber nie über ±12 dB (Grenze des EQ-Bausteins). Steht ein Wert in der Tesira außerhalb, zeigt HA ihn an und ändert ihn nicht.
- Änderungen an der Tesira erscheinen sofort per Subscription, nach einem Reconnect wird neu gelesen. `unavailable` ohne Verbindung oder bei einem abgelehnten Tag. Wird ein Tag geleert, verschwinden die Entities samt Registry-Eintrag.
- Neuer Options-Flow-Punkt **Mikrofon-Klang (EQ)**: EQ-Tag je Gruppe, Bandnummer je Rolle (Standard 2, 3, 4; jede Rolle ein eigenes Band) und Gain-Minimum/Maximum. Geänderte Tags werden nur lesend geprüft (`get gain`), ein unbekannter Tag wird am Feld gemeldet.

### Intern
- Neue Optionen `eq`, `eq_bands`, `eq_min_db`, `eq_max_db` mit Standardwerten. Bestehende Entries brauchen keine Migration (Config-Entry-Version bleibt 4), fehlende Optionen werden mit den Standardwerten gefüllt. 107 Tests.

## 2.2.1

### Geändert
- Der Mikrofonpegel (`number.tesira_<zone>_mikrofon_pegel`) ist jetzt bis **+12 dB** einstellbar (vorher 0 dB). Minimum bleibt −40 dB, Schritt 1 dB. Der Standard der Option „Mikrofonpegel Maximum (dB)“ ist +12.
- Werte über +12 dB und unter −40 dB lehnt Home Assistant ab, die Integration sendet sie nie.
- Config-Entry-Version 4: Ein gespeichertes Maximum von genau 0 dB (der alte Standard) wird auf +12 dB angehoben. Ein anderer Wert, den du selbst gewählt hast, bleibt.
- Damit +12 dB gelten, muss der Level-Block in der Tesira bis +12 dB zulassen. Lehnt die Tesira den Wert ab, meldet HA einen Fehler und der Pegel bleibt unverändert.

### Intern
- Fake-Server kann einen Höchstwert je Wert erzwingen. 83 Tests.

## 2.2.0

### Neu
- **Mikrofonpegel je Zone:** Für jede Zone mit Gate gibt es eine `number`-Entity `number.tesira_<zone>_mikrofon_pegel` („Tesira <Zone> Mikrofon Pegel“, acht Stück, nicht für `ela_saal`). Sie liest und setzt den Level des Gate-Blocks (`get|set level 1`) in dB, Schrittweite 1 dB.
- Der Bereich ist als Rückkopplungsschutz auf **−40 bis 0 dB** begrenzt. Werte außerhalb werden von Home Assistant abgelehnt und von der Integration nie gesendet. Ein Wert, den die Tesira selbst darüber hält, wird nur angezeigt und nicht verändert.
- Neue Optionen „Mikrofonpegel Minimum/Maximum (dB)“ im Schritt Lautstärke-Grenzen (Standard −40 und 0).
- Pegel und Gate sind unabhängig: Der Pegel wird nur gelesen, abonniert und auf Wunsch gesetzt, das Mute des Gates bleibt unberührt, und umgekehrt.
- Änderungen an der Tesira erscheinen sofort per Subscription. `unavailable` ohne Verbindung oder bei einem abgelehnten Tag. Wird das Gate-Tag geleert, verschwindet auch die Pegel-Entity.

### Intern
- Pro Gate werden beim Verbinden zusätzlich `get level 1` und `subscribe level 1` ausgeführt (zuerst alle Werte lesen, danach abonnieren). 79 Tests.

## 2.1.0

### Neu
- **Mikrofon-Gates:** Für jede Zone mit Gate gibt es jetzt standardmäßig einen Schalter `switch.tesira_<zone>_mikrofon` („<Zone> Mikrofon“). An = Mikrofon hörbar (Gate nicht stumm), Aus = Gate stumm, also invertiert zum Tesira-Parameter `mute`. Standardwerte: `MicGateKlub`, `MicGateSaal`, `MicGateKKStand`, `MicGateELATheke`, `MicGateELAAussen`, `MicGateELAAussenSitz`, `MicGateELAToilette`, `MicGateELAFlur`. `ela_saal` hat kein Gate.
- Das Gate wird beim Start und beim Reconnect nur gelesen und abonniert, nie geschrieben.
- Options Flow: Geänderte Gate- und Ducker-Tags werden beim Speichern nur lesend gegen die Tesira geprüft. Ein unbekannter Tag wird am Feld gemeldet, es wird nichts geschrieben. Ist die Tesira offline, entfällt die Prüfung.
- Ein Gate, dessen Tag die Tesira ablehnt, ist `unavailable`. Wird das Tag geleert, verschwindet der Schalter samt Registry-Eintrag.

### Geändert
- Der Ducker der Zone „ELA Außen Sitzen“ heißt in der Tesira jetzt `DuckerELAAussenSitz` (vorher `DuckerELAAussenSitzen`). Standardwert und gespeicherte Optionen sind umgestellt. Ducker-Bypass und Ducking-Pegel behalten ihre `unique_id`s und `entity_id`s.
- Der Name des Gate-Schalters ist fest deutsch, damit die Entity-ID nicht von der HA-Sprache abhängt.
- Config-Entry-Version 3. Die Migration füllt **leere** Gates mit den Standardwerten und benennt den Ducker nur um, wenn dort noch der alte Name steht. Werte, die du selbst gesetzt hast, bleiben. Ein bewusst geleertes Gate wird dabei wieder mit dem Standard gefüllt.

### Intern
- Fake-Server und Tests um die Gates erweitert (67 Tests).

## 2.0.2

### Behoben
- Steuerzeichen in empfangenen Zeilen (zum Beispiel ein Backspace mitten im Tag einer Echo-Zeile) werden sofort beim Einlesen entfernt. Dadurch passen Tags und Labels immer, und das Protokoll-Log (Diagnose) enthält nur lesbaren Text.

### Intern
- Der Fake-Server kann Steuerzeichen in Echo-Zeilen und Pushes einstreuen. Neue Tests dafür (58 insgesamt).

## 2.0.1

### Geändert
- Beim Verbinden werden jetzt zuerst alle Werte gelesen (`get sourceSelection` je Router, `get level 1` und `get mute 1` je Level-Block) und erst danach die Subscriptions angelegt. Vorher wurde pro Wert abwechselnd abonniert und gelesen.
- Die Entities werden erst verfügbar, wenn das abgeschlossen ist. Werte der vorigen Verbindung werden vorher verworfen, nach einem Reconnect erscheint also nie die alte Quelle.
- Ein Router ohne Wert vom Gerät zeigt keine Quelle an (nie „Aus“).

### Intern
- Tests: Router steht beim Verbinden schon auf einer Quelle, Reihenfolge der Befehle, Reconnect, Änderung zwischen `get` und `subscribe`. Eine Race im Fake-Server beim Stoppen ist behoben.

## 2.0.0

Neuentwicklung der Integration. Die neun `media_player`-Entities behalten ihre `unique_id`s und `entity_id`s.

### Neu
- Protokoll-Client ohne HA-Importe: eine Verbindung, serielle Befehle mit 5 s Timeout, Push-Zeilen getrennt, Reconnect mit Backoff (1 s bis 30 s), Telnet-Aushandlung, optionaler Login.
- Subscriptions für Level, Stumm und Quelle: Änderungen von außen erscheinen sofort, ohne Polling.
- Entities sind `unavailable`, solange die Verbindung fehlt, und laden nach dem Reconnect Werte und Subscriptions neu. Ist die Tesira beim Start aus, bleibt die Integration geladen und verbindet sich später.
- Options Flow: Zonen (Name, Router, Level, Gate, Ducker), Quellenliste je Router, Lautstärke-Grenzen in dB. Standardwerte entsprechen der bisherigen Konfiguration.
- Reconfigure-Flow für Host, Port und Zugangsdaten.
- Optionale Entities: Mikrofon-Gate je Zone (`switch`, nur mit Tag), Ducker-Bypass (`switch`) und Ducking-Pegel (`number`), beide standardmäßig deaktiviert.
- Diagnose-Download (Host ausgeblendet, letzte Werte, letzte 50 Protokollzeilen).
- Übersetzungen Deutsch und Englisch.
- Eigenes Icon im Ordner `brand/` (neutrales Lautsprecher-Symbol, nicht das Biamp-Logo).
- Lautstärkebefehle werden gedrosselt: der letzte Wert innerhalb von 50 ms gewinnt.

### Geändert
- Quellenliste ohne „Mikrofon“: Aus 0, Apple TV 1, SAT TV 2, Musik 3, PC Theke 4. **Vor Gebrauch mit der Tesira abgleichen.**
- Ein Quellenindex, der nicht in der Liste steht, ergibt keine Quelle (`None`) und eine einmalige Warnung je Index.
- Die Quelle kommt aus dem Router, nicht aus der Zone: Zonen mit geteiltem Router (Außen/Außen Sitzen, Toilette/Flur) zeigen immer dieselbe Quelle.
- Fehler der Tesira (`-ERR`) und Timeouts werden gemeldet statt verschluckt. Nach einem Timeout wird die Verbindung neu aufgebaut.
- Die Config Entry wird beim Start migriert (Version 1 auf 2): Standard-Optionen, Kennung `host:port` auf `host`. Die Entity-Registry bleibt unverändert.
- Lautstärke-Abbildung unverändert: linear von −100 dB (0.0) bis +12 dB (1.0).
- Zustand unverändert: `idle` bei Stumm, sonst `on`.

### Bekannte Einschränkungen
- Nicht gegen die echte Tesira getestet (siehe README, „Unbelegte Annahmen“).
- Zonen lassen sich nicht anlegen oder löschen.
