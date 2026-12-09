# Biamp Tesira für Home Assistant

Custom Integration (Domain `tesira`) für eine **Biamp Tesira Forté AVB TI**. Sie steuert pro Zone Quellenwahl, Lautstärke und Stumm über das **Tesira Text Protocol (TTP)** per Telnet. Gebaut für das Schützenhaus (Schützenverein Icker e.V.), aber nicht darauf beschränkt: Zonen, Quellen und Grenzen sind in der Oberfläche einstellbar.

> **Status:** Version 2.3.0. Alle Funktionen sind umgesetzt und mit 107 Tests gegen einen Fake-TTP-Server geprüft. **Gegen die echte Tesira wurde noch nichts getestet.** Was dadurch unbelegt ist, steht im Abschnitt [Unbelegte Annahmen](#unbelegte-annahmen). Änderungen siehe [CHANGELOG](CHANGELOG.md).

## Funktionen

- Pro Zone ein `media_player` mit Lautstärke, Stumm und (wo vorhanden) Quellenwahl.
- Änderungen in der Tesira-Software oder an anderer Stelle erscheinen sofort in Home Assistant (Subscriptions, `local_push`, kein Polling).
- Verbindungsabbruch oder Neustart der Tesira: Die Entities werden `unavailable` und kommen von selbst zurück. Der Reconnect wartet 1 s, dann bis zu 30 s.
- Quellenlisten, Zonen und Lautstärke-Grenzen sind im Options Flow änderbar.
- Optional: Mikrofon-Gate je Zone als `switch`, Ducker-Bypass als `switch`, Ducking Level als `number` (die Ducker-Entities sind standardmäßig deaktiviert).
- Diagnose-Download mit Konfiguration (ohne Host), Verbindungsstatus, zuletzt empfangenen Werten und den letzten 50 Protokollzeilen.
- Oberfläche auf Deutsch und Englisch.

Es gibt bewusst **keinen** Dienst für freie Befehle.

## Voraussetzungen

- Home Assistant 2026.10 oder neuer
- Tesira mit erreichbarem TTP-Port (Standard `23`)
- Das Tesira-Netz muss von Home Assistant aus erreichbar sein

## Installation

### Per HACS

1. HACS öffnen, Menü oben rechts, **Benutzerdefinierte Repositories**.
2. `https://github.com/svicker/ha-tesira-integration` eintragen, Kategorie **Integration**.
3. „Biamp Tesira“ installieren und Home Assistant neu starten.

### Manuell

1. Den Ordner `custom_components/tesira/` nach `/config/custom_components/tesira/` kopieren.
2. Home Assistant neu starten.

## Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Biamp Tesira**.
2. Host (z. B. `172.30.1.12`), Port (`23`) und optional Benutzer und Passwort eintragen. Die Tesira im Schützenhaus läuft ohne Anmeldung.
3. Vor dem Anlegen wird die Verbindung getestet. Ein Gerät lässt sich nur einmal einrichten (Host ist die eindeutige Kennung).
4. Host und Port können später über **Neu konfigurieren** geändert werden.

### Quellenliste prüfen

Die Quellenwahl sendet eine Zahl: `0` = keine Quelle (Aus), `1…n` = Eingang im Router. Welche Zahl welcher Quelle entspricht, hängt von der Tesira-Konfiguration ab. Vorgeschlagen wird:

| Index | Name |
|---|---|
| 0 | Aus |
| 1 | Apple TV |
| 2 | SAT TV |
| 3 | Musik |
| 4 | PC Theke |

**Prüfe die Liste vor dem Gebrauch**, zum Beispiel in der Tesira-Software oder durch Hören. Die Reihenfolge stimmt nur, wenn das Mikrofon dort tatsächlich aus den Routern entfernt wurde. Die Liste wird **pro Router** gepflegt, weil Router unterschiedliche Eingänge haben können. Unter **Konfigurieren** lassen sich die Namen beliebig ändern. Das Dashboard ruft `media_player.select_source` mit dem Namen auf.

Meldet die Tesira einen Index, der nicht in der Liste steht, zeigt die Entity keine Quelle an (`None`) und das Log enthält einmal eine Warnung.

## Zonen und Entities

Alle Entities gehören zu **einem** Gerät „Tesira“ (Hersteller Biamp, Modell Tesira Forté AVB TI).

| Entity | Router | Level | Quellenwahl | Mikrofon-Gate (`switch`) | Ducker |
|---|---|---|---|---|---|
| `media_player.tesira_klubraum` | `SourceRouterKlubRaum` | `LevelKlubRaum` | ja | `MicGateKlub` | `DuckerKlubRaum` |
| `media_player.tesira_saal` | `SourceRouterSaal` | `LevelSaal` | ja | `MicGateSaal` | `DuckerSaal` |
| `media_player.tesira_ela_saal` | – | `LevelELASaal` | nein | – | – |
| `media_player.tesira_ela_kk_stand` | `SourceRouterKKStand` | `LevelELAKKStand` | ja | `MicGateKKStand` | `DuckerELAKKStand` |
| `media_player.tesira_ela_theke` | `SourceRouterTheke` | `LevelELATheke` | ja | `MicGateELATheke` | `DuckerELATheke` |
| `media_player.tesira_ela_aussen` | `SourceRouterAussen` | `LevelELAAussen` | ja | `MicGateELAAussen` | `DuckerELAAussen` |
| `media_player.tesira_ela_aussen_sitzen` | `SourceRouterAussen` | `LevelELAAussenSitzen` | ja | `MicGateELAAussenSitz` | `DuckerELAAussenSitz` |
| `media_player.tesira_ela_toilette` | `SourceRouterToiletteFlur` | `LevelELAToilette` | ja | `MicGateELAToilette` | `DuckerELAToilette` |
| `media_player.tesira_ela_flur` | `SourceRouterToiletteFlur` | `LevelELAFlur` | ja | `MicGateELAFlur` | `DuckerELAFlur` |

### Mikrofonpegel

Zu jedem Gate gibt es eine `number`-Entity `number.tesira_<zone>_mikrofon_pegel` (Name „Tesira <Zone> Mikrofon Pegel“, also acht Stück, nicht für `ela_saal`). Sie liest und setzt den **Level** desselben Blocks (`get|set level 1`) in dB, Schrittweite 1 dB, Modus Eingabefeld.

- **Begrenzt auf −40 bis +12 dB** als Rückkopplungsschutz. Home Assistant lehnt Werte außerhalb ab, und die Integration sendet sie auch selbst dann nicht, wenn sie anderweitig ankämen. Damit +12 dB gelten, muss der Level-Block in der Tesira bis +12 dB zulassen (Max-Gain im Projekt). Sonst lehnt die Tesira den Wert ab, HA meldet einen Fehler und der Pegel bleibt unverändert. Die Grenzen sind unter Konfigurieren, Lautstärke-Grenzen einstellbar.
- Steht der Pegel in der Tesira außerhalb des Bereichs, zeigt HA den echten Wert an. Er wird nicht verändert.
- Pegel und Gate (Stumm) sind getrennt: Das Setzen des Pegels ändert das Gate nie, und das Schalten des Gates ändert den Pegel nie.
- Änderungen an der Tesira selbst erscheinen sofort in HA. Ohne Verbindung oder bei einem Tag, den die Tesira ablehnt, ist die Entity `unavailable`.

### Mikrofon-Klang (EQ)

Je Mikrofon-Gruppe mit gesetztem EQ-Tag gibt es drei `number`-Entities für die Verstärkung eines Parametric-EQ-Bausteins:

| Gruppe | EQ-Tag (Standard) | Entities |
|---|---|---|
| `mikrofon_1` | `EQMic1` | `number.tesira_mikrofon_1_tiefen`, `..._praesenz`, `..._hoehen` |
| `mikrofon_2` | `EQMic2` | `number.tesira_mikrofon_2_tiefen`, `..._praesenz`, `..._hoehen` |
| `aussen` | leer | keine, bis ein Tag eingetragen ist |

- Gelesen und gesetzt wird nur `gain` des Bands (`get|set gain <Band>`). Standardbänder: Tiefen 2, Präsenz 3, Höhen 4 (änderbar). Frequenz, Bandbreite, Filter und Bypass sowie Band 1 und 5 stellst du einmalig in Tesira Designer ein, HA fasst sie nie an.
- Bereich −10 bis +10 dB, Schritt 1 dB, einstellbar unter Konfigurieren, Mikrofon-Klang (EQ), aber nie über ±12 dB.
- Die EQ-Bausteine gehören zu keiner Zone und sind unabhängig von Pegel, Gate und Ducker.

### Mikrofon-Gate

Für jede Zone mit Gate-Tag gibt es einen Schalter `switch.tesira_<zone>_mikrofon` (Name „<Zone> Mikrofon“, immer deutsch, damit die Entity-ID nicht von der Sprache abhängt). Das Gate ist ein Level-Block mit Stumm vor dem Sense-Eingang des Duckers.

- **An** = Mikrofon ist in der Zone hörbar (Gate **nicht** stumm), **Aus** = Gate stumm. Der Schalter ist also gegenüber dem Tesira-Parameter `mute` invertiert.
- Beim Start und nach jedem Reconnect wird der Zustand **nur gelesen**. Die Integration ändert nie von sich aus ein Gate. Geschrieben wird nur, wenn du den Schalter bedienst.
- Der Schalter ist `unavailable`, solange die Verbindung fehlt oder die Tesira das Tag nicht kennt.
- Wird das Tag in den Optionen geleert, verschwindet der Schalter.

Geteilte Router (Außen/Außen Sitzen, Toilette/Flur): Wird bei einer Zone die Quelle gewählt, ändert sich der Router für beide. Beide Entities zeigen dieselbe Quelle.

### Lautstärke

Die Lautstärke ist linear auf die dB-Grenzen abgebildet: `Lautstärke = (dB − Min) / (Max − Min)`. Standard sind **−100 dB** (0.0) bis **+12 dB** (1.0), also −32,8 dB ≙ 0.6. Die Grenzen sind im Options Flow änderbar. Schnell hintereinander gesetzte Werte (Slider) werden zusammengefasst, der letzte gewinnt.

### Zustand

- `idle`, wenn die Zone stumm ist
- `on`, sonst
- `unavailable`, solange die Verbindung getrennt ist

## Optionen

Unter **Einstellungen → Geräte & Dienste → Biamp Tesira → Konfigurieren**:

- **Zonen:** Anzeigename, Router-Tag, Level-Tag, Gate-Tag und Ducker-Tag je Zone bearbeiten. Router leer lassen = Zone ohne Quellenwahl. Neue Zonen anlegen oder Zonen löschen geht in dieser Version nicht.
- **Quellenliste** je Router, eine Zeile pro Quelle als `Index=Name`. Optional lassen sich die Eingangs-Labels des Routers vom Gerät lesen (nur `get`, es wird nichts geschrieben).
- **Level-Grenzen** in dB (Lautstärke und Mikrofonpegel)
- **Mikrofon-Gate** je Zone: Instance Tag eines Level-Blocks (Kanal 1), siehe oben. Der `switch` erscheint nur, wenn ein Tag eingetragen ist. Gate- und Ducker-Tags, die du änderst, werden beim Speichern **nur lesend** gegen die Tesira geprüft (`get mute 1` bzw. `get bypass`). Kennt die Tesira den Tag nicht, erscheint ein Fehler am Feld und nichts wird gespeichert. Ist die Tesira offline, wird nicht geprüft.
- **Ducker** je Zone: Mit dem Tag erscheinen ein Bypass-`switch` und ein `number` für den Ducking-Pegel. Beide sind standardmäßig deaktiviert und werden erst abgefragt, wenn du sie in Home Assistant aktivierst.

Die Standardwerte entsprechen der Tabelle oben, nach einem Umzug muss also nichts eingegeben werden.

## Unbelegte Annahmen

Folgendes konnte ich ohne Zugriff auf die echte Tesira und die Biamp-Dokumentation nicht belegen. Es steht jeweils an einer Stelle im Code, die sich leicht ändern lässt.

- **Push-Format:** erwartet wird `! "publishToken":"<Label>" "value":<Wert>` (so steht es in den Logs der alten Version). Die alte Integration hat ein anderes Format erwartet.
- **Ducker:** Attribute `bypass` und `duckingLevel` ohne Kanalindex. Falls die Tesira sie anders adressiert, melden die beiden Entities „unbekannt“ und das Log enthält eine Warnung (`const.py`, `switch.py`, `number.py`).
- **Eingangs-Labels:** `numInputs` und `inputLabel <n>` für die Vorbefüllung der Quellenliste.
- **Login:** Benutzer und Passwort werden an die Eingabeaufforderungen `login:` und `password:` gesendet. Das ist nur gegen den Fake-Server getestet.
- **`SESSION set verbose false`** ist im Client vorgesehen, aber ausgeschaltet.

## Von der alten Version umziehen

1. **Backup** erstellen (Einstellungen → System → Backups). Optional den Ordner `/config/custom_components/tesira/` sichern.
2. Den Ordner `/config/custom_components/tesira/` durch den neuen ersetzen.
3. Home Assistant neu starten. Die bestehende Config Entry wird automatisch migriert: Sie bekommt die Standard-Optionen, und ihre Kennung wird von `host:port` auf `host` umgestellt. Die Entity-Registry wird nicht verändert.
4. Prüfen, ob alle neun Entities mit den alten IDs vorhanden sind und das Dashboard funktioniert.
5. **Quellenliste prüfen** (siehe oben). Die alte Liste enthielt „Mikrofon“ als Index 1, die neue nicht mehr.

## Fehlersuche

- **Entities `unavailable`:** Host, Port und Netzwerk prüfen. Die Integration verbindet sich selbst wieder.
- **Falsche Quelle wird angezeigt:** Die Quellenliste des Routers stimmt nicht mit der Tesira überein.
- **Protokoll mitlesen:** Für den Logger `custom_components.tesira.client` das Level `debug` setzen.

  ```yaml
  logger:
    logs:
      custom_components.tesira.client: debug
  ```

- **Diagnose:** Beim Gerät **Diagnose herunterladen** wählen und die Datei an ein Problem anhängen. Der Host ist darin ausgeblendet.

## Icon

Die Integration bringt ein eigenes Icon im Ordner `custom_components/tesira/brand/` mit (`icon.png`, `icon@2x.png`, `dark_icon.png`, `dark_icon@2x.png`). Home Assistant zeigt es bei den Integrationen und beim Gerät an. Es ist ein neutrales Lautsprecher-Symbol, **nicht** das Biamp- oder Tesira-Logo, weil die Marken geschützt sind und Biamp keinen freien Download anbietet. Wer das offizielle Logo verwenden darf, kopiert es unter denselben Dateinamen in den Ordner (256 × 256 px und 512 × 512 px für `@2x`, bei Bedarf zusätzlich `logo.png` und `dark_logo.png`).

## Entwicklung

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python pytest-homeassistant-custom-component ruff mypy
.venv/bin/python -m pytest --timeout=30
.venv/bin/ruff check . && .venv/bin/mypy
```

Alle Tests laufen gegen einen Fake-TTP-Server (`tests/fake_tesira.py`). **Tests und Experimente laufen nie gegen die echte Tesira.**
