# Robi-API und Kommunikationsprotokoll

Dieses Dokument beschreibt die Schnittstelle zwischen den bestehenden
Python-Steuerprogrammen und dem Robi, wie sie aus den Referenzen in
`references/` hervorgeht. Sie ist die Grundlage für die Kompatibilität von
RobiEmu. RobiEmu übernimmt dabei die Rolle des **Servers** (also des Robi).

> **Status:** Analyse (Prompt 002). Unklare Punkte sind mit `OQ-xx` (offene
> Frage) bzw. `W-xx` (Widerspruch) markiert, siehe
> [`open_questions.md`](open_questions.md).

## Quellen

| Kürzel | Datei / Quelle |
|--------|----------------|
| AUF    | `references/AI- Programming Projekt 2.pdf` (Aufgabenstellung, V1.0, HS2026) |
| DOC4   | `references/Robi4/Robi/Roboter-Programmierung_V4_1.pdf` (Selbststudienkurs V4.1, Python, 2023) |
| DOC1   | `references/Robi4/Roboter-Programmierung 1.pdf` (Version 1.7, NTB, Java/BlueJ, älterer Robi) |
| API    | `references/Robi4/Robi/RobiAPI.py` |
| VB     | `references/Robi4/Robi/Verbindung.py` |
| SU     | `references/Robi4/Robi/Sanduhr.py` |
| RP     | `references/Robi4/Robi/Robi.py` (Musterlösungen, 21. Juni 2023) |
| NB     | `references/Robi4/Robi/RobiV0.ipynb` (Vorlage, 31. Okt. 2023) |
| NBA    | `references/Robi4/Robi/RobiV0_Abgabe.ipynb` (Abgabe-Version) |
| SIM    | `references/Robi4/Robi/robisim3d_v1.0.0/` (RobiSim3D, Godot/C#; nur Zeichenketten der DLL ausgewertet, nicht ausgeführt) |

## 1. Architektur der Kommunikation

```text
┌──────────────────────────┐        TCP (Text, zeilenbasiert)      ┌──────────────────────┐
│ Steuerprogramm (Robi.py) │                                        │ Robi (Server)        │
│   └─ RobiAPI             │  ── Request:  "drive 10\r\n"  ──────▶  │  realer Robi: :2000  │
│       └─ Verbindung      │  ◀── Response: "\r\n" (leer)  ───────  │  RobiSim3D:  :3000   │
│          (Socket-Client) │                                        │  RobiEmu:    :????   │
└──────────────────────────┘                                        └──────────────────────┘
```

- Das Steuerprogramm ist **Client**, der Robi ist **Server** (DOC4 Anhang A).
- Strikt synchrones Request/Response: Jeder Request wird mit **genau einer**
  Antwortzeile beantwortet (DOC4 Anhang A; API wartet nach jedem `send` auf
  `receive`).
- Höchstens **eine** Verbindung gleichzeitig; eine inaktive Verbindung wird
  nach **ca. 1 Minute** vom Robi getrennt (DOC4 §4.5, DOC1).
- Ports: realer Robi **2000**, RobiSim3D **3000** (DOC4 §2.2.1, §3.2); der alte
  RobiSim belegte einen **zufälligen freien Port** und zeigte ihn an (DOC1).
  **RobiEmu (festgelegt, Prompt 028, OQ-08):** `127.0.0.1:3000`, konfigurierbar
  (`--tcp-port`), Port 0 = automatisch vergeben. Die `RobiAPI` nutzt als
  Default 2000, deshalb im Programm den Port 3000 angeben (wie bei RobiSim3D).

## 2. Client-Klassen (unverändert zu unterstützen)

### 2.1 `RobiAPI(hostname, port=2000, protokollierung=False)` (API)

| Methode | Gesendeter Request | Erwartete Antwort | Bemerkung |
|---------|--------------------|-------------------|-----------|
| `connect()` / `verbinden()` | – (TCP-Verbindungsaufbau) | – | kein Protokollbefehl |
| `disconnect()` / `trennen()` | – (Socket schliessen) | – | kein Protokollbefehl, kein `stop` |
| `drive(speed)` | `drive <speed>` | leere Zeile | beide Räder gleich, geradeaus; `speed ∈ [-100, 100]` |
| `turn(speed)` | `turn <speed>` | leere Zeile | Drehen an Ort; `speed ∈ [-100, 100]` |
| `setLeftDriveSpeed(speed)` | `setLeftDriveSpeed <speed>` | leere Zeile | linker Motor |
| `setRightDriveSpeed(speed)` | `setRightDriveSpeed <speed>` | leere Zeile | rechter Motor |
| `stop()` | `stop` | leere Zeile | beide Motoren aus |
| `getDistSensorValues()` | `getDistSensorValues` | Zeile mit ganzen Zahlen, durch Leerzeichen getrennt | Werte werden in `sensorwerte` (Länge **10**) abgelegt |
| `readSensor(n)` | – (kein Request) | – | liefert den zuletzt abgeholten Wert aus `sensorwerte[n]` |
| `setPatternLED(r, c, state)` | `setPatternLED <r> <c> <True\|False>` | leere Zeile | `r ∈ [0..3]`, `c ∈ [0..2]` (DOC4) |
| `setPatternLEDColor(r, c, color)` | `setPatternLED <r> <c> <color>` | leere Zeile | ⚠ sendet ebenfalls `setPatternLED`, mit Ganzzahl statt bool (W-05) |

Hinweise zur Formatierung (aus dem Code der API abgeleitet):

- `speed` wird mit `str(speed)` formatiert. Bei `int` entsteht z. B. `drive -10`,
  bei `float` z. B. `drive 50.0` (OQ-12).
- `state` wird mit f-String formatiert. Python sendet `True`/`False`
  (grossgeschrieben), die Dokumentation zeigt `true` (DOC4 Anhang A).
- Zeilenende jedes Requests: `\r\n` (`LINE_SEPARATOR`).

### 2.2 `Verbindung(hostname, port=2000)` (VB)

- `send(befehl)`: `socket.send(befehl.encode())`, Kodierung UTF-8 (faktisch ASCII).
- `receive(timeout=1.0)`: liest **byteweise**, bis `\n` (LF) kommt, und gibt
  den Text **ohne** LF zurück (ein vorangehendes `\r` bleibt erhalten).
- ⚠ Der Socket hat **kein** Timeout. `recv(1)` blockiert. Das Timeout von
  1 s wird nur nach einem empfangenen Byte geprüft. **Bleibt eine Antwort aus,
  hängt das Steuerprogramm für immer** (W-04).
- ⚠ Ein Byte-Puffer bleibt zwischen Aufrufen erhalten. Daten nach dem `\n`
  gibt es nicht, weil byteweise gelesen wird.
- `verbinden()`/`trennen()` fangen alle Ausnahmen ab und geben nur Meldungen aus.

### 2.3 `Sanduhr` (SU)

Reine Client-Hilfsklasse (`starten(ms)`, `abgelaufen()`), basiert auf
**Wanduhrzeit** (`datetime.now()`). Sie ist für RobiEmu nur indirekt relevant:
Die Steuerprogramme messen Zeit real. Daraus folgt, dass die Simulation in
Echtzeit laufen muss (siehe NFR-03).

## 3. Protokoll (Server-Sicht für RobiEmu)

### 3.1 Request

```text
<befehl>[ <param1>[ <param2>[ <param3>]]]<Zeilenende>
```

- Zeilenende laut DOC4: „CR und/oder LF“. Die RobiAPI sendet `\r\n`.
- **RobiEmu (festgelegt, COM-07/COM-08, ADR-16):** CR, LF und CRLF beenden je
  genau eine Zeile, auch wenn CR und LF in verschiedenen TCP-Paketen
  ankommen. Leere bzw. nur aus Leerraum bestehende Zeilen sind **keine**
  Requests und werden **nicht** beantwortet. Umgebender Leerraum wird
  entfernt. Bytes werden als UTF-8 dekodiert (ungültige Bytes ersetzt).
  Maximale Zeilenlänge: 1024 Bytes (COM-14).
- Die RobiAPI sendet Befehlsnamen in camelCase. **RobiEmu** akzeptiert sie
  unabhängig von Gross- und Kleinschreibung (COM-15).
- TCP ist ein Bytestrom: Ein `recv` kann mehrere oder nur Teile von Requests
  enthalten. Der Server muss deshalb zeilenweise puffern.

### 3.2 Response

- Genau **eine** Zeile, abgeschlossen mit Zeilenende. Der Client benötigt
  zwingend `\n`.
- Befehle ohne Rückgabewert: **leere Zeile** (DOC4 Anhang A).
- `getDistSensorValues`: Ganzzahlen, getrennt durch Leerzeichen, z. B.
  `23 32 67 1110 15 ...` (DOC4 Anhang A). Der Client parst mit
  `int(wert)`, Gleitkommazahlen würden zum Absturz führen.
- **Anzahl der Werte:** Die aktuelle RobiAPI speichert in einer Liste der
  Länge 10. **Mehr als 10 Werte führen beim Client zu einem `IndexError`**
  (W-01).

### 3.3 Befehlsübersicht

| Befehl | Parameter | Antwort | Realer Robi (DOC4) | RobiSim3D (SIM) |
|--------|-----------|---------|--------------------|-----------------|
| `drive` | `speed` | leer | ✔ | ✔ |
| `turn` | `speed` | leer | ✔ | ✔ |
| `setLeftDriveSpeed` | `speed` | leer | ✔ | ✔ |
| `setRightDriveSpeed` | `speed` | leer | ✔ | ✔ |
| `stop` | – | leer | ✔ | ✔ |
| `getDistSensorValues` | – | 10 Ganzzahlen | ✔ | ✔ |
| `setPatternLED` | `r c state` bzw. `r c color` | leer | ✔ | ✘ („keine Unterstützung“, DOC4 §3.2) |
| unbekannter Befehl | – | **keine Reaktion** laut DOC4 | – | ? |

### 3.4 Festgelegtes Emulatorverhalten vs. unbestätigtes Verhalten des Original-Robi

| Thema | RobiEmu (festgelegt, Prompt 025, umgesetzt in M7b) | Original-Robi / RobiSim3D |
|-------|----------------------------------------------------|---------------------------|
| Unbekannter oder fehlerhafter Request | `ProtocolError` → genau **eine leere Zeile**, protokolliert, keine Zustandsänderung (COM-08) | laut DOC4 „keine Reaktion“; dann bliebe die RobiAPI hängen (W-04). **Unbestätigt.** |
| Leere Zeile | keine Antwort (kein Request) | unbestätigt |
| Gross-/Kleinschreibung der Befehle | egal (COM-15) | unbestätigt |
| Geschwindigkeit `50.0`, `1e1`, ausserhalb ±100 | Dezimalzahl akzeptiert; Rundung (Python-`round`) und Begrenzung nur im Model (COM-16, MOT-06) | unbestätigt (die RobiAPI sendet `str(speed)`) |
| `NaN`, `Infinity`, fehlende/zusätzliche Parameter | `ProtocolError` (COM-16) | unbestätigt |
| `setPatternLED` dritter Parameter | `true`/`false` in beliebiger Schreibweise oder Ganzzahl; 0 = aus, sonst vorläufig an (LED-02) | DOC4 zeigt `true`; die RobiAPI sendet `True`/`False` bzw. eine Ganzzahl (`setPatternLEDColor`). Farbkodierung **unbekannt** (OQ-11). |
| Zeilenlänge > 1024 Bytes | `LineTooLongError`: vorangehende gültige Requests beantworten, dann Verbindung schliessen, Motoren stoppen (COM-14) | unbestätigt |
| CR/LF/CRLF, CRLF über Paketgrenzen | je genau eine Zeile (COM-07, ADR-16) | DOC4: „CR und/oder LF“ |
| Zweite gleichzeitige Verbindung | sofort geschlossen, protokolliert, bestehende Sitzung unberührt (COM-09, Prompt 028) | DOC4: nur eine Verbindung; Reaktion auf die zweite **unbestätigt** |
| Inaktivitäts-Timeout | 60 s, Reset nur bei vollständigem, nicht-leerem Request (COM-10) | „ca. 1 Minute“ (DOC4 §4.5); Reset-Regel **unbestätigt** |
| Verbindungsende (regulär, Abbruch, Timeout, Überlänge) | Motoren stoppen, Status `idle`, sofort neu verbindbar (COM-10, COM-11) | Motorverhalten **unbestätigt** |
| Client liest keine Antworten | Sende-Timeout 1 s, danach Verbindungsabbruch | unbestätigt |

Die Spalte „Original-Robi“ lässt sich nur mit RobiSim3D oder einem realen Robi
klären (OQ-16).

Encoder-Werte sind in der Hardware vorhanden (DOC4 §2.1.1). In API und
Protokoll gibt es aber **keinen** Befehl, um sie abzufragen (OQ-10).

## 4. Sensoren

### 4.1 Aktueller Robi (V4.1, DOC4 §2.1, Abbildung S. 5)

10 Werte, Index entspricht `readSensor(n)`:

```text
                 ┌── Stützrad (vorne) ──┐
          ↑ S2   │  S0 ●        ● S1    │   S3 ↑        S0, S1: Bodensensoren (Reflexion, nach unten)
      ↖ S4                                    S5 ↗      S2, S3: ToF nach vorne
   ← S6                                          S7 →   S4, S5: ToF diagonal vorne
  [Rad links]                              [Rad rechts] S6, S7: ToF seitlich
          ↓ S8                              S9 ↓        S8, S9: ToF nach hinten
```

| Index | Typ | Position / Richtung |
|-------|-----|---------------------|
| 0 | Reflexion (Boden) | vorne links, nach unten |
| 1 | Reflexion (Boden) | vorne rechts, nach unten |
| 2 | Time-of-Flight | vorne links, Blick nach vorne |
| 3 | Time-of-Flight | vorne rechts, Blick nach vorne |
| 4 | Time-of-Flight | vorne links, diagonal (↖) |
| 5 | Time-of-Flight | vorne rechts, diagonal (↗) |
| 6 | Time-of-Flight | links, seitlich (←) |
| 7 | Time-of-Flight | rechts, seitlich (→) |
| 8 | Time-of-Flight | hinten links, nach hinten |
| 9 | Time-of-Flight | hinten rechts, nach hinten |

- ToF: misst die Distanz zu einem Objekt „auf ein paar Millimeter genau“
  (DOC4 §2.1.2). **Semantik festgelegt (Prompt 006):** kleiner Wert = kleine
  Distanz (SEN-06). Einheit, Wertebereich und Wert ohne Objekt: PAR-01, PAR-02.
- Boden: misst die Helligkeit des Untergrunds. **Semantik festgelegt
  (Prompt 006):** < 400 hell, ≥ 400 dunkel, Grün = dunkel (SEN-07, SEN-08).
  Konkrete Werte: PAR-04.
- Die Front zeigt in der Abbildung nach oben (Stützrad-Seite). Ob „vorwärts“
  zur Stützrad-Seite zeigt, ist aus der Abbildung abgeleitet (ANN-03).

### 4.2 Älterer Robi (DOC1, Screenshot in AUF)

Runde Scheibe, 2 Bodensensoren (0, 1) und **14** Reflexlichtschranken (2–15)
an der Peripherie. Daraus ergeben sich **16 Werte**. Belegung laut DOC1 und
RP: vorne = 2, links = 4–6, rechts = 10–12. Je heller oder näher ein
Objekt, desto **höher** der Wert. Der Screenshot in AUF zeigt dieses Modell
(Sensoren 0–15, Bodenwerte 255, Peripheriewerte 0).

### 4.3 Verwendete Schwellwerte in den Steuerprogrammen

| Programm | Sensor(en) | Bedingung | Bedeutung laut Code/Kommentar |
|----------|-----------|-----------|-------------------------------|
| RP `anWand` | 2–15 | `> 100` | Hindernis (16-Sensor-Modell) |
| DOC4 `anWand` (Beispiel) | 2–9 | `> 100` | Hindernis |
| NB/NBA `anWand` | 2–9 | `< 100` | Hindernis (ToF: kleine Distanz) |
| NBA `fahrenUndVorHindernisWarten` | 3 | `> 400` | frei; `< 400` Hindernis |
| NB `hellemGegenstandFolgen` | 2, 3 | `< 450` stopp, `>= 500` fahren | Distanz |
| RP `hellemGegenstandFolgen`, `fahrenUndVorHindernisWarten` | 2 | `> 100` | Objekt vorhanden |
| NBA `einparken` | 6 | `> 400` Lücke beginnt, `< 400` Lücke endet | Distanz seitlich |
| RP `einparken` | 6 | `> 200` Lücke, `< 200` Ende | – |
| RP `einparken` | 2 | `< 100` | eingeparkt |
| NBA `einparken` | 2 | `<= 100` | eingeparkt |
| RP `wandFolgen` | 12 | `< 100` keine Wand | 16-Sensor-Modell |
| RP `distanzMessen` | 6, 7 | `< 100` | „seitlich vorne/hinten“ (16-Sensor-Modell) |
| RP/NBA/NB `kanteFolgenMitZweiSensoren` | 0, 1 | `< 400` = hell | Boden |
| NBA/NB `kanteFolgenMitEinemSensor` | 1 | `< 400` / `> 400` | Boden |
| NB `fahrenUeberStreifen` | 1 | `< 400` hell, `>= 400` dunkel | Boden |
| RP/DOC4 `kanteFolgenMitEinemSensor` | 0 | `> 100` = hell | Boden |
| RP `fahrenUeberStreifen` | 0 | `< 100` dunkel, `> 100` hell | Boden |
| DOC1 Sumpf | 0 | `<= 100` dunkel | Boden |

Die Schwellwerte sind uneinheitlich, siehe W-02 und W-03.

## 5. Motoren und Bewegung

- Zwei separat geregelte DC-Motoren (Differentialantrieb). Die
  Geschwindigkeit wird unabhängig von der Last gehalten (DOC4 §2.1.1).
- `speed ∈ [-100 .. 0 .. +100]` (DOC4 §3.2). Die physikalische Einheit ist
  nicht dokumentiert (OQ-06).
- Ebenfalls nicht dokumentiert: das Verhalten ausserhalb des Bereichs und das
  Beschleunigungsverhalten (OQ-06, OQ-07).
- Vorzeichen: `setLeftDriveSpeed(-5)` + `setRightDriveSpeed(10)` ergibt eine
  Linkskurve (DOC4 Kante folgen). Daraus folgt: positive Werte drehen das Rad
  vorwärts.
- Drehrichtung von `turn`: Laut RP `drehGeschwindigkeit` dreht ein positiver
  Wert nach **rechts**. NB `hellemGegenstandFolgen` deutet eher das Gegenteil
  an (W-06).
- Zeitangaben aus den Programmen (geeignet zur Kalibrierung):
  - RP `einparken`: `turn(100)` während 1200 ms ≈ 90° (Kommentar).
  - NBA `einparken`: `turn(50)` während 2250 ms (vermutlich ≈ 90°).
  - RP `achtFahren`: links 20 / rechts 2 bzw. umgekehrt, je 16 s pro Halbacht.
  - NBA `achtFahren`: 100 / 30 je 15,1 s pro Halbacht.
  - DOC4 6.1 (Gedankenaufgabe): 5 s pro Stundenabschnitt eines Kreises.
- Encoder: 528 Schritte pro Umdrehung (DOC4), beim älteren Robi 1088 (DOC1).

## 6. LEDs

- **Pattern-LEDs:** Matrix mit 4 Zeilen (`r` 0–3) × 3 Spalten (`c` 0–2), in
  der Abbildung rot (DOC4 §2.1.3).
- **Status-LEDs:** Battery (grün), Wifi (blau), Client (rot = keine
  Verbindung, blau = verbunden) (DOC4 §2.1.3, §4.5).
- `setPatternLEDColor` ist nicht dokumentiert. Die Farbkodierung der
  Ganzzahl ist unbekannt (OQ-11).

## 7. Nutzung der API durch die bestehenden Steuerprogramme

✔ = verwendet. Methoden, die nur `pass` enthalten, sind nicht aufgeführt.

| Programm (Quelle) | drive | turn | setL/R | stop | getDist | Sensoren | LED |
|-------------------|:-----:|:----:|:------:|:----:|:-------:|----------|:---:|
| planlosFahren (RP) | ✔ | ✔ | | ✔ | ✔ | 2–15 | |
| planlosFahren (NB) | ✔ | ✔ | | ✔ | ✔ | 2–9 | |
| planlosFahrenOptimiert / MitHaken (RP) | ✔ | ✔ | | ✔ | ✔ | 2–15 | |
| einparken (RP) | ✔ | ✔ | | ✔ | ✔ | 2, 6 | |
| einparken (NB/NBA) | ✔ | ✔ | | ✔ | ✔ | 2, 6 | |
| wandFolgen (RP) | | | ✔ | ✔ | ✔ | 12 | |
| distanzMessen (RP) | ✔ | | | ✔ | ✔ | 6, 7 | |
| kanteFolgenMitZweiSensoren (RP, NB/NBA) | ✔ | | ✔ | ✔ | ✔ | 0, 1 | |
| kanteFolgenMitEinemSensor (RP: S0, NB/NBA: S1) | | | ✔ | ✔ | ✔ | 0 bzw. 1 | |
| achtFahren (RP, NB/NBA) | | | ✔ | ✔ | | – | |
| fahrenUeberStreifen (RP: S0, NB: S1) | ✔ | | | ✔ | ✔ | 0 bzw. 1 | |
| hellemGegenstandFolgen (RP: S2, NB: S2+S3) | ✔ | ✔ (NB) | | ✔ | ✔ | 2, 3 | |
| fahrenUndVorHindernisWarten (RP: S2, NB/NBA: S3) | ✔ | | | ✔ | ✔ | 2 bzw. 3 | |
| pendeln (RP, NB/NBA) | ✔ | | | ✔ | | – | |

**Lastprofil:** Die Programme fragen in einer Schleife ab, entweder mit
`time.sleep(1/1000)` (RP) oder **ganz ohne Pause** (NBA, z. B.
`kanteFolgen*`, `achtFahren`, `fahrenUndVorHindernisWarten`). Pro
Schleifendurchlauf senden sie teils mehrere Befehle, auch wiederholt
denselben (z. B. `drive 100` bei jedem Durchlauf).

**Gemessen (Prompt 004, localhost, ohne Model):** Die Original-`RobiAPI` erreicht
ca. **49'000 Requests/s** (`drive`) bzw. **25'000 Requests/s**
(`getDistSensorValues`). Programme ohne Pause erzeugen also so viel Last, wie
der Server zulässt. Die frühere Schätzung „mehrere hundert bis tausend
Requests/s“ (Prompt 002) war zu tief (Review F-06).
