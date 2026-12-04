# Anforderungen an RobiEmu

> **Status:** Analyse (Prompt 002), noch nicht mit dem Benutzer abgestimmt.
> Anforderungen, die von offenen Fragen abhängen, sind unter „Bezug“
> markiert. Siehe [`open_questions.md`](open_questions.md). Details zur
> Schnittstelle stehen in [`robi_api.md`](robi_api.md).

## 1. Zweck und Kontext

RobiEmu ist eine **grafische Python-Anwendung**, die den Schulroboter Robi
der OST nachbildet. Damit lassen sich **bestehende Steuerprogramme ohne
realen Robi testen** (AUF). RobiEmu übernimmt die Server-Rolle des Robi.
Steuerprogramme verbinden sich über die bestehende `RobiAPI` per TCP.

```text
 Steuerprogramm ──RobiAPI/Verbindung──TCP──▶ RobiEmu ┬─ Protokoll-Server
 (Robi.py, Notebook)                                 ├─ Robotermodell (Motoren, Sensoren, LEDs, Encoder)
                                                     ├─ Simulationsumgebung (Boden, Hindernisse)
                                                     └─ Grafische Oberfläche (Anzeige, Interaktion)
```

## 2. Konventionen

**ID-Schema:** `<Bereich>-<Nr>`

| Präfix | Bereich |
|--------|---------|
| `GEN` | Allgemein / Aufgabenstellung |
| `MOT` | Motoren und Bewegungsverhalten |
| `SEN` | Sensoren |
| `LED` | LEDs |
| `ENC` | Encoder |
| `COM` | TCP-Kommunikationsprotokoll und API |
| `KOMP` | Kompatibilität mit bestehenden Steuerprogrammen |
| `ENV` | Simulationsumgebung |
| `UI` | Benutzeroberfläche |
| `NFR` | Nichtfunktionale Anforderungen |
| `TST` | Testing |
| `EVAL` | Bewertung und Abnahme |
| `ANN` | Annahme (muss bestätigt werden) |

**Typ:** **E** = explizit gefordert · **A** = abgeleitet (folgt zwingend
oder sehr naheliegend aus Quellen) · **O** = optional / Erweiterung
(nur nach Absprache).

**Quellen:** AUF, DOC4, DOC1, API, VB, SU, RP, NB, NBA, SIM, KURS
(`references/AI-Assisted-Programming.pdf`), P001/P002 (Prompts im
[Prompt-Tagebuch](prompt_diary.md)). Details: [robi_api.md](robi_api.md#quellen).

---

## 3. Funktionale Anforderungen

### 3.1 Allgemein (GEN)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| GEN-01 | E | RobiEmu ist eine grafische Python-Anwendung, die den Robi nachbildet. | AUF | OQ-17, OQ-18 |
| GEN-02 | E | Bestehende Steuerprogramme lassen sich mit RobiEmu ohne realen Robi testen. | AUF | KOMP-* |
| GEN-03 | E | RobiEmu unterstützt die komplette API mit den verfügbaren Befehlen (connect, disconnect, drive, stop, turn usw.). | AUF Anf. 4 | COM-* |
| GEN-04 | A | Das emulierte Robotermodell (Sensoranzahl, Form, Sensorbelegung) entspricht genau einer festgelegten Robi-Version. | W-01, W-07 | OQ-01 |

### 3.2 Motoren und Bewegungsverhalten (MOT)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| MOT-01 | E | Der Robi hat zwei separat ansteuerbare Antriebsräder (Differentialantrieb). | DOC4 §2.1.1 | |
| MOT-02 | E | `drive(speed)`: Beide Räder drehen mit gleicher Geschwindigkeit, der Robi fährt geradeaus (vorwärts bei positiv, rückwärts bei negativ). | DOC4 §2.1.1, §3.2 | |
| MOT-03 | E | `turn(speed)`: Die Räder drehen gleich schnell in entgegengesetzte Richtungen, der Robi dreht an Ort. | DOC4 §2.1.1, §3.2 | W-06 |
| MOT-04 | E | `setLeftDriveSpeed(speed)` / `setRightDriveSpeed(speed)` setzen das jeweilige Rad unabhängig. Unterschiedliche Geschwindigkeiten ergeben Kurven. | DOC4 §2.1.1, §3.2 | |
| MOT-05 | E | `stop()` stoppt beide Motoren. | DOC4 §3.2 | |
| MOT-06 | E | Gültiger Geschwindigkeitsbereich: `[-100 .. +100]`. | DOC4 §3.2 | OQ-07 |
| MOT-07 | A | Positive Radgeschwindigkeit bewegt das Rad vorwärts (z. B. L −5 / R +10 = Linkskurve). | DOC4 Kante folgen, RP | |
| MOT-08 | A | Die Geschwindigkeit ist geregelt, also unabhängig von der Last konstant. Eine Motorphysik (Drehmoment, Last) ist nicht nötig. | DOC4 §2.1.1 | |
| MOT-09 | A | Der Robi bewegt sich kinematisch korrekt für einen Differentialantrieb: Position und Orientierung ergeben sich aus beiden Radgeschwindigkeiten. | MOT-01..05 | |
| MOT-10 | A | Ein Motorbefehl wirkt, bis ein neuer Motorbefehl kommt (Zustand bleibt erhalten). | RP/NBA (Befehl einmal senden, dann warten) | |
| MOT-11 | A | Geschwindigkeits- und Drehraten-Skalierung ist so kalibriert, dass Zeitangaben der Programme plausible Bewegungen ergeben (z. B. `turn(100)` 1200 ms ≈ 90°). | RP `einparken`, NBA | OQ-06 |
| MOT-12 | A | Physikalische Parameter (Radabstand, Maximalgeschwindigkeit usw.) sind konfigurierbar. | fehlende Angaben | OQ-06 |

### 3.3 Sensoren (SEN)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| SEN-01 | E | Der Robi besitzt 8 Distanzsensoren (Time-of-Flight) an der Peripherie. | DOC4 §2.1.2 | W-01 |
| SEN-02 | E | Der Robi besitzt 2 nach unten gerichtete Bodensensoren (Helligkeit des Untergrunds). | DOC4 §2.1.2 | |
| SEN-03 | E | Sensornummerierung 0–9 gemäss DOC4 (0/1 Boden links/rechts, 2/3 vorne, 4/5 diagonal, 6/7 seitlich, 8/9 hinten). | DOC4 S. 5, §3.2 | W-08 |
| SEN-04 | E | `getDistSensorValues` liefert die aktuellen Werte aller Sensoren in einer Zeile. | DOC4 §3.2, Anhang A | COM-06 |
| SEN-05 | A | Distanzsensoren messen die Distanz zum nächsten Hindernis in Blickrichtung (Hindernisse, Wände). | DOC4 §2.1.2 | OQ-04, W-02 |
| SEN-06 | A | Distanzwerte sind Ganzzahlen. Kleiner Wert = nahes Objekt. Ohne Objekt in Reichweite wird ein definierter Maximalwert geliefert. | DOC4 §2.1.2, NB/NBA | W-02, OQ-04 |
| SEN-07 | A | Bodensensoren unterscheiden zuverlässig hell und dunkel, und zwar so, dass die Schwellwerte der massgebenden Programme funktionieren (z. B. 400). | DOC4 §2.1.2, NBA | W-03, OQ-05 |
| SEN-08 | E | Grüne Bodenmarkierungen werden von den Bodensensoren erkannt. | AUF Anf. 1 (abgeleitet aus dem Zweck) | OQ-05 |
| SEN-09 | E | Die Sensorwerte werden angezeigt. | AUF Anf. 3 | UI-03 |
| SEN-10 | A | Sensorwerte werden aus dem aktuellen Simulationszustand berechnet (Position, Orientierung, Umgebung). | GEN-02 | |

### 3.4 LEDs (LED)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| LED-01 | E | Pattern-LED-Matrix mit 4 Zeilen × 3 Spalten, einzeln schaltbar über `setPatternLED r c state`. | DOC4 §2.1.3, §3.2 | |
| LED-02 | A | `setPatternLED` akzeptiert als dritten Parameter `True`/`False`/`true`/`false` und Ganzzahlen (`setPatternLEDColor`). | API, DOC4 Anhang A | W-05, OQ-11 |
| LED-03 | O | Status-LEDs Battery, Wifi und Client darstellen (Client: rot = keine Verbindung, blau = verbunden). | DOC4 §2.1.3, §4.5 | OQ-11 |
| LED-04 | A | Der LED-Zustand wird in der GUI sichtbar gemacht (sonst ist der Befehl nicht überprüfbar). | GEN-03 | OQ-11 |

### 3.5 Encoder (ENC)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| ENC-01 | O | Je Rad einen Encoder simulieren, der pro Umdrehung um 528 Schritte zählt (vorwärts +, rückwärts −). | DOC4 §2.1.1 | OQ-10 |
| ENC-02 | O | Encoder-Stände in der GUI anzeigen. Keine Abfrage über das Protokoll, weil es in der API keinen Befehl dafür gibt. | API, DOC4 | OQ-10 |

### 3.6 TCP-Kommunikationsprotokoll (COM)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| COM-01 | E | RobiEmu ist TCP-Server, das Steuerprogramm ist Client. Der Server ist passiv und wartet auf Requests. | DOC4 Anhang A | |
| COM-02 | E | Ein Request ist eine Textzeile: Befehlsname, gefolgt von Parametern (durch Leerzeichen getrennt), abgeschlossen mit CR und/oder LF. | DOC4 Anhang A, API | |
| COM-03 | E | Jede Response ist genau eine Textzeile. Befehle ohne Rückgabewert werden mit einer leeren Zeile beantwortet. | DOC4 Anhang A | |
| COM-04 | A | Jede Response endet mit LF (`\n`), weil der Client bis LF liest. | VB `receive` | |
| COM-05 | E | Unterstützte Befehle: `drive`, `turn`, `setLeftDriveSpeed`, `setRightDriveSpeed`, `stop`, `getDistSensorValues`, `setPatternLED`. | API, DOC4 §3.2 | |
| COM-06 | A | `getDistSensorValues` antwortet mit genau so vielen Ganzzahlen, wie die Client-API speichern kann (aktuell 10), getrennt durch Leerzeichen. | API (`[0] * 10`, `int()`) | W-01 |
| COM-07 | A | Der Server puffert den Bytestrom zeilenweise: mehrere Requests pro Paket und auf mehrere Pakete verteilte Requests werden korrekt verarbeitet. | TCP-Eigenschaft, COM-02 | |
| COM-08 | A | Jeder Request wird beantwortet, auch ein unbekannter oder fehlerhafter. Sonst blockiert der Client für immer. | VB `receive` | W-04, OQ-12 |
| COM-09 | E | Höchstens eine Steuerverbindung gleichzeitig. | DOC4 §4.5, DOC1 | OQ-14 |
| COM-10 | E | Inaktive Verbindungen werden nach ca. 1 Minute getrennt. | DOC4 §4.5, DOC1 | OQ-15 |
| COM-11 | A | Nach dem Trennen (regulär oder durch Abbruch) ist RobiEmu ohne Neustart wieder für eine neue Verbindung bereit. | DOC4 §4.5, Testzyklus | |
| COM-12 | A | Der Port ist konfigurierbar und wird angezeigt. | DOC1, AUF Screenshot | OQ-08 |
| COM-13 | O | Protokollierung der Requests und Responses (Log-Ansicht bzw. Konsole) zur Fehlersuche. | API `protokollierung` (Analogie) | |

### 3.7 Kompatibilität mit bestehenden Steuerprogrammen (KOMP)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| KOMP-01 | E | Sämtliche Steuerprogramme aus dem ersten Jahr laufen auf RobiEmu. | AUF Anf. 4 | OQ-01 |
| KOMP-02 | A | Die Client-Klassen `RobiAPI`, `Verbindung` und `Sanduhr` funktionieren **unverändert**. Nur Hostname und Port werden angepasst. | AUF Anf. 4, DOC4 §3.2 | OQ-02 |
| KOMP-03 | A | Die Programme erzeugen in passenden Szenen das beabsichtigte Verhalten (z. B. Kante folgen, vor Hindernis warten, einparken). | AUF Zweck „testen“ | ENV-05, OQ-19 |
| KOMP-04 | A | Die exakte Formatierung der API wird akzeptiert: `\r\n`, Python-bool `True`/`False`, negative Zahlen. | API | |
| KOMP-05 | A | RobiEmu hält das Lastprofil der Programme aus (Polling ohne Pause, mehrere hundert bis tausend Requests/s), ohne dass GUI oder Simulation einfrieren. | NBA (Schleifen ohne `sleep`) | NFR-02 |

### 3.8 Simulationsumgebung (ENV)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| ENV-01 | E | Die Umgebung enthält Bodenmarkierungen in **grüner** Farbe, z. B. einen Zebrastreifen. | AUF Anf. 1 | |
| ENV-02 | E | Die Umgebung enthält ein oder mehrere Hindernisse in **lila** Farbe, z. B. einen Zylinder oder eine Mauer. | AUF Anf. 2 | |
| ENV-03 | A | Bodenmarkierungen und Hindernisse unterstützen mindestens die Formen Rechteck bzw. Streifen, Polygon und Kreis bzw. Zylinder. | AUF Screenshot (Polygone, Streifen, Kreis) | |
| ENV-04 | A | Hindernisse sind für die Distanzsensoren sichtbar, Bodenmarkierungen für die Bodensensoren. | SEN-05, SEN-08 | |
| ENV-05 | A | Es gibt Szenen bzw. Aufbauten für die Aufgaben der Programme aus OQ-01, z. B. Wand bzw. Spielfeldrand, Garage, Hell-Dunkel-Kante, Streifenmuster, Hindernis. | RP, NBA, DOC4 §6 | OQ-19 |
| ENV-06 | A | Hindernisse können während eines laufenden Programms entfernt oder verschoben werden („wartet, bis jemand das Hindernis entfernt“). | DOC4 §6.4, `fahrenUndVorHindernisWarten` | OQ-20 |
| ENV-07 | A | Der Robi kann nicht durch Hindernisse hindurchfahren. | Realitätsnähe | OQ-09 |
| ENV-08 | A | Die Simulation läuft in Echtzeit (1 s simuliert = 1 s Wanduhr), weil die Programme Wanduhr-Timer verwenden. | SU, RP/NBA `time.time_ns()` | NFR-03 |
| ENV-09 | O | Szenen speichern und laden. | RobiSim3D (DOC4 §2.2.2) | OQ-19 |

### 3.9 Benutzeroberfläche (UI)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| UI-01 | E | Grafische Darstellung des Robi und der Umgebung (Bodenmarkierungen grün, Hindernisse lila). | AUF | OQ-17 |
| UI-02 | A | Der Robi wird mit Position, Orientierung, Rädern und Sensoren dargestellt. Die Fahrtrichtung ist erkennbar. | AUF Screenshot | |
| UI-03 | E | Die aktuellen Sensorwerte werden angezeigt. | AUF Anf. 3 | OQ-21 |
| UI-04 | A | Verbindungszustand (z. B. `idle` / `in use`) und Port werden angezeigt. | AUF Screenshot, DOC1 | |
| UI-05 | A | Robi und Objekte lassen sich mit der Maus verschieben und drehen (Startposition einrichten). | DOC1, DOC4 §2.2.3, AUF Screenshot (Griffe) | OQ-20 |
| UI-06 | A | Die Simulation lässt sich in den Ausgangszustand zurücksetzen. | DOC4 §2.2.2 (Quickload, Analogie) | OQ-20 |
| UI-07 | A | Der Zustand der Pattern-LEDs wird angezeigt. | LED-04 | OQ-11 |
| UI-08 | O | Die gefahrene Spur (Trail) wird angezeigt. | DOC1, SIM `TrailsEnabled` | OQ-20 |
| UI-09 | O | Sensorstrahlen werden angezeigt. | DOC4 §2.2.1, SIM `ShowSensorLines` | OQ-20 |
| UI-10 | O | Aktuelle Motorgeschwindigkeiten und Encoder-Stände werden angezeigt. | ENC-02 | OQ-10 |
| UI-11 | A | Die GUI bleibt bedienbar, während ein Steuerprogramm verbunden ist. | KOMP-05 | NFR-02 |

---

## 4. Nichtfunktionale Anforderungen (NFR)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| NFR-01 | E | Implementierung in Python mit Type Hints und aussagekräftigen Docstrings. | AUF, P001 | OQ-22 |
| NFR-02 | A | Antwortzeit pro Request im Bereich weniger Millisekunden, damit Programme mit 1-ms-Takt flüssig laufen. Simulation, Server und GUI blockieren sich nicht gegenseitig. | RP (`sleep(1/1000)`), NBA | |
| NFR-03 | A | Simulation in Echtzeit mit stabiler, ausreichend feiner Zeitauflösung (z. B. ≥ 50 Hz Physik), damit Schwellwertübergänge (Kanten, Streifen) nicht übersprungen werden. | ENV-08, KOMP-03 | |
| NFR-04 | E | Modularer, verständlicher, wartbarer Code nach KISS, DRY und SRP. | P001, KURS | |
| NFR-05 | A | Die Business-Logik (Kinematik, Sensorberechnung, Protokoll-Parsing, Szenenmodell) ist von GUI und Netzwerk getrennt und ohne GUI testbar. | TST-01 (Doctests verlangt) | |
| NFR-06 | A | Robustheit: Fehlerhafte Requests, Verbindungsabbrüche oder abstürzende Clients bringen RobiEmu nicht zum Absturz. | COM-08, COM-11 | |
| NFR-07 | A | Einfacher Start (ein Befehl) und dokumentierte Installation, lauffähig auf der Vorführplattform. | AUF „vorgeführt“ | OQ-22 |
| NFR-08 | A | Mindestens Python 3.10, weil die Steuerprogramme `match` verwenden. Vorgeschlagen: 3.12 (venv, Notebooks). | RP/NBA, Notebook-Metadaten | OQ-22 |
| NFR-09 | A | Möglichst wenige Abhängigkeiten. Jede Drittbibliothek wird begründet. | NFR-07 | OQ-18 |

## 5. Testing (TST)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| TST-01 | E | Alle Funktionen und Methoden der Business-Logik haben Doctests. | AUF (Hinweis), P001 | |
| TST-02 | E | Jede Implementierung wird getestet und überprüft. Testergebnisse werden nicht erfunden. | P001 | |
| TST-03 | A | Protokoll-Integrationstests mit der **originalen** `RobiAPI`/`Verbindung` gegen den laufenden RobiEmu-Server. | KOMP-02 | |
| TST-04 | A | End-to-End-Abnahmetests: Die massgebenden Steuerprogramme laufen in ihren Szenen. Das Ergebnis wird beobachtet und protokolliert (manuell bzw. teilautomatisiert). | KOMP-01, KOMP-03 | OQ-01 |
| TST-05 | A | Grenzfälle werden getestet: Geschwindigkeit ausserhalb des Bereichs, unbekannte Befehle, fragmentierte bzw. gebündelte Requests, zweite Verbindung, Verbindungsabbruch. | COM-07..11 | |

## 6. Bewertung und Abnahme (EVAL)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| EVAL-01 | E | Fertigstellung spätestens Ende Semester, Vorführung beim Dozenten. | AUF | OQ-23 |
| EVAL-02 | E | Bewertung: Funktionsfähigkeit 30 %, Funktionsumfang 20 %. | AUF | |
| EVAL-03 | E | Bewertung: Dokumentation der Problemzerlegung bzw. des Top-down-Entwurfs 25 %. | AUF, KURS Kap. 6 | OQ-24 |
| EVAL-04 | E | Bewertung: Prompt-Tagebuch 25 %. Es dokumentiert, wo die KI geholfen hat, wo sie versagt bzw. halluziniert hat und wie Prompts angepasst werden mussten. | AUF, P001 | |
| EVAL-05 | A | Vorgehen gemäss Kurs: zuerst Top-down-Entwurf (Funktionen identifizieren), dann Bottom-up-Implementierung kleiner Funktionen (10–20 Zeilen) mit Doctests. | KURS Kap. 6, 9 | |

## 7. Annahmen (zu bestätigen)

Die Annahmen sind **nicht** festgelegt. Sie dienen als Vorschlag für die
Klärung der offenen Fragen.

| ID | Annahme | Begründung | Bezug |
|----|---------|------------|-------|
| ANN-01 | Emuliert wird der Robi V4.1 (10 Sensoren, ToF). | passt zu RobiAPI und NBA | W-01, OQ-01 |
| ANN-02 | Steuerprogramme werden ausser bei Host und Port nicht angepasst. | AUF Anf. 4 | OQ-02 |
| ANN-03 | „Vorwärts“ zeigt zur Seite mit den Sensoren 2/3 (Stützrad-Seite). | DOC4 S. 5 (Pfeile) | |
| ANN-04 | Distanzwerte in mm, kein Rauschen. | DOC4 „auf ein paar Millimeter genau“ | OQ-04 |
| ANN-05 | Boden: hell → kleiner Wert, dunkel bzw. grün → grosser Wert, Schwelle 400. | NBA | W-03, OQ-05 |
| ANN-06 | `turn(+)` dreht im Uhrzeigersinn. | RP `drehGeschwindigkeit` | W-06 |
| ANN-07 | 2D-Draufsicht, ein Robi, Standard-Port 3000. | AUF Screenshot, NBA (`localhost:3000`) | OQ-03, OQ-08, OQ-17 |

## 8. Fehlende Informationen (Zusammenfassung)

- Physikalische Masse des Robi V4.1 (Abmessungen, Radabstand, Raddurchmesser,
  Sensorpositionen) und Maximalgeschwindigkeit → OQ-06
- Wertebereiche und Kennlinien der Distanz- und Bodensensoren → OQ-04, OQ-05
- Reaktion des Robi auf ungültige Requests und Werte ausserhalb des Bereichs → W-04, OQ-07, OQ-12
- Farbkodierung von `setPatternLEDColor` → OQ-11
- Liste der massgebenden Steuerprogramme → OQ-01
- Vorgaben zu GUI-Technologie, Plattform und Abgabeform → OQ-18, OQ-22 bis OQ-24
