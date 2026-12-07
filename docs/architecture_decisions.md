# Architekturentscheidungen (ADR)

> Format je Entscheidung: Kontext · Entscheidung · Begründung · Alternativen ·
> Konsequenzen.
> **Status:** `festgelegt (Prompt NNN)` = vom Benutzer vorgegeben ·
> `vorgeschlagen` = Vorschlag der KI, wartet auf Review.

| ADR | Titel | Status |
|-----|-------|--------|
| ADR-01 | MVC als lokal gehostete Webapp | festgelegt (Prompt 003) |
| ADR-02 | FastAPI + uvicorn, eine asyncio-Event-Loop ohne Threads | Teil festgelegt, Teil vorgeschlagen; präzisiert (Review F-02/F-06) |
| ADR-03 | TCP-Server mit `asyncio.start_server` in derselben Loop | umgesetzt in M8 (Prompt 028); Start im `lifespan` ab M10 |
| ADR-04 | Echtzeit-Simulation mit festem Zeitschritt | umgesetzt in M8 (Prompt 028, `realtime`, `runtime`) |
| ADR-05 | Model ohne Framework-Abhängigkeiten, Uhr von aussen | festgelegt (Prompt 003) / Umsetzung vorgeschlagen |
| ADR-06 | Gemeinsame Befehlsschicht für beide Controller | umgesetzt in M7a (Prompt 025) |
| ADR-07 | Server-autoritativer Zustand, vollständige Snapshots per WebSocket | vorgeschlagen; ergänzt um Zustellung pro Client (F-03) |
| ADR-08 | SVG statt Canvas für die Visualisierung | vorgeschlagen |
| ADR-09 | Robotermodell und Sensorkennlinien als Daten (Profil) | vorgeschlagen; Default-Profil Robi V4.1 festgelegt (Prompt 005); Sensorkennlinien umgesetzt in M5 (Prompt 019) |
| ADR-10 | Szenen als JSON-Dateien | vorgeschlagen |
| ADR-11 | Kollision mit Kreis als Robi-Footprint | **festgelegt** (Verhalten Prompt 013, Details Prompt 015, Kreis um Gehäusemitte Prompt 016); umgesetzt in M4 |
| ADR-12 | pytest als Testrunner (inkl. Doctests) | vorgeschlagen |
| ADR-13 | Original-Clientbibliothek als Test-Fixture | **festgelegt (Prompt 029, OQ-27):** nicht im Repository; aus `references/` mit SHA-256-Prüfung (fehlend → übersprungen, abweichend → fehlgeschlagen) |
| ADR-14 | Entwurf top-down, Implementierung bottom-up | vorgeschlagen |
| ADR-15 | SI-Einheiten und mathematisches Koordinatensystem im Model | festgelegt (Prompt 005); Dokumente nachziehen in Paket 4 |
| ADR-16 | Zeilentrenner: an CR oder LF trennen, leere Zeilen verwerfen | **festgelegt** (Prompt 025), umgesetzt in M7b |
| ADR-17 | Eine Runtime für headless (M8) und Webapp (M10) | vorgeschlagen (Prompt 028), umgesetzt in M8, im `lifespan` seit M10 |
| ADR-18 | Zustandsabhängiger Sensor-Cache in der Fassade | vorgegeben (Prompt 029), umgesetzt in M8.1 |
| ADR-19 | WebSocket-Vertrag: Struktur im Controller, Werte im Model; Szenenkatalog | vorgeschlagen und umgesetzt in M9 (Prompt 031) |
| ADR-20 | Manuelle Fahr- und LED-Befehle gesperrt bei verbundenem TCP-Client (OQ-25) | **festgelegt** (Prompt 031, ergänzt Prompt 037), umgesetzt in M9 |
| ADR-21 | Überwachte Hintergrund-Tasks: Ausfall beendet die Anwendung | vorgeschlagen und umgesetzt in M10 (Prompt 040) |

---

## ADR-01 – MVC als lokal gehostete Webapp

- **Kontext:** GEN-01 verlangt eine grafische Python-Anwendung. Es braucht
  zwei Steuerwege: Steuerprogramme über TCP und den Menschen über die GUI.
- **Entscheidung:** MVC-Architektur. Model in Python, View im Browser
  (HTML, CSS, Vanilla JS), Controller als TCP- und Web-Schnittstelle.
  Vorgabe des Benutzers in Prompt 003, damit sind OQ-17 und OQ-18 geklärt.
- **Begründung:** Die klare Trennung erlaubt es, das Model unabhängig zu
  testen (TST-01, NFR-05). Der Browser ist auf jeder Vorführplattform
  verfügbar (OQ-22). Zwei Controller auf dasselbe Model sind in MVC
  vorgesehen.
- **Alternativen:** `tkinter`-Desktop-App (weniger Abhängigkeiten, aber GUI
  und Logik schwerer zu trennen), `pygame`.
- **Konsequenzen:** Drei Technologien (Python, JS, HTML/CSS). Die
  JSON-Schnittstelle zwischen Server und Browser muss als Vertrag gepflegt
  werden (architecture.md §3.3).

## ADR-02 – FastAPI + uvicorn, eine asyncio-Event-Loop ohne Threads

- **Kontext:** Ein Prozess muss gleichzeitig HTTP, WebSocket, TCP und die
  Simulationsschleife bedienen (KOMP-05, NFR-02).
- **Entscheidung:** FastAPI (Vorgabe) auf uvicorn. Alle Aufgaben laufen als
  asyncio-Tasks in **derselben** Event-Loop. Es gibt keine Threads.
- **Begründung:** Weil die Model-API synchron ist, ist jeder Model-Aufruf
  atomar. Locks im Model sind nicht nötig (KISS). Race Conditions an
  `await`-Punkten bleiben möglich (F-02) und werden durch die Regeln R1–R4
  in architecture.md §4 vermieden. Die Leistungsfähigkeit ist **nicht**
  vorausgesetzt, sondern wird gegen NFR-02/03/10 gemessen (M8, M10). Die
  Basislinie ohne Model (Prompt 004) liegt bei ca. 25'000 Requests/s.
- **Alternativen:** Ein Thread für den TCP-Server mit `socketserver`. Das
  bräuchte Locks und brächte schwer testbare Nebenläufigkeitsfehler mit sich.
- **Konsequenzen:** Keine blockierenden Aufrufe in Handlern. Die
  Model-Berechnungen müssen kurz bleiben (sie sind es: wenige Raycasts).
  Abhängigkeiten sind `fastapi` und `uvicorn[standard]` (für WebSocket-Support).

## ADR-03 – TCP-Server mit `asyncio.start_server` in derselben Loop

- **Kontext:** Bestehende Steuerprogramme sprechen ein zeilenbasiertes
  TCP-Textprotokoll (COM-01…13).
- **Entscheidung:** Der TCP-Server wird im FastAPI-`lifespan` mit
  `asyncio.start_server` gestartet. Die Protokolllogik (Zeilen trennen, parsen,
  formatieren) liegt in einem **reinen** Modul `tcp.protocol`. Der
  Server-Handler ist dünn.
- **Begründung:** Gleiche Loop wie ADR-02. Durch die Trennung lässt sich das
  Protokoll vollständig mit Doctests prüfen, ohne Sockets.
- **Alternativen:** Separater Prozess (bräuchte Interprozess-Kommunikation,
  zu komplex).
- **Konsequenzen:** Der Lebenszyklus von TCP-Server und Web-App ist
  gekoppelt: Beide starten und stoppen zusammen.
- **Umsetzung (M8, Prompt 028):** `controller/tcp/server.py` (`TcpServer`) mit
  reiner Sitzungslogik in `controller/tcp/session.py`. Lebenszyklus, Timer und
  Herunterfahren: architecture.md §3.2.2. Bis M10 startet `Runtime` den Server
  headless (ADR-17).

## ADR-04 – Echtzeit-Simulation mit festem Zeitschritt

- **Kontext:** Steuerprogramme messen Zeit mit der Wanduhr (`Sanduhr`,
  `time.time_ns`), siehe ENV-08. Schwellübergänge dürfen nicht übersprungen
  werden (NFR-03).
- **Entscheidung:** Die Sim-Loop rechnet mit festem `dt = 10 ms`
  (konfigurierbar) und holt per Akkumulator gegen `time.monotonic()` auf. Das
  Model erhält `dt` als Parameter und liest nie selbst die Uhr.
- **Begründung:** Ein fester Schritt ergibt deterministische, reproduzierbare
  Ergebnisse. Bei Geschwindigkeiten bis zu einigen 100 mm/s und `dt = 10 ms`
  legt der Robi pro Schritt nur wenige Millimeter zurück, fein genug für
  Kanten und Streifen. Ohne Uhr im Model sind Tests schnell und
  deterministisch.
- **Alternativen:** Variables `dt` (nicht reproduzierbar). Ereignisbasierte
  Berechnung bei jedem Request (ungleichmässige Bewegung, wenn kein Request
  kommt, z. B. in `pendeln`).
- **Konsequenzen:** Bei Überlast wird die Anzahl Aufholschritte pro Tick
  begrenzt, damit die Loop nicht hängen bleibt.
- **Umsetzung (M8, Prompt 028):** `realtime.FixedStepAccumulator` (rein,
  höchstens 10 Aufholschritte pro Durchlauf, Rest als `dropped` gezählt) und
  `runtime.run_simulation_loop` (wartet mit `asyncio.sleep` bis zum nächsten
  fälligen Schritt). Gemessen unter TCP-Last: Abweichung ≤ 0,3 % bei Läufen
  ≥ 3 s, keine verworfene Zeit (performance.md §1.3).

## ADR-05 – Model ohne Framework-Abhängigkeiten, Uhr von aussen

- **Kontext:** Vorgabe: „Das Model muss unabhängig vom UI und den
  Kommunikationsschnittstellen entwickelt und getestet werden können.“
- **Entscheidung:** `robiemu.model` importiert nur die Standardbibliothek
  (`math`, `dataclasses`, `typing`, `enum`). Es importiert kein `asyncio`,
  kein `fastapi`, kein `socket` und kein `time`. Ein **Architekturtest**
  prüft das per AST-Analyse der Imports.
- **Begründung:** Die Regel wird nicht nur dokumentiert, sondern
  automatisch durchgesetzt. Ohne Nebenwirkungen ist das Model ideal für
  Doctests.
- **Konsequenzen:** Zeit und Zufall werden injiziert (`dt`). Serialisierung
  ins JSON geschieht im Controller und nicht im Model.

## ADR-06 – Gemeinsame Befehlsschicht für beide Controller

- **Kontext:** TCP- und Web-Controller lösen dieselben Robi-Befehle aus.
- **Entscheidung:** `controller/commands.py` definiert Befehlsdatentypen und
  eine Funktion `execute(command, simulation)`. Beide Controller übersetzen
  nur ihr Eingabeformat in `Command`-Objekte.
- **Begründung:** DRY. Der Web-Controller nutzt genau denselben Weg wie die
  Steuerprogramme. Manuelle Tests in der GUI prüfen damit auch den
  TCP-Pfad bis zur Befehlsschicht.
- **Alternativen:** Jeder Controller ruft die Simulation direkt auf (doppelte
  Logik, z. B. bei der Begrenzung).
- **Konsequenzen:** Wie sich manuelle und TCP-Befehle gleichzeitig verhalten,
  muss geregelt werden ⚑ OQ-25.

## ADR-07 – Server-autoritativer Zustand, vollständige Snapshots per WebSocket

- **Kontext:** Die View soll keine Physik rechnen.
- **Entscheidung:** Der Server sendet ca. 30-mal pro Sekunde einen
  **vollständigen** Snapshot (Robi, Sensoren inkl. Strahlendpunkte, Szene,
  Verbindungsstatus). Die View zeichnet nur. Auch die Positionen der
  Sensorstrahlen und die Robi-Kontur rechnet der Server.
- **Begründung:** KISS: keine Delta-Logik und keine Zustands-Synchronisation.
  Bei wenigen Objekten ist der Snapshot wenige kB gross, lokal ist das
  vernachlässigbar.
- **Alternativen:** Delta-Updates (komplexer), Polling per HTTP (träge).
- **Zustellung (F-03):** Pro Client eine Warteschlange der Grösse 1
  („latest wins“) mit eigenem Sender-Task und Sende-Timeout von 1 s. Der
  Broadcast blockiert nie, langsame Clients verpassen nur Zwischenstände.
  **Umgesetzt in M9** (`controller/web/hub.py`, Prompt 031): Zusätzlich zum
  Snapshot-Platz gibt es pro Client eine begrenzte FIFO für direkte Antworten
  (`pong`, `error`), weil diese nicht durch einen neueren Snapshot ersetzt
  werden dürfen. Antworten gehen vor dem Snapshot. In M9 wird nur nach
  Aktionen veröffentlicht; der periodische Broadcast (M10) benutzt denselben
  `publish()`.
  **Umgesetzt in M10** (Prompt 040): `runtime.run_broadcast` taktet mit
  30 Hz nach `realtime.BroadcastSchedule` (monotone Uhr, verpasste Takte
  übersprungen, keine Drift). Pro Takt **ein** Snapshot, einmal kodiert, für
  alle Browser; ohne Browser wird nichts erzeugt. Aktions-Snapshots belegen
  denselben Platz (latest wins). Ein vom Hub entfernter Browser löst keine
  Aktion mehr aus (F-36, `hub.receive`). Die View stellt pro Bildschirm-Frame
  dar (`requestAnimationFrame`); Zähler unterscheiden empfangene und
  dargestellte Snapshots. Gemessen: erzeugt, gesendet, empfangen und
  dargestellt je ≈ 30/s, auch mit nicht lesendem zweitem Browser und
  Verbindungswechseln (performance.md §3).
- **Konsequenzen:** Die Grösse des Snapshots wächst mit der Szene. Sollte
  das je relevant werden, wird die statische Szene nur bei Änderungen
  gesendet. Pro Browser gibt es einen Task mehr; das ist bei wenigen lokalen
  Browsern vernachlässigbar.

## ADR-08 – SVG statt Canvas für die Visualisierung

- **Kontext:** Vorgabe: Canvas **oder** SVG.
- **Entscheidung (Vorschlag):** SVG.
- **Begründung:** Es gibt nur wenige, grosse Objekte. SVG liefert Hit-Testing
  für Ziehen, Drehen und Entfernen ohne eigene Geometrie in JS (keine Physik
  im Frontend). Die Koordinaten des Models (mm) lassen sich direkt über
  `viewBox` abbilden, und Elemente sind im Browser inspizierbar.
- **Alternativen:** Canvas (schneller bei sehr vielen Objekten, aber eigenes
  Hit-Testing in JS nötig).
- **Konsequenzen:** Die Spur (Trail) wird als Polyline mit begrenzter
  Punktzahl gezeichnet.

## ADR-09 – Robotermodell und Sensorkennlinien als Daten (Profil)

- **Kontext:** W-01 (10 oder 16 Sensoren), W-02, W-03 (Polarität), W-06
  (Drehrichtung) und OQ-04 bis OQ-07 sind offen.
- **Entscheidung:** Ein unveränderliches `RobotProfile` enthält Masse,
  Sensor-Montagepunkte (Position, Richtung, Typ), Kennlinien und Vorzeichen.
  Der Code ist generisch. Das Default-Profil ist **Robi V4.1 mit 10 Sensoren**
  (festgelegt in Prompt 005). Ein 16-Sensor-Profil wird vorerst nicht umgesetzt.
  Ergänzung (Prompt 013): Das Profil enthält auch das **Vorzeichen des
  Drehsinns** von `turn` (vorläufig Uhrzeigersinn, MOT-13) sowie alle
  Abmessungen und Geschwindigkeiten (MOT-12). Werte, die nur auf Annahmen
  beruhen, werden im Profil als solche dokumentiert (Kommentar mit Begründung
  und Verweis auf PAR-xx).
  Ergänzung (M5, Prompt 019/020): Die **Sensorkennlinien** sind Profilfelder
  `distance_characteristic` (`DistanceCharacteristic`) und
  `floor_characteristic` (`FloorCharacteristic`, Modul `characteristics.py`).
  V4.1-Werte als **vorläufige Annahmen** (PAR-01…05, Validierung OQ-16):
  - Distanz in mm, Messbereich 0–1000, ohne Treffer 1000, idealer Strahl
  - Boden: weiss 100, schwarz 900, grün 700, Schwelle 400, Punktmessung
  - weitere Farben über die Farbtonregel (Grün → 700) bzw. Luma

  Die Kennlinien validieren die festgelegte Semantik (SEN-06…08: weiss <
  Schwelle ≤ schwarz, grün ≥ Schwelle). Eine Konfiguration kann sie also nicht
  verletzen.
- **Begründung:** Das Design hängt so nicht von den offenen Antworten ab.
  Eine spätere Klärung ändert nur Daten, nicht die Architektur.
- **Konsequenzen:** Auch die Anzahl der Werte in `getDistSensorValues` ergibt
  sich aus dem Profil (COM-06).

## ADR-10 – Szenen als JSON-Dateien

- **Kontext:** ENV-05 verlangt Aufbauten für die verschiedenen Programme,
  ENV-09 optional Speichern und Laden.
- **Entscheidung:** Szenen liegen als JSON in `scenes/`. Die Konvertierung
  übernehmen reine Funktionen (`scene_io`).
- **Begründung:** Szenen lassen sich ohne Code anpassen, sind versionierbar
  und können im Browser zum Laden ausgewählt werden.

## ADR-11 – Kollision mit Kreis als Robi-Footprint

- **Kontext:** OQ-09 (Kollisionsverhalten) und W-07 (Form) sind offen.
- **Entscheidung:**
  - **Verhalten (festgelegt, Prompt 013, ENV-07):** Ein Bewegungsschritt, der
    zu einer Überlappung führen würde, wird nicht ausgeführt; die Pose bleibt.
    Die **Motor-Sollwerte bleiben erhalten**. Bewegungen, die nicht in die
    Überlappung führen (Rückwärtsfahren, Wegdrehen), werden weiterhin
    ausgeführt.
  - **Footprint (festgelegt, angepasst in Prompt 016):** Für die Kollision
    wird der Robi als **Kreis** angenähert. **Mittelpunkt (`collision_center`,
    lokal) und Radius (`collision_radius`) sind im `RobotProfile`
    definiert.** Für V4.1 liegt der Mittelpunkt in der **Gehäusemitte**
    (0.04 m vor der Achse). Der Radius umschliesst die vollständige Kontur
    **und beide Radrechtecke** (F-23); das Profil prüft das beim Erzeugen.
    V4.1: r = 0.1102 m, bestimmt durch die äusseren Radecken. Der Ursprung der
    Kinematik bleibt die Achsmitte. Weil der Mittelpunkt versetzt ist, wandert
    er bei **Drehung an Ort** auf einem Kreis (Radius 0.04 m) um die Achse und
    wird dabei geprüft: Drehen an Ort ist möglich, solange es den Kreis nicht
    in ein Hindernis führt.
    *(Prompt 015 hatte zunächst einen Kreis um die Achsmitte mit r = 0.134 m
    festgelegt.)*
  - **Ergänzungen (festgelegt, Prompt 015):**
    - kein Überspringen dünner Hindernisse innerhalb eines Schritts (ENV-10)
    - Herauslösen aus einer durch manuelle Bearbeitung entstandenen
      Überlappung: Bewegungen, die die Überlappung nicht vergrössern, sind
      erlaubt (ENV-11)
    - Encoder zählen nur die tatsächlich ausgeführte Radbewegung; bei
      vollständiger Blockade gibt es keine zusätzlichen Schritte (ENC-03)

    **Verfahren (M4, `model/collision.py`):** Die Bahn des Mittelpunkts
    (exakter Kreisbogen/Gerade aus `integrate_pose`) wird in gleichen
    Zeitabständen geprüft, mit höchstens `MAX_SAMPLE_SPACING` = 2 mm Weg
    zwischen zwei Prüfpunkten. Am ersten unzulässigen Punkt bestimmt eine
    Bisektion den Kontakt bis auf `CONTACT_TOLERANCE` = 0.1 nm. Zulässig ist,
    was keine Eindringtiefe über `max(EPS, Startwert)` hebt. Herleitung der
    Schranken, Toleranzen und Messwerte: [`collision_model.md`](collision_model.md).
- **Begründung:** KISS. Kreis-gegen-Form-Tests sind einfach und robust, und
  in jedem Winkel gibt es ein Verhalten ohne Verklemmen.
- **Alternativen:** Polygon-Kollision mit Gleiten (genauer, aufwändiger).
- **Konsequenzen:** Der Kreis bleibt konservativ, aber deutlich weniger als
  ein Kreis um die Achse (Prompt 015: bis 0.094 m). Für die angenommene V4.1-
  Geometrie ist er ab Gehäuserand vorne und hinten 0.030 m, seitlich 0.050 m
  und ab der Radaussenkante 0.027 m grösser. Bei Drehung an Ort kann der
  versetzte Kreis nahe einer Wand blockieren, wie es auch der reale Robi mit
  seiner Front tun würde. Rechenaufwand: Ein blockierter Schritt (Bisektion)
  kostet gemessen ca. 2.3 ms bei 6 Formen, ein freier ca. 0.17 ms; Bewertung in
  M10 (F-20). Die Kollision liegt in einem eigenen Modul und ist austauschbar.

## ADR-12 – pytest als Testrunner (inkl. Doctests)

- **Kontext:** Doctests sind Pflicht (TST-01). Für Integrationstests
  (WebSocket, TCP) ist ein Runner mit Fixtures hilfreich.
- **Entscheidung:** `pytest --doctest-modules` sammelt Doctests und Tests in
  einem Lauf. Langsame E2E-Tests sind mit `@pytest.mark.e2e` markiert und
  laufen nur auf Wunsch.
- **Alternativen:** Nur `unittest` und `doctest` (keine Abhängigkeit, aber
  umständlich für asynchrone Integrationstests).
- **Konsequenzen:** Dev-Abhängigkeiten `pytest` und `httpx2` (in M0 statt `httpx`,
  weil Starlette `httpx` für den TestClient als veraltet markiert; für den
  FastAPI-`TestClient`).

## ADR-13 – Original-Clientbibliothek als Test-Fixture

- **Kontext:** KOMP-02: `RobiAPI` und `Verbindung` müssen unverändert laufen.
  `references/` ist eventuell nicht versioniert (Frage aus Prompt 001).
- **Entscheidung (Vorschlag):** Unveränderte Kopien von `RobiAPI.py`,
  `Verbindung.py` und `Sanduhr.py` liegen in `tests/fixtures/robi_client/`.
  Ein Test vergleicht ihre SHA-256-Hashes mit den Originalen, solange diese
  vorhanden sind.
- **Begründung:** Integrationstests laufen reproduzierbar auch ohne
  `references/`.
- **Konsequenzen:** Code des Dozenten liegt im Repo ⚑ OQ-27 (ist das in
  Ordnung?).
- **Stand M8 (Prompt 028):** Die Integrationstests laden `RobiAPI.py` und
  `Verbindung.py` **unverändert aus `references/Robi4/Robi/`** und prüfen
  vorher die SHA-256-Hashes. Fehlen die Dateien oder weichen sie ab, werden
  die Kompatibilitätstests mit Grund als **übersprungen** gemeldet. Eine
  Kompatibilitätsabnahme gilt nur nach tatsächlicher Ausführung. Eine Kopie ins
  Repository (OQ-27) ist weiterhin offen.
- **Entscheid (Prompt 029, OQ-27):** Keine Kopie im Repository. Die Dateien
  bleiben unter `references/` (per `.gitignore` ausgeschlossen) und werden nicht
  veröffentlicht. Fehlend → Kompatibilitätstests übersprungen. Vorhanden, aber
  verändert → `test_original_reference_files_are_unchanged` schlägt mit
  Pfad, Ist- und Soll-Hash fehl, die Kompatibilitätstests brechen ab. Alle
  anderen Tests laufen ohne die Dateien. `ROBIEMU_ROBI_DIR` überschreibt den
  Ort (Prüfung ohne `references/`). `test_reference_files_are_not_tracked_by_git`
  verhindert ein versehentliches Committen.

## ADR-14 – Entwurf top-down, Implementierung bottom-up

- **Kontext:** `CLAUDE.md` verlangt Top-down. Der Kurs (KURS Kap. 6/9)
  präzisiert: „1. Step: design top-down, 2. Step: implement bottom-up“.
- **Entscheidung:** Der Entwurf ist top-down (dieses Dokumentset). Die
  Implementierung erfolgt bottom-up entlang der Meilensteine in
  [`implementation_plan.md`](implementation_plan.md). Jede Ebene ist getestet,
  bevor die nächste darauf aufbaut.
- **Konsequenzen:** Ein sichtbares Ergebnis gibt es erst ab Meilenstein M6
  (headless) bzw. M9 (Browser). Bis dahin belegen Tests den Fortschritt.

## ADR-15 – SI-Einheiten und mathematisches Koordinatensystem im Model

- **Kontext:** Review-Finding F-01. Der Entwurf aus Prompt 003 verwendete mm,
  Grad und ein SVG-Koordinatensystem (y nach unten) und koppelte damit das
  Model an die View.
- **Entscheidung (Benutzer, Prompt 005):** Das Model rechnet in
  **SI-Einheiten** (m, s, rad, m/s, rad/s). Es gilt ein **mathematisches
  Koordinatensystem**: x nach rechts, **y nach oben**, Winkel positiv **gegen
  den Uhrzeigersinn**. Umrechnungen erfolgen **an den Schnittstellen**:
  - Sensorkennlinien → Ganzzahlwerte (z. B. mm)
  - Protokoll-`speed` [-100, 100] → m/s
  - Drehsinn von `turn` (W-06) → Vorzeichen der Winkelgeschwindigkeit
  - die View spiegelt y bei der Darstellung
- **Begründung:** Das Model ist unabhängig von der Darstellungstechnologie,
  die Standardformeln des Differentialantriebs gelten direkt, und es gibt
  weniger Vorzeichen- und Einheitenfehler.
- **Konsequenzen:** `architecture.md` §3.1/§3.3/§3.4 und die Funktionsnamen in
  `problem_decomposition.md` werden in **Paket 4** angepasst.

## ADR-16 – Zeilentrenner: an CR oder LF trennen, leere Zeilen verwerfen

- **Kontext:** F-05 (Antwortverschiebung durch fragmentiertes CRLF),
  Entscheid Prompt 005 (leere Zeilen unbeantwortet), Fallliste aus Prompt 006
  (CR/LF/CRLF, Fragmentierung, mehrere Requests pro Paket, leere Zeilen,
  unvollständige Requests, Puffergrenze). Vorgabe: möglichst einfach, Logik
  vollständig getrennt von der Netzwerkkommunikation.
- **Entscheidung:** Reine Funktion `split_lines(rest, data, max_line_bytes)`
  in `tcp.protocol`:
  - Sie trennt auf Byte-Ebene an **jedem** CR und **jedem** LF.
  - Sie verwirft leere bzw. nur aus Leerraum bestehende Zeilen und entfernt
    umgebenden Leerraum.
  - Sie dekodiert als UTF-8 (ungültige Bytes werden ersetzt).
  - Sie gibt den unvollständigen Rest zurück.
  - Sie begrenzt Zeilen und Rest auf `max_line_bytes` (Default 1024).
    Bei Überschreitung `LineTooLongError` → Session schliesst die Verbindung
    (⚑ OQ-28).

  Die Session (`tcp.server`) hält nur `rest` und schreibt pro Zeile genau
  eine Antwort.
- **Begründung:**
  - Weil leere Zeilen keine Requests sind, ist CRLF gleich „Zeile + leere
    Zeile“. Ein fragmentiertes CRLF ist damit **ohne** Zustandsautomat
    korrekt. Der in review_findings.md vorgeschlagene Zustand „CR anhängig“
    ist unnötig (KISS).
  - Die Funktion ist ohne I/O vollständig mit Doctests testbar.
  - Der Speicher ist begrenzt.
  - Validiert durch einen Prototyp: 15 Doctests und ein Eigenschaftstest mit
    2000 zufälligen Strömen. Ende-zu-Ende mit Wegwerf-Server und
    Original-`RobiAPI`: keine Antwortverschiebung.
- **Alternativen:**
  - Zustandsbehafteter Splitter mit „CR anhängig“: korrekt, aber komplexer.
  - `asyncio.StreamReader.readline()`: kennt nur LF als Trenner, koppelt die
    Logik an das Netzwerk und hat ein Limit von 64 KiB mit eigener
    Fehlersemantik.
  - Überlange Zeilen bis zum nächsten Zeilenende verwerfen: schonender, aber
    mehr Zustand (siehe OQ-28).
- **Festlegung und Umsetzung (Prompt 025, M7b):** Maximal 1024 Bytes ohne
  Zeilenende. `LineTooLongError.complete_lines` enthält die gültigen Zeilen vor
  der überlangen Zeile (Abweichung vom Referenzentwurf, damit die
  Antwortreihenfolge erhalten bleibt). Implementierung:
  `controller/tcp/protocol.py`.
- **Konsequenzen:**
  - Pro `read` werden `rest + data` kopiert. Weil der Rest auf 1024 Bytes
    begrenzt ist, ist das vernachlässigbar.
  - Zeilen nur mit Leerraum werden stillschweigend ignoriert.
  - Überlange Requests sind die einzige Ausnahme von „genau eine Antwort pro
    Request“ (COM-14, OQ-28, ADR-16):
    
    1. `split_lines` wirft `LineTooLongError`. Sie enthält in `complete_lines` die
       gültigen, vollständigen Zeilen **vor** der überlangen Zeile, in
       Reihenfolge.
    2. Der Server (M8) beantwortet diese Zeilen noch normal, je genau eine Antwort
       in Request-Reihenfolge.
    3. Die überlange Zeile selbst erhält **keine** Antwort. Alles danach im selben
       Datenblock und im Puffer wird verworfen.
    4. Der Server protokolliert den Fehler, stoppt die Motoren und schliesst die
       Verbindung.
    
    Das gilt **unabhängig von der Paketaufteilung**: Ob die gültigen Zeilen
    in früheren Aufrufen von `split_lines` oder in `complete_lines` geliefert
    werden, die Folge der beantworteten Requests ist dieselbe (Eigenschaftstest
    `test_valid_requests_before_overlong_line_independent_of_packet_split`,
    Prompt 027).
    
    Die `RobiAPI` sendet streng abwechselnd, also immer nur einen Request vor der
    Antwort. Der Fall „gültige und überlange Requests im selben Block“ entsteht
    deshalb nur bei Raw-Clients. Ein Client, der auf eine Antwort wartet, erhält
    nach dem Schliessen `""` (`Verbindung.receive`, 1 s) und hängt nicht.

## ADR-17 – Eine Runtime für headless (M8) und Webapp (M10)

- **Kontext:** M8 braucht einen separat startbaren TCP-Server mit laufender
  Simulation (100 Hz) für Integrationstests und Messungen. Die Integration in
  den FastAPI-`lifespan` folgt erst in M10. Eine zweite, dauerhafte
  Runtime-Architektur soll nicht entstehen (Prompt 028).
- **Entscheidung (Vorschlag):** `robiemu.runtime.Runtime` bündelt Simulation,
  Sim-Loop (`run_simulation_loop`) und `TcpServer` mit `start()`/`stop()`.
  `python -m robiemu --headless` startet sie direkt (`run_headless`,
  SIGINT/SIGTERM beenden kontrolliert und geben die Zeitstatistik aus). In M10
  startet `app.create_app` **dieselbe** `Runtime` im `lifespan` und ergänzt nur
  den Broadcast-Task.
- **Begründung:** Integrationstests und Messungen in M8 laufen auf genau der
  Laufzeitumgebung, die M10 weiterverwendet. Es gibt keinen Wegwerf-Code.
- **Alternativen:** Eigenes Startskript unter `examples/` (zweite Runtime,
  später doppelt zu pflegen); TCP-Server schon jetzt im `lifespan` (vorgezogenes
  M10, nicht verlangt).
- **Konsequenzen:** `runtime.py` ist ein I/O-Einstiegspunkt (Doctest-Ausnahme).
  Die reine Zeitlogik liegt in `realtime.py`. `Runtime.stop()` beendet zuerst
  den TCP-Server (Motorstopp), dann die Sim-Loop.
- **Umsetzung M10 (Prompt 040):** `app.create_app` startet im `lifespan`
  dieselbe `Runtime` mit **derselben** Simulation wie der Web-Controller und
  hängt den Broadcast mit `Runtime.spawn` als überwachten Task an. F-32
  behoben (Aufräumen bei Start-Fehler und -Abbruch, `stop()` mit `finally`),
  Ausfälle siehe ADR-21. `python -m robiemu` startet `uvicorn.Server` mit
  genau einem Worker (F-15).

## ADR-18 – Zustandsabhängiger Sensor-Cache in der Fassade

- **Kontext:** NFR-02. Eine Sensorabfrage kostete im Model 0,8–0,9 ms (ohne
  Fremdlast), auf E-Kernen 1,6 ms. `snapshot()` berechnete die Sensoren
  zusätzlich ein zweites Mal. Vorgaben aus Prompt 029: keine zeitbasierte
  Gültigkeit, keine veralteten Werte, `sensors.sense` bleibt rein, keine
  Transportlogik im Model, keine Änderung des beobachtbaren Verhaltens.
- **Entscheidung:** `Simulation._sensor_readings()` speichert das Ergebnis von
  `sense()` zusammen mit dem Schlüssel `(pose, scene, profile)`. Die Pose wird
  über Gleichheit verglichen, Szene und Profil über Identität (Profil im
  Schlüssel seit Prompt 030). `sensor_values()` und
  `snapshot()` verwenden diese Methode. Dazu kommen exakte Vorfilter im
  Sensorpfad (Bounding Boxes) und Randwände, die pro Spielfeldgrösse
  zwischengespeichert werden (F-20).
- **Begründung:** Ein Schlüssel aus genau den Eingaben von `sense()` kann nicht
  veralten und braucht keine Invalidierungsaufrufe in jeder Methode, die
  später vergessen werden könnten. Identität statt Gleichheit der Szene ist
  billig und sicher (eine gleiche, neue Szene rechnet nur unnötig neu).
- **Alternativen:**
  - Explizite Invalidierung in jeder verändernden Methode (fehleranfällig).
  - Zeitbasierter Cache (verboten, veraltete Werte).
  - Vorberechnung nach jedem Physikschritt (kostet CPU auch ohne Abfragen).
  - Tiefer Szenenvergleich (teuer).
- **Konsequenzen:**
  - Setzt unveränderliche Szenen und Profile voraus, deshalb F-30 vorgezogen
    (`Scene` und `Polygon` wandeln Listen in Tupel um, seit Prompt 030 auch
    `RobotProfile` und `FloorCharacteristic`).
  - Der Cache ist kein fachlicher Zustand. `sensor_cache_stats` dient nur der
    Messung.
  - Der Broadcast in M10 nutzt dieselben Messungen.
  - Ergebnis: Neuberechnung 128–166 µs, Treffer 0,3 µs (performance.md §2.3).

## ADR-19 – WebSocket-Vertrag: Struktur im Controller, Werte im Model

- **Kontext:** M9 braucht einen Vertrag für Snapshots und Browser-Aktionen.
  F-29 verlangt strikte Zahlen. Vorgabe Prompt 031: keine doppelte
  Geschwindigkeitsbegrenzung oder LED-Bereichslogik, keine Dateipfade aus
  Client-Nachrichten.
- **Entscheidung:**
  - `web.messages` prüft nur die **Struktur** (Typ, genaue Felder, `args`-Länge,
    Texte) und lehnt `NaN`/`Infinity` beim Einlesen ab. Die **Werte** gehen
    unverändert an Befehlsschicht und Model, das sie prüft
    (`geometry.finite_number`, `clamp_speed`, LED-Prüfung, Objekt-IDs).
  - Der Snapshot übernimmt für die Szene das Format der Szenendateien
    (`scene_io.scene_to_dict`) und ergänzt die Randwände als Polygone.
    TCP-Metadaten (`connection.tcp`) liefert der Controller, nicht das Model.
  - `command.args` sind positionsgleich wie im TCP-Protokoll.
  - `load_scene` wählt nur aus einem Katalog bekannter Szenen (Beispielszene,
    Startszene). Die vollständige Szenenauswahl folgt in M12.
- **Begründung:** Eine Quelle der Wahrheit für Wertebereiche (DRY), gleiche
  Regeln für TCP und Web. Das Szenenformat ist schon validiert und dokumentiert.
  Die View braucht keine Model-Konstanten (z. B. Wanddicke).
- **Alternativen:** JSON-Schema-Validierung inkl. Wertebereichen (doppelte
  Logik); Szene in eigenem Snapshot-Format (zweites Format); Szenen per
  Dateipfad laden (unsicher).
- **Konsequenzen:** Fehlermeldungen zu Werten kommen aus dem Model
  (z. B. „x muss eine Zahl sein, erhalten bool: True“). Der Snapshot wächst mit
  der Szene (Beispielszene ≈ 3,5 kB).

## ADR-20 – Manuelle Fahr- und LED-Befehle gesperrt bei verbundenem TCP-Client (OQ-25)

- **Kontext:** Web-UI und Steuerprogramm steuern dieselbe Simulation.
- **Entscheidung (Prompt 031):** Solange ein TCP-Client verbunden ist, lehnt
  der Web-Controller `drive`, `turn`, `setLeftDriveSpeed` und
  `setRightDriveSpeed` mit `error` ab. `stop` ist immer erlaubt und setzt nur
  die aktuellen Motorbefehle zurück (keine dauerhafte Not-Stopp-Sperre).
  Szenenbearbeitung, Positionieren, Pause, Reset und Szenenwechsel bleiben
  erlaubt. Prüfung und Ausführung ohne `await` dazwischen (R1).
- **Ergänzung (Prompt 037):** Auch `setPatternLED` ist gesperrt. Gesperrte
  Befehle: `web.actions.TCP_OWNED_COMMANDS`. Die Sperre gilt nur, solange
  der Client verbunden ist.
- **Begründung:** Das Programm hat während der Verbindung die Hoheit über
  Motoren und Pattern-LEDs; der Benutzer kann jederzeit anhalten und die
  Szene einrichten.
- **Konsequenzen:** Die Sperre liegt serverseitig in `web.actions`; die View
  (M11) kann die Fahrsteuerung zusätzlich ausgrauen, entscheidet aber nichts.

## ADR-21 – Überwachte Hintergrund-Tasks: Ausfall beendet die Anwendung

- **Kontext:** Sim-Loop und Broadcast laufen als asyncio-Tasks neben uvicorn
  und dem TCP-Server. Stürzt ein solcher Task ab, bemerkt asyncio das erst
  beim Aufräumen („Task exception was never retrieved“). Die Webseite und der
  TCP-Server würden weiterlaufen, die Simulation aber stillstehen (Prompt 040).
- **Entscheidung (Vorschlag, umgesetzt in M10):** `Runtime.spawn` startet
  überwachte Tasks. Ein done-Callback holt das Ergebnis jedes Tasks ab. Endet
  ein Task anders als durch `Runtime.stop()` (Ausnahme, normales Ende,
  fremder Abbruch), wird der Fehler protokolliert, in `Runtime.failure`
  festgehalten und **einmal** `on_failure` gemeldet. `python -m robiemu`
  beendet daraufhin den Server kontrolliert mit Exit-Code 1, headless ebenso.
- **Begründung:** Ein Emulator mit toter Simulationsschleife täuscht einen
  funktionierenden Zustand vor (Programme bekommen Antworten, der Robi bewegt
  sich nicht). Ein klarer Abbruch mit Log und Exit-Code ist für Benutzer und
  Tests eindeutig.
- **Alternativen:** Task automatisch neu starten (verdeckt Programmierfehler
  und kann den Zustand inkonsistent lassen); Fehler nur protokollieren (App
  läuft scheinbar weiter); Fehlerstatus im Snapshot anzeigen (möglich als
  Ergänzung, löst das Grundproblem nicht).
- **Konsequenzen:** Tests prüfen Absturz der Sim-Loop, normales Ende und
  Abbruch eines Tasks sowie das Fehlen unbeobachteter Task-Exceptions
  (`tests/integration/test_runtime_lifecycle.py`).
