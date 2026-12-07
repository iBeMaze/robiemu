# Offene Fragen und Widersprüche

Ergebnis der Anforderungsanalyse (Prompt 002). Gemäss `CLAUDE.md` werden
ungeklärte Anforderungen **nicht eigenmächtig** festgelegt. Jede Frage
enthält einen **Vorschlag**, der erst nach Bestätigung gilt.

Quellenkürzel: siehe [`robi_api.md`](robi_api.md#quellen).

Status: `offen` · `geklärt (Prompt NNN)` · `verworfen`

---

## A. Widersprüche in den Referenzen

### W-01 – Sensoranzahl: 10 oder 16 Werte?

- **Befund:** DOC4 (V4.1) und `RobiAPI.py` sehen 10 Sensorwerte vor (Index
  0–9, `sensorwerte = [0] * 10`). `Robi.py` (RP) liest dagegen in `anWand`,
  `drehGeschwindigkeit` und `wandFolgen` die Sensoren 2–15 (älterer Robi mit
  16 Werten, DOC1). Auch der Screenshot in der Aufgabenstellung zeigt
  Sensoren 0–15.
- **Konsequenz:** `Robi.py` stürzt mit der mitgelieferten `RobiAPI.py`
  **unabhängig vom Server** bei `readSensor(10)` mit `IndexError` ab. Sendet
  der Server 16 Werte, stürzt bereits `getDistSensorValues()` ab.
- **Frage:** Welches Robotermodell soll RobiEmu nachbilden? Und welche
  Steuerprogramme müssen *unverändert* laufen?
- **Vorschlag:** Robi V4.1 mit 10 Sensoren, weil das zur mitgelieferten
  RobiAPI und zu deinen Abgabeprogrammen (NBA) passt. `Robi.py` gilt
  dann als nicht unverändert lauffähig. → OQ-01, OQ-02
- Status: **geklärt (Prompt 005)**: Robi V4.1 (Python) mit 10 Sensoren ist das primäre Modell. Die 16-Sensor-Version muss vorerst nicht unterstützt werden; `Robi.py` (RP) ist damit keine Pflicht.

### W-02 – Polarität der Distanzsensoren

- **Befund:** NB/NBA behandeln *kleine* Werte als „Hindernis nah“
  (`< 100`, `< 400`), passend zu ToF-Distanzen (DOC4 §2.1.2). RP und das
  Beispiel in DOC4 §4.4 behandeln *grosse* Werte als Hindernis (`> 100`),
  passend zu Reflexlichtschranken (DOC1).
- **Frage:** Gilt für RobiEmu die ToF-Semantik (Wert = Distanz, klein = nah)?
- **Vorschlag:** Ja, ToF-Semantik (konsistent mit V4.1 und NBA). → OQ-04
- Status: **geklärt (Prompt 006)**: ToF-Semantik gemäss Robi V4.1. Kleine Werte = kleine Distanz, grosse Werte = grosse Distanz (SEN-06). Messbereich und Maximalwert bleiben offen und konfigurierbar (PAR-01, PAR-02).

### W-03 – Polarität und Skala der Bodensensoren

- **Befund:** In NB, NBA und RP `kanteFolgenMitZweiSensoren` gilt `< 400` als
  **hell**. In RP `kanteFolgenMitEinemSensor`, RP `fahrenUeberStreifen`,
  DOC4-Beispiel und DOC1 Sumpf gilt `> 100` als hell bzw. `<= 100` als dunkel.
  Der Screenshot zeigt 255 auf weissem Grund.
- **Frage:** Welche Werte liefert der Bodensensor für hell und dunkel, und
  welcher Bereich gilt?
- **Vorschlag:** Hell → kleiner Wert, dunkel → grosser Wert, Schwelle 400
  wie in NBA. Die konkreten Werte klären wir (OQ-05). Optional prüfen wir sie
  mit RobiSim3D (OQ-16).
- Status: **geklärt (Prompt 006)**: Semantik gemäss `RobiV0_Abgabe.ipynb`. Unter 400 = hell, ab 400 = dunkel, grüne Markierungen = dunkel (SEN-07, SEN-08). Konkrete Werte und Kennlinien bleiben konfigurierbar (PAR-04).

### W-04 – Reaktion auf unbekannte Requests

- **Befund:** Laut DOC4 Anhang A reagiert der Robi auf unbekannte Requests
  „einfach nicht“. `Verbindung.receive()` blockiert jedoch ohne Timeout
  (`recv(1)` ohne Socket-Timeout). Ein Client hinge damit für immer.
- **Frage:** Soll RobiEmu auf unbekannte oder fehlerhafte Requests
  antworten?
- **Vorschlag:** Mit einer leeren Zeile antworten und den Fehler im
  Emulator protokollieren bzw. anzeigen. So bleiben Clients lauffähig.
- Status: **geklärt (Prompt 005, präzisiert Prompt 025)**: Unbekannte und fehlerhafte Requests ergeben `ProtocolError`; der Server antwortet mit genau einer leeren Zeile und protokolliert den Fehler, ohne Zustandsänderung (COM-08). Leere Zeilen bleiben unbeantwortet. Verhalten des Original-Robi (keine Reaktion laut DOC4) unbestätigt.

### W-05 – `setPatternLEDColor` sendet `setPatternLED`

- **Befund:** `RobiAPI.setPatternLEDColor(r, c, color)` sendet
  `setPatternLED r c <int>`, nicht `setPatternLEDColor`. Der Server muss den
  dritten Parameter deshalb als bool (`True`/`False`/`true`/`false`) **oder**
  als Ganzzahl interpretieren. Die Farbkodierung ist undokumentiert.
- **Vorschlag:** Beide Formen akzeptieren, Gross-/Kleinschreibung bei bool
  ignorieren. Farbkodierung → OQ-11.
- Status: **geklärt (Prompt 025)**: `True`/`False` in beliebiger Schreibweise und Ganzzahlen werden akzeptiert; 0 = aus, sonst vorläufig an (LED-02). Farbkodierung offen (OQ-11).

### W-06 – Drehrichtung von `turn(+speed)`

- **Befund:** Laut RP `drehGeschwindigkeit` folgt auf eine Berührung links
  „rechts drehen“ mit positivem Wert, also `turn(+)` = rechts bzw. im
  Uhrzeigersinn. In NB `hellemGegenstandFolgen` folgt auf
  `sensor2 > sensor3` (Objekt rechts näher) `turn(-100)`, was eher auf
  `turn(-)` = rechts hindeutet. Die Logik dort ist allerdings
  studentisch und nicht verifiziert.
- **Frage:** Welche Richtung hat `turn` mit positivem Wert beim realen Robi
  bzw. in RobiSim3D?
- **Vorschlag:** `turn(+)` = im Uhrzeigersinn (rechts), gemäss Musterlösung RP.
- Status: **teilweise geklärt (Prompt 013)**: `turn(+)` dreht vorläufig im Uhrzeigersinn. Der Drehsinn der RobiAPI ist unabhängig vom mathematischen Koordinatensystem; das Vorzeichen bleibt im `RobotProfile` konfigurierbar (MOT-13). Die tatsächliche Drehrichtung muss noch validiert werden (PAR-09, OQ-16).

### W-07 – Form und Abmessungen des Roboters

- **Befund:** V4.1 ist rechteckig mit Stützrad (DOC4 S. 5). Der Screenshot
  der Aufgabenstellung und DOC1 zeigen eine runde Scheibe.
- **Frage:** Welche Form und welche Abmessungen soll der emulierte Robi haben?
- **Vorschlag:** Folgt aus der Antwort auf W-01. Bei V4.1 rechteckig.
  Abmessungen → OQ-06.
- Status: **teilweise geklärt (Prompt 005)**: Form gemäss Robi V4.1 (rechteckig, DOC4 S. 5). Abmessungen weiterhin offen (OQ-06).

### W-08 – Sensorbelegung „links/rechts“ im Hinweis von DOC4 §6.12

- **Befund:** DOC4 nennt „vorne (Sensor 2–3), links (Sensoren 4–6) oder
  rechts (Sensoren 5–7)“. Das überlappt und passt nicht zur Abbildung
  (links = 4, 6; rechts = 5, 7). Vermutlich ein Überbleibsel aus DOC1
  (links 4–6, rechts 10–12).
- **Vorschlag:** Massgebend ist die Abbildung in DOC4 S. 5 (gerade = links,
  ungerade = rechts).
- Status: offen

---

## B. Offene Fragen

### Umfang und Kompatibilität

- **OQ-01 – Massgebende Steuerprogramme:** Welche Programme gelten als „die
  Steuerprogramme, die Sie im ersten Jahr programmiert haben“ (AUF Anf. 4)?
  Nur deine Abgabe `RobiV0_Abgabe.ipynb`, auch die Vorlage `RobiV0.ipynb`
  und die Musterlösung `Robi.py`, oder weitere Programme, die nicht in
  `references/` liegen?
  *Vorschlag:* NBA und NB als Pflicht, RP als Referenz.
  Status: **teilweise geklärt (Prompt 005)**. Primäre Grundlage sind die
  Programme aus `RobiV0_Abgabe.ipynb`. Die endgültige Abnahmeliste wird separat
  festgelegt.
- **OQ-02 – Unveränderte Client-Bibliothek:** Müssen `RobiAPI.py` und
  `Verbindung.py` *unverändert* funktionieren? Dürfen Steuerprogramme nur
  Host und Port ändern?
  *Vorschlag:* Ja, unverändert. Nur Hostname und Port werden angepasst.
  Status: **geklärt (Prompt 005)**. Die originale `RobiAPI.py` ist primäre
  Grundlage der Kompatibilität (KOMP-02).
- **OQ-03 – Mehrere Robis:** Soll RobiEmu mehrere Robis gleichzeitig
  unterstützen, z. B. „ein Robi folgt einem anderen“ (DOC4 §6.5), oder genügt
  einer?
  *Vorschlag:* Einer. Mehrere sind eine optionale Erweiterung.

### Sensoren

- **OQ-04 – Distanzsensoren:** Einheit (mm?), Messbereich (min/max), Wert
  „kein Objekt in Reichweite“, Öffnungswinkel (Strahl oder Kegel),
  Rauschen ja/nein? Sollen Wände bzw. der Spielfeldrand erkannt werden?
  *Vorschlag:* Distanz in mm als Ganzzahl, idealer Strahl ohne Rauschen.
  Für den Wert ohne Objekt einen festen Maximalwert (Zahl zu klären).
  Status: **teilweise geklärt (Prompt 006)**. Semantik festgelegt (W-02).
  Einheit, Messbereich, Maximalwert und Strahlmodell sind offen und als
  physikalische Parameter PAR-01…03 ausgewiesen (Validierung über OQ-16).
  Stand M5 (Prompt 019): vorläufig mm, 0–1000, ohne Treffer 1000, idealer Strahl;
  im Hindernis 0 (SEN-11). Kalibrierung offen (OQ-16).
- **OQ-05 – Bodensensoren:** Wertebereich und Werte für Weiss, Schwarz und
  die **grünen Bodenmarkierungen** (AUF Anf. 1)? Gilt Grün als „dunkel“?
  Messfläche (Punkt oder Fläche)?
  *Vorschlag:* Weiss ≈ niedrig, Schwarz ≈ hoch, Grün als dunkel (über
  Schwelle 400). Messung als Punkt.
  Status: **teilweise geklärt (Prompt 006)**. Semantik inkl. Grün = dunkel
  festgelegt (W-03). Konkrete Werte und Messfläche sind offen (PAR-04, PAR-05).
  Stand M5 (Prompt 019): vorläufig weiss 100, schwarz 900, grün 700, Schwelle 400,
  Punktmessung; Kennlinie mit Farbtonregel für Grün. Kalibrierung offen (OQ-16).

### Bewegung und Physik

- **OQ-06 – Physikalische Parameter:** Abmessungen des Robi, Radabstand,
  Raddurchmesser, Geschwindigkeit in mm/s bei `speed = 100`, Sensorpositionen
  in mm?
  *Vorschlag:* Die Werte schätzen und aus den Zeitangaben der Programme
  kalibrieren (z. B. `turn(100)` 1200 ms ≈ 90°, siehe robi_api.md §5).
  Alle Werte konfigurierbar machen.
  Status: **teilweise geklärt (Prompt 013)**. Alle Parameter sind konfigurierbar
  (MOT-12). Vorläufige Werte werden als Annahmen gekennzeichnet und begründet
  (PAR-06). Vorläufige Kalibrierung aus NBA `einparken`: ω_max ≈ 1.396 rad/s
  (MOT-11, PAR-07). Die Zahlenwerte bleiben zu validieren (OQ-16).
- **OQ-07 – Dynamik:** Ändert sich die Geschwindigkeit sofort oder mit
  Beschleunigungsrampe? Was passiert bei Werten ausserhalb von [-100, 100]
  (begrenzen oder ignorieren)?
  *Vorschlag:* Sofortige Änderung, Werte auf [-100, 100] begrenzen.
  Status: **geklärt (Prompt 013)**: Sollwerte werden unmittelbar übernommen,
  keine Rampe, keine elektrische Motorphysik, Begrenzung auf [-100, 100]
  (MOT-06, MOT-08).
- **OQ-09 – Kollisionen:** Was passiert, wenn der Robi ein Hindernis oder eine
  Wand berührt (anhalten, abgleiten, Hindernis schieben)? Gibt es eine
  Spielfeldbegrenzung?
  *Vorschlag:* Der Robi wird blockiert und kann nicht in Hindernisse
  eindringen. Das Spielfeld ist von Wänden umgeben.
  Stand M2: Randwände sind pro Szene konfigurierbar (`arena.walls`, Standard
  `true`).
  Status: **geklärt (Prompt 013)**: Bei einer Kollision wird die Bewegung
  blockiert, die Motor-Sollwerte bleiben erhalten. Rückwärtsfahren und
  Wegdrehen bleiben möglich (ENV-07). Umsetzung in M4.
  Ergänzt (Prompt 015): Kreis-Footprint freigegeben (ADR-11), Radius
  umschliesst die Kontur bezüglich Achsmitte; kein Überspringen dünner
  Hindernisse (ENV-10); Herauslösen aus manuell erzeugter Überlappung
  (ENV-11); Encoder nur bei ausgeführter Bewegung (ENC-03).
  Angepasst (Prompt 016): Kreis um die Gehäusemitte statt um die Achsmitte;
  Mittelpunkt und Radius im Profil, Radius umschliesst auch die Räder. Umgesetzt in M4.

### Kommunikation

- **OQ-08 – Port:** Fester Port 3000 (wie RobiSim3D, passend zu deinen
  Programmen mit `localhost:3000`), 2000 (realer Robi), zufälliger freier Port
  (alter RobiSim, Screenshot `port 53292`) oder konfigurierbar?
  *Vorschlag:* Standard 3000, konfigurierbar, Anzeige in der GUI.
  Status: **geklärt (Prompt 028)**: Adresse 127.0.0.1, Port 3000, konfigurierbar
  (`--tcp-port`), Port 0 = automatisch, gebundener Port abfragbar (COM-12).
  Anzeige in der GUI in M11.
- **OQ-14 – Zweite Verbindung:** Wie soll sich RobiEmu verhalten, wenn bereits
  ein Client verbunden ist (ablehnen, warten lassen, bestehende trennen)?
  *Vorschlag:* Neue Verbindung sofort schliessen und in der GUI melden.
  Status: **geklärt (Prompt 028)**: höchstens ein Client. Weitere Verbindungen
  werden sofort geschlossen und protokolliert, ohne Wirkung auf Status und
  Motoren der bestehenden Sitzung (COM-09, R2). Meldung in der GUI in M11.
  Verhalten des Original-Robi unbestätigt.
- **OQ-15 – Verbindungsende und Timeout:** Sollen die Motoren stoppen, wenn
  der Client die Verbindung trennt oder abstürzt? Soll das Inaktivitäts-Timeout
  (~1 min, DOC4) nachgebildet werden?
  *Vorschlag:* Ja, Motoren stoppen beim Trennen. Timeout 60 s, konfigurierbar.
  Status: **geklärt (Prompt 028)**: Timeout 60 s, konfigurierbar. Der Timer wird
  nur bei vollständigen, nicht-leeren Requests zurückgesetzt. Disconnect,
  Abbruch und Timeout führen zu Motorstopp und `idle`. Sofort neu verbindbar
  (COM-10, COM-11). Ob der Original-Robi den Timer genauso zurücksetzt, ist
  unbestätigt.
- **OQ-12 – Parameterformate:** Sollen Gleitkommazahlen (`drive 50.0`),
  zusätzliche Leerzeichen oder fehlende Parameter toleriert werden?
  *Vorschlag:* Tolerant parsen (float → int). Fehlerhafte Requests mit leerer
  Zeile beantworten und protokollieren.
  Status: **geklärt (Prompt 025)**: Regeln in COM-16 (Leerraum toleriert,
  Dezimalzahlen erlaubt, Rundung/Begrenzung nur im Model, LED-Indizes ganzzahlig,
  NaN/Infinity/fehlende oder zusätzliche Parameter → `ProtocolError`).
- **OQ-13 – Gross-/Kleinschreibung:** Befehlsnamen exakt (`drive`) oder
  case-insensitiv?
  *Vorschlag:* Case-insensitiv akzeptieren.
  Status: **geklärt (Prompt 025)**: case-insensitiv (COM-15).

### LEDs und Encoder

- **OQ-10 – Encoder:** Es gibt keinen API-Befehl zum Abfragen. Sollen
  Encoder trotzdem simuliert und in der GUI angezeigt werden (528
  Schritte/Umdrehung)?
  *Vorschlag:* Simulieren und anzeigen, kein Protokollbefehl.
  Status: **geklärt (Prompt 013)**: Encoder werden simuliert und später in
  der View angezeigt. Auflösung gemäss V4.1 (528 Schritte/Umdrehung),
  Vorzeichen gemäss tatsächlicher Radbewegung (ENC-01, ENC-02).
- **OQ-11 – LEDs:** Sollen die Pattern-LEDs (4×3) und Status-LEDs (Battery,
  Wifi, Client) in der GUI dargestellt werden? Welche Farben stehen hinter
  `setPatternLEDColor(r, c, color)`?
  *Vorschlag:* Ja, darstellen. Client-LED rot/blau je nach Verbindung.
  Farbkodierung offen, vorerst Ganzzahl ≠ 0 als „an“ werten.
  Status: **teilweise geklärt (Prompt 025)**: Ganzzahl 0 = aus, ≠ 0 = vorläufig an
  (LED-02). Farbkodierung und Darstellung in der GUI offen (M11).

### Simulationsumgebung und Benutzeroberfläche

- **OQ-17 – Darstellung:** 2D-Draufsicht wie im Screenshot der
  Aufgabenstellung oder 3D wie RobiSim3D?
  *Vorschlag:* 2D-Draufsicht.
  Status: **geklärt (Prompt 003)**. Browser-Visualisierung mit HTML5 Canvas
  oder SVG, also 2D. Wahl SVG vorgeschlagen in ADR-08.
- **OQ-18 – GUI-Framework:** Gibt es Vorgaben (z. B. nur Standardbibliothek
  mit `tkinter`) oder sind Drittbibliotheken wie `pygame`, `PySide6` oder
  `arcade` erlaubt?
  *Vorschlag:* `tkinter` (keine Installation nötig). Entscheidung bei dir.
  Status: **geklärt (Prompt 003)**. MVC als lokal gehostete Webapp: FastAPI,
  HTML, CSS, Vanilla JS, WebSocket (ADR-01, ADR-02).
- **OQ-19 – Szenen:** Welche Szenen bzw. Parcours werden benötigt (z. B. je
  eine pro Übungsaufgabe: Garage, Kante, Streifen, zwei Strecken, Wand)?
  Sollen Szenen gespeichert und geladen werden können (wie RobiSim3D)?
  *Vorschlag:* Vordefinierte Szenen für die Programme aus OQ-01. Speichern
  und Laden als optionale Erweiterung.
- **OQ-20 – Interaktion:** Welche Interaktionen braucht es: Robi und
  Hindernisse verschieben und drehen, Hindernisse während der Laufzeit
  entfernen (nötig für `fahrenUndVorHindernisWarten`), Hand bzw. Objekt
  bewegen (`hellemGegenstandFolgen`), Fahrspur anzeigen, Sensorstrahlen
  anzeigen, Reset, Pause?
  *Vorschlag:* Verschieben, Drehen, Entfernen, Fahrspur, Sensorstrahlen,
  Reset. Alles andere optional.
- **OQ-21 – Sensorwert-Anzeige:** Wie sollen die Sensorwerte angezeigt werden
  (an den Sensoren im Bild wie im Screenshot, als separate Tabelle oder
  beides)?
  *Vorschlag:* Beides.

### Organisation und Bewertung

- **OQ-16 – RobiSim3D als Referenz:** Darfst bzw. kannst du RobiSim3D
  (Windows) starten und mit einem kleinen Skript reale Referenzwerte erfassen
  (Sensorwerte, Geschwindigkeit, Drehrichtung)? Damit liessen sich W-02,
  W-03, W-06 und OQ-04 bis OQ-06 objektiv klären.
- **OQ-22 – Zielplattform und Python-Version:** Auf welchem Betriebssystem
  findet die Vorführung statt (Linux, Windows, macOS)? Ist Python 3.12 als
  Mindestversion in Ordnung?
- **OQ-23 – Termin und Abgabeform:** Wann genau ist die Abnahme („Ende des
  Semesters“, AUF)? Was wird abgegeben (Repository, Bericht, Video)?
- **OQ-24 – Dokumentation der Problemzerlegung:** Welche Form erwartet der
  Dozent (Markdown im Repo, Diagramme, separates PDF)? Das Kriterium zählt
  25 %.

### Neu aus dem Architekturentwurf (Prompt 003)

- **OQ-25 – Manuelle Steuerung vs. TCP:** Darf der Benutzer den Robi über
  das Web-UI fahren, während ein Steuerprogramm verbunden ist? Wenn ja, wer
  hat Vorrang?
  *Vorschlag:* Manuelle Fahrbefehle sind gesperrt, solange ein TCP-Client
  verbunden ist. Szenen-Aktionen (Hindernis entfernen usw.) bleiben erlaubt.
  Status: **geklärt (Prompt 031)**: Gesperrt sind `drive`, `turn`,
  `setLeftDriveSpeed` und `setRightDriveSpeed`, serverseitig und ohne `await`
  zwischen Prüfung und Ausführung (R1). `stop` bleibt jederzeit erlaubt und
  setzt nur die aktuellen Motorbefehle zurück, keine dauerhafte
  Not-Stopp-Verriegelung. Szenenbearbeitung, Positionieren, Pause und Reset
  bleiben möglich. UI-12, M9.
  **Ergänzt (Prompt 037):** Das Steuerprogramm hat während der Verbindung
  die Hoheit über Motoren **und Pattern-LEDs**. Manuelle `setPatternLED`
  aus dem Web-UI sind deshalb ebenfalls gesperrt. Die frühere Auslegung der
  KI („`setPatternLED` bleibt erlaubt“) ist damit ersetzt. Weiterhin erlaubt:
  `stop`, Sensorabfragen (Sensorwerte stehen in jedem Snapshot),
  Szenenbearbeitung, Positionieren des Robi, Pause, Reset und Szenenwechsel.
  Die Sperre endet mit der Verbindung (kein Latch).
- **OQ-26 – Robi ziehen während eines Programms:** Soll der Robi während des
  Ziehens angehalten werden, wie in RobiSim3D („markierter Robi bewegt sich
  nicht“, DOC4 §2.2.3)?
  *Vorschlag:* Ja, die Simulation pausiert, solange der Robi gezogen wird.
- **OQ-27 – Kopie der Clientbibliothek im Repository:** Dürfen
  `RobiAPI.py`, `Verbindung.py` und `Sanduhr.py` (Code des Dozenten)
  unverändert als Test-Fixture ins Repository? Und sollen die Notebooks bzw.
  Programme als `.py` ebenfalls hinein (ADR-13)? Zusammenhang: Soll
  `references/` in `.gitignore` (offene Frage aus Prompt 001)?
  *Vorschlag:* Clientbibliothek und eigene Programme ins Repo, PDFs und
  Simulator via `.gitignore` ausschliessen.
  Status: **geklärt (Prompt 029)**: `RobiAPI.py` und `Verbindung.py` bleiben
  unter `references/` und **ausserhalb des Git-Repositories**. Keine
  Veröffentlichung ohne Freigabe oder Lizenz. Fehlende Dateien → die
  Kompatibilitätstests werden ausdrücklich übersprungen. Vorhandene Dateien
  mit abweichendem SHA-256 → Test schlägt mit verständlicher Meldung fehl.
  Alle übrigen Tests laufen ohne die Dateien (geprüft: 805 passed, 8 skipped).
  Ein Test stellt sicher, dass Git keine Referenzdateien verfolgt (ADR-13).

### Neu aus Paket 2 (Prompt 006)

- **OQ-28 – Verhalten bei zu langer Request-Zeile (COM-14):** Überschreitet
  eine Zeile bzw. der unvollständige Pufferrest die Grenze (Default 1024
  Bytes), wird nach dem Vorschlag in ADR-16 die **Verbindung geschlossen**
  und der Fehler gemeldet. Die `RobiAPI` hängt dabei nicht: Bei geschlossener
  Verbindung liefert `receive()` nach 1 s `""`.
  Alternative: Bytes bis zum nächsten Zeilenende verwerfen und die Zeile als
  ungültigen Request mit einer leeren Zeile beantworten (komplexer).
  *Vorschlag:* Verbindung schliessen (einfacher; legitime Requests sind
  höchstens ca. 25 Bytes lang).
  Status: **geklärt (Prompt 025)**: 1024 Bytes ohne Zeilenende; `LineTooLongError`;
  vorangehende gültige Zeilen werden beantwortet, dann Puffer verwerfen, protokollieren,
  Motoren stoppen, Verbindung schliessen (COM-14; Umsetzung M8).

