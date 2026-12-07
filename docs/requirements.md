# Anforderungen an RobiEmu

> **Status:** Analyse (Prompt 002). Teilweise abgestimmt in Prompt 005:
> Robi V4.1 (W-01), Kompatibilitätsbasis (OQ-01/OQ-02), COM-07/COM-08,
> Performance-Abnahmekriterien (NFR-02, NFR-03, NFR-10, NFR-11).
> Prompt 006: Sensorsemantik (SEN-06…08), physikalische Parameter getrennt
> ausgewiesen (§7, PAR-xx), Zeilenlänge (COM-14).
> Prompt 013: Entscheide für M3/M4 zu Drehsinn (MOT-13), Parametern (MOT-12),
> Bewegungsverhalten (MOT-06, MOT-08), Kollision (ENV-07) und Encodern (ENC-01/02);
> Abgrenzung bestätigt/zu validieren in §7.1.
> Prompt 015: Entscheide für M4 (Kollision, ADR-11 freigegeben): ENV-07,
> ENV-10, ENV-11, ENC-03.
> Prompt 016: ADR-11 angepasst (Kollisionskreis um die Gehäusemitte, im Profil
> definiert, umschliesst Kontur und Räder); M4 umgesetzt.
> Prompt 019: M5 (Sensoren) mit vorläufigen Kennlinienwerten (PAR-01…05),
> neu SEN-11, SEN-12.
> Prompt 020: ENV-12 (Randwände nach manueller Überlappung, für M11, aus F-25).
> Prompt 025: Protokollentscheide W-04, W-05, OQ-11…13, OQ-28 (COM-08, COM-14,
> COM-15, COM-16, LED-02); M7a/M7b umgesetzt.
> Prompt 028: Sitzungsentscheide OQ-08, OQ-14, OQ-15 (COM-09…12); M8 umgesetzt.
> NFR-02 gemessen: für Sensorabfragen **nicht erfüllt** (siehe
> [`performance.md`](performance.md)).
> Prompt 029: M8.1 (Sensor-Cache, exakte Vorfilter, F-20, F-30), R4 N = 4,
> OQ-27 entschieden. NFR-02 **erfüllt**, M8 abgeschlossen. Korrektur: Die
> M8-Messwerte entstanden unter Fremdlast (performance.md §1).
> Prompt 031: M9 (Web-Controller, WebSocket-Vertrag, SVG-Darstellung).
> OQ-25 entschieden (UI-12), in Prompt 037 um die Sperre von `setPatternLED` ergänzt. F-29 behoben (strikte Zahlen im Model). UI-01,
> UI-02 und UI-09 umgesetzt, UI-04 teilweise (Status, Port ab M10).
> Prompt 040: M10 (ein Startbefehl für Webapp, Echtzeit-Simulation und TCP-Server;
> Broadcast 30 Hz). NFR-02, NFR-03 und NFR-10 **gleichzeitig erfüllt** (performance.md §3).
> UI-04 umgesetzt. F-15, F-32, F-33, F-35 und F-36 behoben.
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
| `PAR` | Physikalischer Parameter (konfigurierbar, am Originalsimulator zu validieren) |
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
| GEN-04 | E | Das emulierte Robotermodell ist der **Robi V4.1 (Python) mit 10 Sensoren** (Sensoranzahl, Form, Sensorbelegung gemäss DOC4). Die ältere Version mit 16 Sensoren muss vorerst nicht unterstützt werden. | Entscheid Prompt 005 (W-01) | – |

### 3.2 Motoren und Bewegungsverhalten (MOT)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| MOT-01 | E | Der Robi hat zwei separat ansteuerbare Antriebsräder (Differentialantrieb). | DOC4 §2.1.1 | |
| MOT-02 | E | `drive(speed)`: Beide Räder drehen mit gleicher Geschwindigkeit, der Robi fährt geradeaus (vorwärts bei positiv, rückwärts bei negativ). | DOC4 §2.1.1, §3.2 | |
| MOT-03 | E | `turn(speed)`: Die Räder drehen gleich schnell in entgegengesetzte Richtungen, der Robi dreht an Ort. | DOC4 §2.1.1, §3.2 | W-06 |
| MOT-04 | E | `setLeftDriveSpeed(speed)` / `setRightDriveSpeed(speed)` setzen das jeweilige Rad unabhängig. Unterschiedliche Geschwindigkeiten ergeben Kurven. | DOC4 §2.1.1, §3.2 | |
| MOT-05 | E | `stop()` stoppt beide Motoren. | DOC4 §3.2 | |
| MOT-06 | E | Gültiger Geschwindigkeitsbereich: `[-100 .. +100]`. Werte ausserhalb werden auf diesen Bereich **begrenzt**. | DOC4 §3.2, Entscheid Prompt 013 (OQ-07) | – |
| MOT-07 | A | Positive Radgeschwindigkeit bewegt das Rad vorwärts (z. B. L −5 / R +10 = Linkskurve). | DOC4 Kante folgen, RP | |
| MOT-08 | E | Motor-Sollwerte werden **unmittelbar** übernommen: keine Beschleunigungsrampe, keine elektrische Motorphysik (Drehmoment, Last). Die Geschwindigkeit ist geregelt (lastunabhängig). | DOC4 §2.1.1, Entscheid Prompt 013 (OQ-07) | – |
| MOT-09 | A | Der Robi bewegt sich kinematisch korrekt für einen Differentialantrieb: Position und Orientierung ergeben sich aus beiden Radgeschwindigkeiten. | MOT-01..05 | |
| MOT-10 | A | Ein Motorbefehl wirkt, bis ein neuer Motorbefehl kommt (Zustand bleibt erhalten). | RP/NBA (Befehl einmal senden, dann warten) | |
| MOT-11 | A | Geschwindigkeits- und Drehraten-Skalierung ist so kalibriert, dass Zeitangaben der Programme plausible Bewegungen ergeben. **Vorläufige Kalibrierung:** `turn(50)` während 2250 ms ≈ 90° (NBA `einparken`) ergibt bei linearer Skalierung ω_max ≈ 1.396 rad/s (80 °/s) bei `turn(100)`. | NBA `einparken`, Entscheid Prompt 013 | PAR-07 |
| MOT-12 | E | **Sämtliche** physikalischen Parameter sind konfigurierbar (`RobotProfile`): Abmessungen, Radabstand, Raddurchmesser, maximale Radgeschwindigkeit, Sensorpositionen. Vorläufige Werte sind als Annahmen gekennzeichnet und begründet. | Entscheid Prompt 013 (OQ-06) | PAR-06, PAR-07 |
| MOT-13 | E | `turn(+speed)` dreht den Robi **vorläufig im Uhrzeigersinn** (von oben gesehen). Der Drehsinn der RobiAPI ist unabhängig vom mathematischen Koordinatensystem des Models (ADR-15); die Umrechnung erfolgt in `model.robot`. Das Vorzeichen ist im `RobotProfile` konfigurierbar. | RP `drehGeschwindigkeit`, Entscheid Prompt 013 (W-06) | PAR-09 |

### 3.3 Sensoren (SEN)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| SEN-01 | E | Der Robi besitzt 8 Distanzsensoren (Time-of-Flight) an der Peripherie. | DOC4 §2.1.2 | W-01 |
| SEN-02 | E | Der Robi besitzt 2 nach unten gerichtete Bodensensoren (Helligkeit des Untergrunds). | DOC4 §2.1.2 | |
| SEN-03 | E | Sensornummerierung 0–9 gemäss DOC4 (0/1 Boden links/rechts, 2/3 vorne, 4/5 diagonal, 6/7 seitlich, 8/9 hinten). | DOC4 S. 5, §3.2 | W-08 |
| SEN-04 | E | `getDistSensorValues` liefert die aktuellen Werte aller Sensoren in einer Zeile. | DOC4 §3.2, Anhang A | COM-06 |
| SEN-05 | A | Distanzsensoren messen die Distanz zum nächsten Hindernis in Blickrichtung (Hindernisse, Wände). | DOC4 §2.1.2 | PAR-01…03 |
| SEN-06 | E | Distanzwerte sind Ganzzahlen mit **ToF-Semantik gemäss Robi V4.1**: kleiner Wert = kleine Distanz zum Hindernis, grosser Wert = grosse Distanz (monoton steigend). Ohne Objekt in Reichweite wird ein konfigurierbarer Maximalwert geliefert. | DOC4 §2.1.2, NBA, Entscheid Prompt 006 (W-02) | PAR-01…03 |
| SEN-07 | E | Semantik der Bodensensoren gemäss `RobiV0_Abgabe.ipynb`: Werte **unter 400 = heller** Untergrund, Werte **ab 400 = dunkler** Untergrund. Konkrete Werte und Kennlinie sind konfigurierbar. | DOC4 §2.1.2, NBA, Entscheid Prompt 006 (W-03) | PAR-04, PAR-05 |
| SEN-08 | E | Grüne Bodenmarkierungen werden von den Bodensensoren als **dunkel** erkannt (Wert ≥ 400). | AUF Anf. 1, Entscheid Prompt 006 (W-03) | PAR-04 |
| SEN-09 | E | Die Sensorwerte werden angezeigt. | AUF Anf. 3 | UI-03 |
| SEN-10 | A | Sensorwerte werden aus dem aktuellen Simulationszustand berechnet (Position, Orientierung, Umgebung). | GEN-02 | |
| SEN-11 | E | Liegt der Ursprung eines Distanzsensors **in oder auf** einem Hindernis, liefert er den **minimalen** Distanzwert (Distanz 0), nicht die Distanz zum Austrittspunkt. Bodenmarkierungen und der Robi selbst sind keine Hindernisse für die Distanzmessung; aktivierte Randwände schon. | Entscheid Prompt 019 | PAR-01 |
| SEN-12 | E | `read_all_sensors()` liefert für V4.1 genau **zehn Ganzzahlen** in der Reihenfolge der Sensorindizes 0–9, unabhängig von der Reihenfolge der Montagepunkte im Profil. | Entscheid Prompt 019, COM-06 | – |

### 3.4 LEDs (LED)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| LED-01 | E | Pattern-LED-Matrix mit 4 Zeilen × 3 Spalten, einzeln schaltbar über `setPatternLED r c state`. | DOC4 §2.1.3, §3.2 | |
| LED-02 | E | `setPatternLED` akzeptiert als dritten Parameter `True`/`False` in **beliebiger Gross-/Kleinschreibung** sowie **Ganzzahlen** (`setPatternLEDColor`): 0 = aus, jede andere Ganzzahl = **vorläufig an**. Die tatsächliche Farbkodierung bleibt offen. Intern ist der Zustand `bool` (F-22). | API, DOC4 Anhang A, Entscheid Prompt 025 (W-05, OQ-11) | OQ-11 |
| LED-03 | O | Status-LEDs Battery, Wifi und Client darstellen (Client: rot = keine Verbindung, blau = verbunden). | DOC4 §2.1.3, §4.5 | OQ-11 |
| LED-04 | A | Der LED-Zustand wird in der GUI sichtbar gemacht (sonst ist der Befehl nicht überprüfbar). | GEN-03 | OQ-11 |

### 3.5 Encoder (ENC)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| ENC-01 | E | Je Rad einen Encoder simulieren. Auflösung gemäss V4.1-Referenz: **528 Schritte pro Umdrehung**. Vorzeichen entsprechend der tatsächlichen Radbewegung (vorwärts +, rückwärts −). | DOC4 §2.1.1, Entscheid Prompt 013 (OQ-10) | – |
| ENC-02 | E | Encoder-Stände später in der View anzeigen (M11). Keine Abfrage über das Protokoll, weil es in der API keinen Befehl dafür gibt. | API, DOC4, Entscheid Prompt 013 (OQ-10) | – |
| ENC-03 | E | Encoder zählen die **tatsächlich ausgeführte** Radbewegung. Bei vollständig blockierter Bewegung entstehen **keine** zusätzlichen Encoder-Schritte (trotz Sollwert ≠ 0). | Entscheid Prompt 015 | ENV-07 |

### 3.6 TCP-Kommunikationsprotokoll (COM)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| COM-01 | E | RobiEmu ist TCP-Server, das Steuerprogramm ist Client. Der Server ist passiv und wartet auf Requests. | DOC4 Anhang A | |
| COM-02 | E | Ein Request ist eine Textzeile: Befehlsname, gefolgt von Parametern (durch Leerzeichen getrennt), abgeschlossen mit CR und/oder LF. | DOC4 Anhang A, API | |
| COM-03 | E | Jede Response ist genau eine Textzeile. Befehle ohne Rückgabewert werden mit einer leeren Zeile beantwortet. | DOC4 Anhang A | |
| COM-04 | A | Jede Response endet mit LF (`\n`), weil der Client bis LF liest. | VB `receive` | |
| COM-05 | E | Unterstützte Befehle: `drive`, `turn`, `setLeftDriveSpeed`, `setRightDriveSpeed`, `stop`, `getDistSensorValues`, `setPatternLED`. | API, DOC4 §3.2 | |
| COM-06 | A | `getDistSensorValues` antwortet mit genau so vielen Ganzzahlen, wie die Client-API speichern kann (Robi V4.1: 10), getrennt durch Leerzeichen. | API (`[0] * 10`, `int()`), Prompt 005 | – |
| COM-07 | E | Der Server puffert den Bytestrom zeilenweise: mehrere Requests pro Paket und auf mehrere Pakete verteilte Requests werden korrekt verarbeitet. CR, LF und CRLF beenden je **genau eine** Zeile, auch wenn CR und LF in verschiedenen TCP-Paketen ankommen. | TCP-Eigenschaft, COM-02, Entscheid Prompt 005 (F-05) | |
| COM-08 | E | Jeder **nicht-leere** Request wird mit genau einer Zeile beantwortet. **Unbekannte und fehlerhafte** Requests ergeben `ProtocolError` und werden mit **genau einer leeren Zeile** beantwortet; der Fehler wird protokolliert, der Zustand bleibt unverändert (W-04, Prompt 025). **Leere Zeilen** sind keine Requests und werden **nicht** beantwortet. Einzige Ausnahme von „eine Antwort pro Request“: überlange Zeilen (COM-14). | VB `receive`, Entscheide Prompt 005/025 | OQ-12 |
| COM-09 | E | Höchstens eine Steuerverbindung gleichzeitig. Weitere Verbindungen werden **sofort geschlossen** und protokolliert. Sie verändern weder Verbindungsstatus noch Motor-Sollwerte der bestehenden Sitzung. Prüfen und Belegen erfolgen ohne `await` (R2). Umgesetzt in M8. | DOC4 §4.5, DOC1, Entscheid Prompt 028 (OQ-14) | – |
| COM-10 | E | Inaktive Verbindungen werden nach **60 s** (konfigurierbar, `--tcp-timeout`) getrennt. Der Timer startet beim Verbindungsaufbau und wird **nur bei jedem vollständigen, nicht-leeren Request** zurückgesetzt, gültig oder ungültig. Leere Zeilen, unvollständige Fragmente und das Senden von Antworten setzen ihn nicht zurück. Regulärer Disconnect, Verbindungsabbruch, Timeout und Überlänge führen zu Motorstopp und Status `idle`. Umgesetzt in M8. | DOC4 §4.5, DOC1, Entscheid Prompt 028 (OQ-15) | – |
| COM-11 | A | Nach dem Trennen (regulär oder durch Abbruch) ist RobiEmu ohne Neustart wieder für eine neue Verbindung bereit. Umgesetzt in M8 (getestet: 50 Verbindungen direkt nacheinander). | DOC4 §4.5, Testzyklus | |
| COM-12 | A | Adresse standardmässig `127.0.0.1`, Port standardmässig **3000**, konfigurierbar (`--tcp-port`). Port 0 lässt das Betriebssystem einen freien Port wählen, der tatsächlich gebundene Port ist abfragbar und wird beim Start ausgegeben. Anzeige in der GUI folgt in M11. | DOC1, AUF Screenshot, Entscheid Prompt 028 (OQ-08) | – |
| COM-13 | O | Protokollierung der Requests und Responses (Log-Ansicht bzw. Konsole) zur Fehlersuche. M8: Logger `robiemu.tcp` (Standardbibliothek). Verbindungen, Abweisungen, Fehler und ungültige Requests auf INFO/WARNING, jeder Request mit Antwort auf DEBUG. | API `protokollierung` (Analogie) | |
| COM-14 | E | Maximale Länge einer Request-Zeile bzw. des unvollständigen Rests: **1024 Bytes ohne Zeilenende** (konfigurierbar). Bei Überschreitung: `LineTooLongError`. Gültige Zeilen **davor** im selben Datenblock werden noch beantwortet. Die überlange Zeile erhält **keine** Antwort; der Server verwirft den Puffer, protokolliert den Fehler, stoppt die Motoren und schliesst die Verbindung (Umsetzung M8). | Entscheid Prompt 025 (OQ-28), ADR-16 | – |
| COM-15 | E | Befehlsnamen werden **unabhängig von Gross- und Kleinschreibung** akzeptiert (z. B. `DRIVE 10`). | Entscheid Prompt 025 (OQ-13) | – |
| COM-16 | E | Parameterregeln: zusätzlicher Leerraum wird toleriert. Geschwindigkeiten sind Dezimalzahlen (`50`, `-10`, `50.0`, `1e1`); Begrenzung auf [-100, 100] und Rundung erfolgen **nur** im Model (MOT-06, Python-`round`). LED-Indizes sind Ganzzahlen (Zeile 0–3, Spalte 0–2). Fehlende, zusätzliche oder ungültige Parameter sowie `NaN`, `Infinity` und nicht darstellbare Zahlen ergeben `ProtocolError`. | Entscheid Prompt 025 (OQ-12) | COM-08 |

### 3.7 Kompatibilität mit bestehenden Steuerprogrammen (KOMP)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| KOMP-01 | E | Sämtliche Steuerprogramme aus dem ersten Jahr laufen auf RobiEmu. **Primäre Grundlage:** die Steuerprogramme aus `RobiV0_Abgabe.ipynb` (NBA). Die endgültige Liste der abzunehmenden Programme wird separat festgelegt. | AUF Anf. 4, Entscheid Prompt 005 | OQ-01 |
| KOMP-02 | A | Die Client-Klassen `RobiAPI`, `Verbindung` und `Sanduhr` funktionieren **unverändert**. Nur Hostname und Port werden angepasst. Primäre Grundlage ist die **originale `RobiAPI.py`**. | AUF Anf. 4, DOC4 §3.2, Entscheid Prompt 005 | – |
| KOMP-03 | A | Die Programme erzeugen in passenden Szenen das beabsichtigte Verhalten (z. B. Kante folgen, vor Hindernis warten, einparken). | AUF Zweck „testen“ | ENV-05, OQ-19 |
| KOMP-04 | A | Die exakte Formatierung der API wird akzeptiert: `\r\n`, Python-bool `True`/`False`, negative Zahlen. | API | |
| KOMP-05 | A | RobiEmu hält das Lastprofil der Programme aus, ohne dass GUI oder Simulation einfrieren. Programme mit Polling ohne Pause können lokal mehr als 25'000 Requests/s erzeugen (gemessene Basislinie ohne Model, Prompt 004). Dann begrenzt der Server die Rate; NFR-02/03/10 müssen trotzdem erfüllt sein. | NBA (Schleifen ohne `sleep`), Messung Prompt 004 | NFR-02, NFR-03, NFR-10 |

### 3.8 Simulationsumgebung (ENV)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| ENV-01 | E | Die Umgebung enthält Bodenmarkierungen in **grüner** Farbe, z. B. einen Zebrastreifen. | AUF Anf. 1 | |
| ENV-02 | E | Die Umgebung enthält ein oder mehrere Hindernisse in **lila** Farbe, z. B. einen Zylinder oder eine Mauer. | AUF Anf. 2 | |
| ENV-03 | A | Bodenmarkierungen und Hindernisse unterstützen mindestens die Formen Rechteck bzw. Streifen, Polygon und Kreis bzw. Zylinder. | AUF Screenshot (Polygone, Streifen, Kreis) | |
| ENV-04 | A | Hindernisse sind für die Distanzsensoren sichtbar, Bodenmarkierungen für die Bodensensoren. | SEN-05, SEN-08 | |
| ENV-05 | A | Es gibt Szenen bzw. Aufbauten für die Aufgaben der Programme aus OQ-01, z. B. Wand bzw. Spielfeldrand, Garage, Hell-Dunkel-Kante, Streifenmuster, Hindernis. | RP, NBA, DOC4 §6 | OQ-19 |
| ENV-06 | A | Hindernisse können während eines laufenden Programms entfernt oder verschoben werden („wartet, bis jemand das Hindernis entfernt“). | DOC4 §6.4, `fahrenUndVorHindernisWarten` | OQ-20 |
| ENV-07 | E | Der Robi kann nicht durch Hindernisse und Wände hindurchfahren. Für die Kollision wird er als **Kreis** angenähert. **Mittelpunkt und Radius sind im `RobotProfile` definiert**: der Mittelpunkt liegt in der **Gehäusemitte** (V4.1: 0.04 m vor der Achse), der Radius umschliesst die **vollständige Kontur und beide Räder** (ADR-11, F-23). Der Ursprung der Kinematik bleibt die Achsmitte; der versetzte Mittelpunkt wird auch bei **Drehungen an Ort** berücksichtigt. Bei einer Kollision wird die Bewegung am Kontaktpunkt **blockiert**, die **Motor-Sollwerte bleiben erhalten**. Rückwärtsfahren und Drehen an Ort bleiben möglich, solange sie den Kreis nicht in ein Hindernis führen. Reine Berührung ist keine Kollision; Bodenmarkierungen verursachen keine Kollision. | Entscheide Prompt 013/015/016 (OQ-09) | ADR-11 |
| ENV-10 | E | Dünne Hindernisse dürfen innerhalb eines Simulationsschritts **nicht übersprungen** werden (kein „Tunneln“), unabhängig von Geschwindigkeit und Zeitschritt. | Entscheid Prompt 015 | ADR-11 |
| ENV-11 | E | Entsteht durch manuelle Szenenbearbeitung (Verschieben/Drehen von Robi oder Hindernis) eine Überlappung, muss sich der Robi **wieder aus der Kollision herausbewegen** können: Bewegungen, die die Überlappung nicht vergrössern, werden ausgeführt. | Entscheid Prompt 015 | ADR-11, ENV-06 |
| ENV-12 | E | Bei **aktivierten Randwänden** darf der Robi nach einer **manuell verursachten Überlappung** das Spielfeld **nicht durch die Randwand verlassen**. Umsetzung in **M11** (manuelle Szenenbearbeitung); der Kollisionsalgorithmus bleibt vorerst unverändert (Prompt 020). | Entscheid Prompt 020 (F-25) | ENV-11, ADR-11, `collision_model.md` §2.6 |
| ENV-08 | A | Die Simulation läuft in Echtzeit (1 s simuliert = 1 s Wanduhr), weil die Programme Wanduhr-Timer verwenden. | SU, RP/NBA `time.time_ns()` | NFR-03 |
| ENV-09 | O | Szenen speichern und laden. | RobiSim3D (DOC4 §2.2.2) | OQ-19 |

### 3.9 Benutzeroberfläche (UI)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| UI-01 | E | Grafische Darstellung des Robi und der Umgebung (Bodenmarkierungen grün, Hindernisse lila). **Umgesetzt in M9** (SVG, Farben aus der Szene, Stapelreihenfolge der Markierungen, Randwände gemäss `arena.walls`). | AUF | OQ-17 |
| UI-02 | A | Der Robi wird mit Position, Orientierung, Rädern und Sensoren dargestellt. Die Fahrtrichtung ist erkennbar. **Umgesetzt in M9** (Kontur, 2 Räder, Richtungspfeil, 2 Boden- und 8 Distanzsensoren mit Nummer, Kollisionskreis). | AUF Screenshot | |
| UI-03 | E | Die aktuellen Sensorwerte werden angezeigt. | AUF Anf. 3 | OQ-21 |
| UI-04 | A | Verbindungszustand (z. B. `idle` / `in use`) und Port werden angezeigt. **M9:** Status in der Kopfzeile; solange im Webserver kein TCP-Server läuft, steht dort „TCP-Server nicht gestartet“. **Umgesetzt in M10:** „TCP host:port · idle“ bzw. „· in use (Peer)“ mit dem tatsächlich gebundenen Port (auch bei Port 0). | AUF Screenshot, DOC1 | |
| UI-05 | A | Robi und Objekte lassen sich mit der Maus verschieben und drehen (Startposition einrichten). | DOC1, DOC4 §2.2.3, AUF Screenshot (Griffe) | OQ-20 |
| UI-06 | A | Die Simulation lässt sich in den Ausgangszustand zurücksetzen. | DOC4 §2.2.2 (Quickload, Analogie) | OQ-20 |
| UI-07 | A | Der Zustand der Pattern-LEDs wird angezeigt. | LED-04 | OQ-11 |
| UI-08 | O | Die gefahrene Spur (Trail) wird angezeigt. | DOC1, SIM `TrailsEnabled` | OQ-20 |
| UI-09 | O | Sensorstrahlen werden angezeigt. **Umgesetzt in M9:** bis zum geometrischen Trefferpunkt bzw. Ende des Messbereichs; Sensor im Hindernis ohne Strahl, rot markiert (SEN-11). | DOC4 §2.2.1, SIM `ShowSensorLines` | OQ-20 |
| UI-10 | O | Aktuelle Motorgeschwindigkeiten und Encoder-Stände werden angezeigt. | ENC-02 | OQ-10 |
| UI-11 | A | Die GUI bleibt bedienbar, während ein Steuerprogramm verbunden ist. | KOMP-05 | NFR-02 |
| UI-12 | E | Solange ein TCP-Client verbunden ist, hat das Steuerprogramm die Hoheit über Motoren und Pattern-LEDs: Die manuellen Befehle `drive`, `turn`, `setLeftDriveSpeed`, `setRightDriveSpeed` und `setPatternLED` aus dem Web-UI sind gesperrt (serverseitig, ohne `await` zwischen Statusprüfung und Ausführung, R1). `stop` ist jederzeit erlaubt, setzt nur die aktuellen Motorbefehle zurück und sperrt spätere TCP-Befehle nicht. Sensorabfragen (Snapshot), Szenenbearbeitung, Positionieren des Robi, Pause, Reset und Szenenwechsel bleiben erlaubt. Die Sperre endet mit der Verbindung. **Umgesetzt in M9.** | Entscheide Prompt 031 und 037 | OQ-25 |

---

## 4. Nichtfunktionale Anforderungen (NFR)

| ID | Typ | Anforderung | Quelle | Bezug |
|----|-----|-------------|--------|-------|
| NFR-01 | E | Implementierung in Python mit Type Hints und aussagekräftigen Docstrings. | AUF, P001 | OQ-22 |
| NFR-02 | E | **Abnahmekriterium:** TCP-Antwortzeit **Median < 1 ms, p99 < 5 ms**, gemessen bei gleichzeitig laufender Simulation. Simulation, Server und GUI blockieren sich nicht gegenseitig. **Stand M8 (Prompt 028, headless):** `getDistSensorValues` gemessen mit Median 1,18–1,30 ms. Diese Messung entstand unter Fremdlast (Korrektur Prompt 029). **Stand M8.1 (Prompt 029, ohne Fremdlast, 2 Läufe): erfüllt.** Alle Einzel-Request-Szenarien liegen bei Median ≤ 0,33 ms und p99 ≤ 0,76 ms, auch bei Trefferquote 0 % (Abfragen im 10-ms-Takt). Vorher-Stand ohne Fremdlast: Dauerabfragen 0,89–0,93 ms, 10-ms-Takt 1,03 ms ([`performance.md`](performance.md) §2). **Stand M10 (Prompt 040, kombiniert mit Webapp, Broadcast 30 Hz und echtem Browser, 9 Szenarien, 2 Durchläufe): erfüllt.** Median 0,022–0,639 ms, p99 0,106–2,382 ms (Höchstwerte im 10-ms-Takt bzw. gepipelint à 100, Durchlauf 2 unter Fremdlast; [`performance.md`](performance.md) §3). | RP (`sleep(1/1000)`), NBA, Entscheid Prompt 005 (F-06) | NFR-11 |
| NFR-03 | E | Simulation in Echtzeit mit stabiler, ausreichend feiner Zeitauflösung (z. B. ≥ 50 Hz Physik), damit Schwellwertübergänge (Kanten, Streifen) nicht übersprungen werden. **Abnahmekriterium:** Abweichung der Simulationszeit von der Echtzeit **< 1 %**. **Stand M10 (Prompt 040): erfüllt.** Abweichung höchstens 0,087 % in allen Szenarien, keine verworfene Zeit, gemessen gleichzeitig mit TCP-Last und Broadcast. | ENV-08, KOMP-03, Entscheid Prompt 005 (F-06) | NFR-11 |
| NFR-10 | E | **Abnahmekriterium:** Zustands-Updates an den Browser mit Sollfrequenz **30 Hz**, im Durchschnitt **≥ 25 Updates/s**, bei gleichzeitig laufender Simulation. **Stand M10 (Prompt 040): erfüllt.** Im Browser (Chromium) **dargestellt**: 29,95–30,05 Snapshots/s, auch mit zwei Browsern, mit einem nicht lesenden zweiten Browser und bei 5 Verbindungswechseln/s; erzeugt, gesendet und empfangen getrennt gezählt. | Entscheid Prompt 005 (F-06) | NFR-11 |
| NFR-11 | E | Performance-Tests gelten für den **lokalen Betrieb**, laufen **unter gleichzeitig laufender Simulation** und dokumentieren jeweils **Testumgebung** (Hardware, Betriebssystem, Python-Version), **Testdauer** und **Lastbedingungen** (Anzahl Clients, Request-Art und -Rate, Szene). **M10:** Umgebung, Dauer, Last, Szenen und Fremdlast in [`performance.md`](performance.md) §3.1. | Entscheid Prompt 005 (F-06) | |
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

## 7. Physikalische Parameter (konfigurierbar, am Originalsimulator zu validieren)

Festgelegte Anforderungen (Abschnitte 3–6) bestimmen **Semantik und Rahmen**.
Die folgenden **Zahlenwerte** sind bewusst **nicht** festgelegt. Sie werden
als Profil- bzw. Konfigurationsdaten umgesetzt (ADR-09) und, wenn möglich, am
Originalsimulator RobiSim3D validiert (OQ-16). Bis dahin gelten Defaults, die
als **unvalidiert** gekennzeichnet sind.

| ID | Parameter | Festgelegter Rahmen | Status | Bezug |
|----|-----------|---------------------|--------|-------|
| PAR-01 | Einheit der Distanzwerte | Ganzzahl, monoton steigend mit der Distanz (SEN-06) | **Annahme (M5):** mm (`values_per_meter = 1000`) | OQ-04, OQ-16 |
| PAR-02 | Messbereich und Wert „kein Objekt in Reichweite“ | konfigurierbar (SEN-06) | **Annahme (M5):** 0–1000 mm (`max_range = 1.0 m`), ohne Treffer **1000** | OQ-04, OQ-16 |
| PAR-03 | Strahlmodell, Rauschen | – | **Annahme (M5):** ideales Strahlmodell (ein Strahl), kein Rauschen | OQ-04 |
| PAR-04 | Bodenwerte und Kennlinie | hell < 400, dunkel und grün ≥ 400 (SEN-07, SEN-08); die Validierung der Kennlinie erzwingt das | **Annahme (M5):** weiss 100, schwarz 900, grün 700, Schwelle 400. Weitere Farben: (1) optionale Tabelle, (2) grüner Farbton (G > R, G > B) → 700, (3) sonst linear über die Luma (BT.601) zwischen schwarz und weiss | OQ-05, OQ-16 |
| PAR-05 | Messfläche und Position der Bodensensoren | Positionen gemäss DOC4 S. 5 (vorne links/rechts) | **Annahme (M5):** Punktmessung am Montagepunkt | OQ-05, OQ-06 |
| PAR-06 | Abmessungen, Radabstand, Raddurchmesser, Radbreite, Sensorpositionen | Form Robi V4.1 (W-07); konfigurierbar (MOT-12) | **Annahme (M3/M4, `profiles.py`):** Radabstand 0.14 m, Raddurchmesser 0.065 m, **Radbreite 0.026 m** (M4), Gehäuse 0.16 m × 0.12 m mit Achse 0.04 m vor dem Heck, Sensorpositionen proportional zu DOC4 S. 5. Daraus abgeleitet: Kollisionskreis um die Gehäusemitte mit r ≈ 0.110 m. Begründung im Modul-Docstring. Zu validieren. | OQ-06, OQ-16 |
| PAR-07 | Drehrate und Geschwindigkeit bei `speed = 100` | plausibel zu den Zeitangaben der Programme (MOT-11) | **Annahme, vorläufig kalibriert:** ω_max ≈ 1.396 rad/s (Annahme: 90° bei NBA `einparken`). Plausibilität: RP `einparken` (`turn(100)` 1200 ms ≈ 90°) ergibt 1.309 rad/s (−6 %), NBA `achtFahren` (L100/R30, 15.1 s je Vollkreis) ergibt 1.189 rad/s (−15 %). **M3:** v_max = ω_max·b/2 ≈ 0.0977 m/s mit b = 0.14 m (PAR-06). Zu validieren. | OQ-06, OQ-16 |
| PAR-08 | ~~Beschleunigung bzw. Rampen~~ | – | **entfällt**: festgelegt als sofortige Übernahme (MOT-08, Prompt 013) | OQ-07 |
| PAR-09 | Tatsächlicher Drehsinn von `turn(+)` beim realen Robi bzw. in RobiSim3D | konfigurierbares Vorzeichen (MOT-13) | **Annahme**: vorläufig Uhrzeigersinn; zu validieren | W-06, OQ-16 |

### 7.1 Abgrenzung: bestätigte Designentscheidungen und zu validierende Annahmen (Stand Prompt 013)

| Bestätigte Designentscheidung (gilt, unabhängig von Messungen) | Zu validierende physikalische Annahme (Zahlenwert) |
|---|---|
| Drehsinn ist im Profil konfigurierbar, Standard vorläufig Uhrzeigersinn (MOT-13) | tatsächlicher Drehsinn des realen Robi (PAR-09) |
| Alle Abmessungen und Geschwindigkeiten sind konfigurierbar (MOT-12) | konkrete Werte für Abmessungen, Radabstand, Raddurchmesser (PAR-06) |
| Kalibrierung über die Zeitangaben der Programme (MOT-11) | ω_max ≈ 1.396 rad/s und v_max (PAR-07) |
| Sollwerte sofort, keine Rampe, Begrenzung auf [-100, 100] (MOT-06, MOT-08) | – |
| Kollision: Kreis um die Gehäusemitte (im Profil), umschliesst Kontur und Räder; Bewegung blockieren, Sollwerte bleiben, Rückwärts/Drehen möglich, kein Tunneln, Herauslösen, Encoder nur bei Bewegung (ENV-07, ENV-10, ENV-11, ENC-03, ADR-11 festgelegt) | Kollisionsradius hängt von angenommener Kontur und Radgrösse ab (PAR-06) |
| Encoder simulieren, 528 Schritte/Umdrehung, Vorzeichen = Radbewegung (ENC-01) | – (Auflösung aus DOC4) |
| Sensorsemantik (SEN-06…08), minimaler Wert im Hindernis (SEN-11), Reihenfolge nach Index (SEN-12), Grün immer dunkel (Farbtonregel) | Sensor-Zahlenwerte und Kennlinien (PAR-01…05: mm, 0–1000, weiss 100/schwarz 900/grün 700, Punktmessung) |

## 8. Annahmen (zu bestätigen)

Die Annahmen sind **nicht** festgelegt. Sie dienen als Vorschlag für die
Klärung der offenen Fragen.

| ID | Annahme | Begründung | Bezug |
|----|---------|------------|-------|
| ANN-01 | ~~Emuliert wird der Robi V4.1 (10 Sensoren, ToF).~~ **Bestätigt (Prompt 005)** → GEN-04 | passt zu RobiAPI und NBA | W-01, OQ-01 |
| ANN-02 | ~~Steuerprogramme werden ausser bei Host und Port nicht angepasst.~~ **Bestätigt für die Clientbibliothek (Prompt 005)** → KOMP-02 | AUF Anf. 4 | OQ-02 |
| ANN-03 | „Vorwärts“ zeigt zur Seite mit den Sensoren 2/3 (Stützrad-Seite). | DOC4 S. 5 (Pfeile) | |
| ANN-04 | Distanzwerte in mm, kein Rauschen. Semantik **bestätigt (Prompt 006)** → SEN-06; Einheit und Rauschen weiterhin offen → PAR-01, PAR-03 | DOC4 „auf ein paar Millimeter genau“ | OQ-04 |
| ANN-05 | ~~Boden: hell → kleiner Wert, dunkel bzw. grün → grosser Wert, Schwelle 400.~~ **Bestätigt (Prompt 006)** → SEN-07, SEN-08 | NBA | W-03, OQ-05 |
| ANN-06 | ~~`turn(+)` dreht im Uhrzeigersinn.~~ **Vorläufig bestätigt (Prompt 013)** → MOT-13; Validierung offen → PAR-09 | RP `drehGeschwindigkeit` | W-06 |
| ANN-07 | 2D-Draufsicht, ein Robi, Standard-Port 3000. | AUF Screenshot, NBA (`localhost:3000`) | OQ-03, OQ-08, OQ-17 |

## 9. Fehlende Informationen (Zusammenfassung)

- Physikalische Masse des Robi V4.1 (Abmessungen, Radabstand, Raddurchmesser,
  Sensorpositionen) und Maximalgeschwindigkeit → OQ-06
- Zahlenwerte und Kennlinien der Distanz- und Bodensensoren (Semantik festgelegt) → PAR-01…05
- Reaktion des Robi auf ungültige Requests und Werte ausserhalb des Bereichs → W-04, OQ-07, OQ-12
- Farbkodierung von `setPatternLEDColor` → OQ-11
- Liste der massgebenden Steuerprogramme → OQ-01
- Vorgaben zu GUI-Technologie, Plattform und Abgabeform → OQ-18, OQ-22 bis OQ-24
