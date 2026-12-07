# Review-Findings: kritische Prüfung

> **Prompt 004.** Eine externe KI hat den Repository-Stand (Commit `7e9b9b3`)
> geprüft und 10 Findings (F-01…F-10) gemeldet. Jedes Finding wurde hier
> **am Code bzw. an der Dokumentation überprüft**, teils experimentell.
> **Status:** Bewertung abgeschlossen. Entscheide des Benutzers in Prompt 005
> (siehe unten). **Paket 1 umgesetzt (Prompt 005)**, Pakete 2–6 warten auf
> einzelne Freigabe.

Vorbemerkung: Model-, Controller- und View-Code existieren noch nicht. F-01
bis F-07 betreffen deshalb den **Entwurf** (Dokumente aus Prompt 003). F-08
bis F-10 betreffen den **bestehenden Code** des Prompt-Tagebuch-Hooks.

## Übersicht

| ID | Kurzbeschreibung | Bewertung | Schwere | Prüfmethode |
|----|------------------|-----------|---------|-------------|
| F-01 | mm/Grad/SVG-Koordinaten statt SI und mathematisches System | **teilweise zutreffend** (Entwurf, kein Code) | niedrig (jetzt kostenlos änderbar) | Dokumentprüfung |
| F-02 | Race Conditions trotz einer Event-Loop | **zutreffend** (Aussage in der Doku falsch) | mittel | Dokumentprüfung, Analyse |
| F-03 | Langsame WebSocket-Clients blockieren den Broadcast | **zutreffend** (Lücke im Entwurf) | mittel | Dokumentprüfung |
| F-04 | Abhängigkeit M9 → M7 fehlt | **zutreffend** | niedrig | Dokumentprüfung |
| F-05 | CRLF über Paketgrenzen nicht explizit getestet | **zutreffend**, Folge gravierender als gemeldet | **hoch** | Experiment mit Original-`RobiAPI` |
| F-06 | 1000 Req/s nicht durch Messung belegt | **zutreffend**; eigene Lastschätzung zudem zu tief | mittel | Messung (Basislinie) |
| F-07 | Doctest-Pflicht gilt auch für private Funktionen | **zutreffend** (Widerspruch in test_strategy §7) | mittel | Dokument- und Code-Prüfung (AST) |
| F-08 | Hook nutzt `fcntl`, nicht unter Windows lauffähig | **zutreffend** | niedrig bis mittel | Experiment (fcntl-Fehlen simuliert) |
| F-09 | Duplikaterkennung verwirft absichtliche Wiederholungen | **zutreffend** (bekannter, offener Kompromiss aus Prompt 001) | **hoch** | Experiment |
| F-10 | Überschriften im Prompt verfälschen Nummerierung und Prüfung | **teilweise zutreffend**, dazu eine **gravierendere Variante (F-10c)** | **hoch** | Experiment |

Zusätzlich gefunden (nicht im Review gemeldet): **F-10c** (Hook stürzt
dauerhaft ab), **F-06b** (Lastprofil um Faktor > 10 unterschätzt),
**F-08b** (das Sicherheitsnetz in `main()` greift bei Importfehlern nicht).

---

## F-01 – Einheiten und Koordinatensystem

**Prüfung:** `architecture.md` §3.1 legt fest: „mm, Sekunden, Grad an der
Schnittstelle, intern Radiant. x nach rechts, y nach unten (wie SVG), positiv
im Uhrzeigersinn.“ Das Model „verwendet“ das noch nicht, weil es keinen Code
gibt. Es ist aber so entworfen.

**Bewertung: teilweise zutreffend.** Formal verletzt der Entwurf keine
Anforderung, eine SI-Pflicht gibt es nicht. Der Kern der Kritik ist jedoch
berechtigt:
- „wie SVG“ koppelt das Model an eine Darstellungstechnologie der View. Das
  widerspricht der geforderten Unabhängigkeit des Models (ADR-05).
- Die Standardformeln des Differentialantriebs gelten im mathematischen
  System (y nach oben, positiv im Gegenuhrzeigersinn). Ein gespiegeltes
  System erzeugt leicht Vorzeichenfehler.
- Gemischte Einheiten (mm und Grad aussen, Radiant innen) verlangen
  Umrechnungen an vielen Stellen.

**Auswirkung:** keine Fehlfunktion, aber höheres Risiko von Vorzeichen- und
Einheitenfehlern. Eine Änderung kostet **jetzt nichts**, nach M1 wäre sie
teuer.

**Korrekturvorschlag:**
- Model durchgehend in **SI**: m, s, rad, m/s, rad/s.
- **Mathematisches Koordinatensystem:** x nach rechts, y nach oben, Winkel
  0 = +x, positiv im Gegenuhrzeigersinn.
- Umrechnungen nur an den Rändern:
  - Sensorwerte in mm (Ganzzahl) über die Kennlinie in `sensors`
  - Protokoll-`speed` [-100, 100] → m/s über das Profil
  - `turn(+)` = im Uhrzeigersinn (Vorschlag aus W-06) → negative
    Winkelgeschwindigkeit, gekapselt in `robot`
  - die View spiegelt y per SVG-Transformation (`scale(1,-1)`). Das ist reine
    Darstellung, keine Physik.
- WebSocket-Snapshot und Szenendateien ebenfalls in SI.
- Anpassen: `architecture.md` §3.1/§3.3/§3.4, `problem_decomposition.md`
  (Funktionsnamen wie `speed_to_mm_per_s`), `CLAUDE.md` (Regel ergänzen).

## F-02 – Race Conditions in einer Event-Loop

**Prüfung:** `architecture.md` §4 („Es braucht keine Locks, und Race
Conditions sind ausgeschlossen“) und ADR-02 („Race Conditions sind
ausgeschlossen“).

**Bewertung: zutreffend.** Die Aussage ist zu absolut. Kooperatives
Multitasking verhindert nur Unterbrechungen **zwischen** `await`-Punkten.
Konkrete Risiken im Entwurf:
1. **Check-then-act über `await`** in der Sitzungsverwaltung: „ist bereits ein
   Client verbunden?“ → `await` → „Client setzen“. Zwei gleichzeitige
   Verbindungen könnten beide zugelassen werden (verletzt COM-09).
2. **Iteration über die WebSocket-Client-Menge** im Broadcast, während
   `await send()` läuft. Inzwischen verbindet oder trennt sich ein Client
   (`RuntimeError: Set changed size during iteration`).
3. **Zustandsänderung zwischen Lesen und Senden:** Wird ein Snapshot mehrfach
   statt einmal erzeugt, sehen Clients unterschiedliche Zustände.
4. **Aushungern:** Ein Client, der viele Requests auf einmal sendet
   (Pipelining), liefert `readline()` aus dem Puffer, ohne dass die Loop
   suspendiert. Sim-Loop und Broadcast würden dann verzögert. Die
   `RobiAPI` arbeitet strikt im Request/Response-Takt und suspendiert deshalb
   pro Request. Ein Raw-Socket-Test könnte das Problem aber auslösen.

Weiterhin richtig ist: Weil die Model-Methoden synchron sind (kein `await`),
ist **jeder einzelne Model-Aufruf atomar**. Locks im Model sind nicht nötig.

**Korrekturvorschlag:**
- Aussage in §4 und ADR-02 präzisieren: „Atomarität pro synchronem
  Model-Aufruf, keine Locks im Model. Race Conditions an `await`-Punkten
  werden durch Regeln R1–R4 vermieden.“
- **R1:** Die Model-API ist vollständig synchron. Ein Controller-Befehl führt
  Lesen und abhängiges Schreiben ohne `await` dazwischen aus.
- **R2:** Prüfung und Belegung der Sitzung erfolgen ohne `await` dazwischen.
- **R3:** Der Broadcast iteriert über eine **Kopie** der Client-Menge und
  erzeugt den Snapshot **einmal** pro Tick (unveränderlich).
- **R4:** Der TCP-Handler gibt nach N verarbeiteten Zeilen ohne Suspendierung
  mit `await asyncio.sleep(0)` ab.
- Tests ergänzen: zwei gleichzeitige TCP-Verbindungsversuche,
  WebSocket-Verbindungen während des Broadcasts aufbauen und trennen,
  gepipelinte Requests bei laufender Sim-Loop (die Echtzeit-Drift wird
  gemessen).

## F-03 – Langsame WebSocket-Clients

**Prüfung:** Laut `architecture.md` §4 sendet ein Broadcast-Task „snapshot()
→ alle WS“. Wie mit langsamen oder hängenden Clients umgegangen wird, ist
nicht spezifiziert.

**Bewertung: zutreffend (Lücke).** Sendet der Broadcast-Task nacheinander mit
`await ws.send_json(...)`, verzögert ein Client mit vollem Sendepuffer die
Zustellung an **alle** anderen Browser. Simulation und TCP sind davon nicht
direkt betroffen, weil sie eigene Tasks sind. Das gilt aber nur, solange der
Broadcast nicht in der Sim-Loop erwartet wird. Auch das ist bisher nicht
festgehalten.

**Korrekturvorschlag:**
- Pro WebSocket-Client eine **Warteschlange mit Grösse 1 („latest wins“)**
  und ein eigener Sender-Task. Der Broadcast legt nur den neuen Snapshot ab
  (ohne `await`), ältere werden verworfen. Ein langsamer Client verpasst
  Zwischenstände, bremst aber niemanden.
- Sende-Timeout (z. B. 1 s). Bei Timeout oder Fehler wird der Client
  entfernt.
- Festhalten: Die Sim-Loop wartet nie auf den Broadcast.
- Test: Ein künstlich langsamer Client darf die Snapshot-Rate eines zweiten
  Clients nicht senken (gemessen).
- Anpassen: `architecture.md` §2.2/§4, ADR-07, `test_strategy.md` §4.3.

## F-04 – Abhängigkeit M9 → M7

**Prüfung:** `implementation_plan.md`: `M6 --> M9`, aber `M7` (enthält
`controller.commands`) fehlt als Voraussetzung. Laut `architecture.md` §2.2
und §3.3 übersetzt `web.messages` die Nachricht `command` in
`Command`-Objekte aus `controller.commands`.

**Bewertung: zutreffend.** Ohne M7 kann M9 die Befehlsnachrichten nicht
umsetzen. Die Aussage „M8/M9 unabhängig“ bleibt richtig, weil M9 nur die
Befehlsschicht braucht, nicht das TCP-Protokoll.

**Korrekturvorschlag:** M7 aufteilen in **M7a** `controller.commands` und
**M7b** `controller.tcp.protocol`. Abhängigkeiten: M6 → M7a → M7b → M8 und
M7a → M9. Damit bleiben die Teilprobleme maximal unabhängig.

## F-05 – CRLF über Paketgrenzen

**Prüfung:** `test_strategy.md` §4.1 nennt „ein Request über mehrere Pakete,
gemischte Zeilenenden“, aber nicht den Fall, dass **`\r` und `\n` in
verschiedenen Paketen** ankommen. Gleichzeitig soll `\r` allein als
Zeilenende gelten (DOC4: „CR und/oder LF“), und laut COM-08 wird **jeder**
Request beantwortet.

**Bewertung: zutreffend, und gravierender als gemeldet.** Würde ein über
Pakete geteiltes `\r\n` als zwei Zeilenenden gezählt, entstünde eine leere
Zusatzzeile. Nach COM-08 würde sie mit einer **zusätzlichen Antwort**
quittiert. Das Experiment mit der originalen `RobiAPI` zeigt die Folge:

```text
1. getDistSensorValues -> sensorwerte: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
2. getDistSensorValues -> sensorwerte: [11, 22, 33, 44, 55, 66, 77, 88, 99, 10]
```

Ab diesem Moment sind **alle Antworten um eine verschoben**. Das
Steuerprogramm liest dauerhaft veraltete Sensorwerte, und zwar ohne
Fehlermeldung. Das wäre ein schwer zu findender Fehler.

**Korrekturvorschlag:**
- Zeilentrenner als **zustandsbehafteter** Splitter: CR, LF und CRLF
  beenden je **eine** Zeile. Ein LF, das direkt auf ein CR folgt, wird
  ignoriert, auch über Paketgrenzen (Zustand „CR anhängig“).
- **Leere Zeilen** sind keine Requests und werden **nicht** beantwortet.
  COM-08 entsprechend präzisieren: „Jeder nicht-leere Request wird
  beantwortet.“ Das muss der Benutzer bestätigen.
- Explizite Tests:
  - Doctests: `"drive 10\r"` + `"\n"` in zwei Aufrufen ergibt genau 1 Zeile;
    jedes Byte einzeln; `"a\rb\n"`; `"\r\n\r\n"` ergibt 0 Requests
  - Integrationstest: Raw-Socket sendet Byte für Byte, erwartet wird genau
    eine Antwort pro Request
  - Regressionstest „Antwortverschiebung“ mit der Original-`RobiAPI`
- Anpassen: `problem_decomposition.md` 2.2.1, `test_strategy.md` §4.1,
  `requirements.md` COM-08, `robi_api.md` §3.1.

## F-06 – Performance-Aussagen ohne Messung

**Prüfung:** `architecture.md` §4 („1000 Requests/s sind für asyncio
problemlos“), ADR-02 („skaliert problemlos auf tausende … Requests pro
Sekunde“). Belegt ist das nicht. Die Messung war erst für M8 geplant
(test_strategy §4.2).

**Bewertung: zutreffend.** Zusätzlich wurde jetzt eine **Basislinie
gemessen**: minimaler asyncio-Zeilenserver **ohne Model** gegen die originale
`RobiAPI`, localhost, `.venv` Python 3.12.16, x86_64 mit 16 Kernen:

```text
drive(10)                5000 Req in 0.10 s -> 49,277 Req/s | Median 0.020 ms | p99 0.026 ms
getDistSensorValues()    5000 Req in 0.20 s -> 25,111 Req/s | Median 0.039 ms | p99 0.069 ms
```

Erkenntnisse:
- Der Transport ist kein Engpass. Die Messung sagt aber **nichts** über
  RobiEmu mit Model, Sim-Loop und Broadcast aus.
- **F-06b (neu):** Die eigene Schätzung in `robi_api.md` §7 und KOMP-05
  („mehrere hundert bis tausend Requests/s“) ist **zu tief**. Programme ohne
  Pause (NBA) können lokal **> 25'000 Requests/s** erzeugen. Der Server wird
  dann zum Engpass. Das ist zulässig, solange Echtzeit und GUI nicht leiden.

**Korrekturvorschlag:**
- Unbelegte Aussagen streichen bzw. als Hypothese kennzeichnen und auf die
  Messung verweisen.
- KOMP-05 und `robi_api.md` §7 mit den gemessenen Werten korrigieren.
- Messbare Kriterien, die der Benutzer bestätigen muss:
  - NFR-02 neu: Median-Antwortzeit < 1 ms und p99 < 5 ms bei einem Client
    ohne Pause, **mit** Model
  - NFR-03 ergänzt: Echtzeit-Drift < 1 % und Snapshot-Rate ≥ 25 Hz,
    während ein Client ohne Pause pollt
- Benchmark-Skript als Teil der Abnahme von M8 und M10. Die Ergebnisse kommen
  ins Tagebuch.

## F-07 – Doctest-Pflicht für private Funktionen

**Prüfung:**
- `requirements.md` TST-01 und `CLAUDE.md` verlangen Doctests für
  „sämtliche Funktionen und Methoden der Business-Logik“. Die
  Aufgabenstellung sagt: „Alle Funktionen und Methoden der Business-Logik
  müssen Doctests haben.“
- `test_strategy.md` §7 schränkt dagegen ein auf „**Jede öffentliche
  Funktion** … hat Docstring + Doctest“, §2 auf „jede **Blattfunktion**“.
- AST-Prüfung des Hook-Skripts: `diary_path_from_env`, `run_hook`, `main` und
  die Dataclass `EntryMeta` haben keine Doctests.

**Bewertung: zutreffend.** Die Teststrategie widerspricht der Anforderung.
Private Hilfsfunktionen (`_name`) und Methoden fallen unter „alle“.
Der Hook ist zwar Projekt-Tooling und keine RobiEmu-Business-Logik, sollte
aber denselben Massstab erfüllen, damit keine Diskussion entsteht.

**Korrekturvorschlag:**
- `test_strategy.md` §2/§7: „**alle** Funktionen und Methoden inkl. privater
  (`_name`) in `model` und `controller` (reine Logik)“.
- Ausnahmen nur abschliessend aufgezählt: von `dataclass` generierte
  Methoden sowie reine I/O-Einstiegspunkte (`__main__`, Socket- und
  WebSocket-Handler). Diese sind keine Business-Logik und werden durch
  Integrationstests abgedeckt.
- **Automatischer Test** (AST): Er meldet jede Funktion oder Methode in
  `model/` und `controller/` (ausser der Ausnahmeliste), deren Docstring kein
  `>>>` enthält.
- Hook-Skript: Doctests für `diary_path_from_env` und `run_hook` ergänzen.

## F-08 – `fcntl` und Windows

**Prüfung:** `.claude/hooks/prompt_diary.py` Zeile 30: `import fcntl` auf
Modulebene. `fcntl` existiert unter nativem Windows nicht. Experiment mit
simuliertem Fehlen des Moduls:

```text
ModuleNotFoundError: No module named fcntl (simuliert wie unter Windows)
F-08 exit code: 1 | Tagebuch angelegt: nein
```

**Bewertung: zutreffend.**
- **F-08b (neu):** Das Sicherheitsnetz in `main()` (`try/except`, „Hook
  darf den Prompt nie blockieren“) greift **nicht**, weil der Fehler schon
  beim Import auftritt.
- Exit-Code 1 blockiert den Prompt in Claude Code nicht (blockierend wäre
  Exit-Code 2). Die Prompts würden unter Windows aber **stillschweigend
  nicht erfasst**.
- Der Befehl `python3` in `settings.json` existiert unter Windows je nach
  Installation ebenfalls nicht.

**Auswirkung:** Unter Linux (aktuelle Entwicklungsumgebung) keine. Relevant
nur, wenn unter Windows entwickelt wird (OQ-22, offen). **Nicht** nativ unter
Windows getestet, weil hier kein Windows verfügbar ist.

**Korrekturvorschlag:**
- Plattformunabhängige Sperre: `fcntl.flock` unter POSIX, `msvcrt.locking`
  unter Windows, gekapselt in einer kleinen Funktion. Der Import erfolgt
  darin, sodass Fehler vom `try/except` in `main()` erfasst werden.
- Test, der das Fehlen von `fcntl` simuliert (wie oben).
- In `README.md` dokumentieren: Unter Windows ist der Befehl in
  `settings.json` ggf. auf `python` bzw. `py` anzupassen.

## F-09 – Duplikaterkennung verwirft absichtliche Wiederholungen

**Prüfung:** `is_duplicate` verwirft einen Prompt bei gleicher Session,
gleichem Text und weniger als 60 s Abstand. Experiment:

```text
F-09: weiter@0s -> 1 | weiter@30s -> None | weiter@61s -> 2
```

**Bewertung: zutreffend.** Das Risiko wurde bereits in Prompt 001 offengelegt
und als Annahme zur Abstimmung markiert. Eine Antwort steht noch aus.
**Auswirkung:** Ein absichtlich wiederholter Prompt (z. B. „weiter“ nach
30 s) wird **nicht** dokumentiert. Das verletzt die Kernanforderung „jeder
Prompt vollständig dokumentiert“. Ein verlorener Prompt wiegt schwerer als
ein doppelter Eintrag.

Echte Duplikate entstehen praktisch nur, wenn der Hook doppelt registriert
ist (z. B. in den Benutzer- **und** den Projekteinstellungen). Dann feuern
beide Instanzen **innerhalb von Millisekunden**. Die Hook-Eingabe enthält
keine eindeutige Nachrichten-ID, mit der sich Wiederholungen sicher
erkennen liessen.

**Korrekturvorschlag (Entscheidung durch den Benutzer):**
- **Option A (empfohlen):** Zeitfenster von 60 s auf **2 s** verkürzen.
  Doppelte Hook-Ausführungen werden weiterhin abgefangen. Absichtliche
  Wiederholungen eines Menschen liegen praktisch immer weiter auseinander.
  Verworfene Duplikate werden zusätzlich auf stderr gemeldet.
- **Option B:** Duplikaterkennung ganz entfernen und doppelte Registrierung
  per Test bzw. Prüfung der Einstellungen ausschliessen.
- Beide Optionen: Regressionstest „gleicher Prompt nach 30 s wird erfasst“.

## F-10 – Markdown-Überschriften im Originalprompt

**Prüfung:** `_HEADING_RE = r"^## Prompt (\d+)\b"` (MULTILINE) und
`_META_RE` durchsuchen den **ganzen** Text, auch den Codeblock des
Originalprompts. Experimente:

```text
F-10a gewöhnliche Überschriften (# Titel, ## Abschnitt):
  Nummern: [1, 2] | verify: OK
F-10b Zeile '## Prompt 042 – x' im Prompt:
  Nummern: [1, 43] | verify: ['Prompt 001: Metadaten oder Originalprompt fehlen.',
  'Nummerierung nicht fortlaufend: erwartet 002, gefunden 042.', …]
F-10c prompt-meta-Kommentar im Prompt (nicht im Finding genannt):
  KeyError: 'sha256'   (in parse_entry_metas, bei JEDEM weiteren Aufruf)
```

**Bewertung: teilweise zutreffend, mit gravierender Zusatzvariante.**
- **F-10a:** Gewöhnliche Markdown-Überschriften schaden **nicht**. Insofern
  ist das Finding zu breit formuliert.
- **F-10b:** Eine Zeile der Form `## Prompt <Zahl>` im Prompt **verfälscht**
  die Nummerierung (die nächste Nummer wird 43) und lässt `--verify`
  fehlschlagen. Das Finding ist hier bestätigt.
- **F-10c (neu, schwerwiegend):** Enthält ein Prompt einen
  `<!-- prompt-meta: … -->`-Kommentar (z. B. wenn ein Auszug aus dem Tagebuch
  in einen Prompt kopiert wird), stürzt `record_prompt` beim **nächsten und
  jedem weiteren** Prompt mit `KeyError` ab. `main()` fängt den Fehler ab,
  der Prompt wird also nicht blockiert, aber **ab dann wird kein Prompt mehr
  erfasst**, ohne sichtbaren Hinweis. In einem Projekt, in dem über das
  Tagebuch selbst gesprochen wird, ist das realistisch.

Der aktuelle Tagebuchstand ist **nicht** betroffen (`--verify` → `OK`).

**Korrekturvorschlag:**
- **Fence-bewusstes Parsen:** Eine Funktion zerlegt das Tagebuch zeilenweise
  und überspringt den Originalprompt-Codeblock, also alles zwischen dem
  öffnenden Zaun und dem Zaun gleicher Länge. Überschriften und
  `prompt-meta` werden **nur ausserhalb** von Codeblöcken ausgewertet.
- Zusätzlich verlangen, dass der `prompt-meta`-Kommentar **unmittelbar** auf
  die Überschrift folgt (feste Struktur).
- Defekte bzw. fremde Meta-Kommentare führen nicht zum Absturz, sondern zu
  einer klaren Meldung von `--verify`.
- Regressionstests für F-10a, b und c. Nach der Änderung zeigt
  `--verify` auf dem bestehenden Tagebuch weiterhin `OK`. Bestehende
  Originalprompts bleiben unverändert.

---

## Vorgeschlagene Umsetzung (nach Freigabe)

| Prio | Paket | Findings | Dateien |
|------|-------|----------|---------|
| 1 | Hook robust machen: fence-bewusstes Parsen, Duplikatfenster, portable Sperre, fehlende Doctests, Regressionstests | F-10 (a–c), F-09, F-08, F-07 (Hook) | `.claude/hooks/prompt_diary.py`, `tests/test_prompt_diary_hook.py`, `README.md` |
| 2 | Protokoll-Entwurf: zustandsbehafteter Zeilensplitter, Regel für leere Zeilen, explizite Tests | F-05 | `problem_decomposition.md`, `test_strategy.md`, `requirements.md`, `robi_api.md` |
| 3 | Nebenläufigkeit: Regeln R1–R4, Broadcast pro Client mit „latest wins“ | F-02, F-03 | `architecture.md`, `architecture_decisions.md`, `test_strategy.md`, `CLAUDE.md` |
| 4 | SI und mathematisches Koordinatensystem | F-01 | `architecture.md`, `problem_decomposition.md`, `CLAUDE.md` |
| 5 | Messbare Leistungskriterien, Lastschätzung korrigieren | F-06 | `requirements.md`, `architecture.md`, ADR-02, `robi_api.md`, `implementation_plan.md` |
| 6 | Plan: M7 aufteilen; Doctest-Regel inkl. privater Funktionen und AST-Prüfung | F-04, F-07 | `implementation_plan.md`, `test_strategy.md` |

### Entscheidungen, die der Benutzer treffen muss

1. **F-09:** Option A (2-s-Fenster) oder Option B (keine Duplikaterkennung)?
2. **F-05:** Leere Zeilen unbeantwortet lassen (COM-08 präzisieren)?
3. **F-01:** SI (m, rad) und mathematisches Koordinatensystem übernehmen?
4. **F-06:** Vorgeschlagene Grenzwerte (Median < 1 ms, p99 < 5 ms, Drift < 1 %,
   ≥ 25 Hz) übernehmen oder anpassen?
5. Freigabe der Pakete 1–6 (einzeln oder gesamthaft).

---

## Entscheide des Benutzers (Prompt 005)

| Finding | Entscheid |
|---------|-----------|
| F-09 | **Option B:** Zeitbasierte Duplikaterkennung entfernen. Auch absichtlich wiederholte Prompts werden vollständig dokumentiert. |
| F-05 | Leere Zeilen bleiben unbeantwortet. COM-08: Jeder nicht-leere Request wird beantwortet. Fragmentierte CRLF-Zeilenenden müssen korrekt verarbeitet werden (COM-07). |
| F-01 | SI-Einheiten (m, s, rad). Mathematisches Koordinatensystem: y nach oben, Winkel positiv gegen den Uhrzeigersinn. Umrechnungen an den Schnittstellen (ADR-15). |
| F-06 | Abnahmekriterien: TCP Median < 1 ms und p99 < 5 ms. Echtzeitabweichung < 1 %. Durchschnittlich ≥ 25 Browser-Updates/s bei Sollfrequenz 30 Hz. Gilt lokal, gemessen unter laufender Simulation. Testumgebung, Testdauer und Lastbedingungen werden dokumentiert (NFR-02, NFR-03, NFR-10, NFR-11). |
| W-01 / OQ-01 | Robi V4.1 (Python, 10 Sensoren) als primäres Modell. Primäre Kompatibilitätsbasis: `RobiV0_Abgabe.ipynb` und die originale `RobiAPI.py`. Die 16-Sensor-Version wird vorerst nicht unterstützt. Die Abnahmeliste wird separat festgelegt. |

## Umsetzungsstand der Pakete

| Paket | Inhalt | Status |
|-------|--------|--------|
| 1 | Hook: F-10 (a–c), F-09 (Option B), F-08, Doctests, Regressionstests | **umgesetzt (Prompt 005)**, siehe Tagebuch Eintrag 005 |
| 2 | Protokoll-Entwurf F-05 (Splitter, Tests) | **umgesetzt als Entwurf (Prompt 006)**: ADR-16, architecture.md §3.2.1, test_strategy §4.1/§4.2, COM-14, OQ-28. Vereinfachung gegenüber dem Vorschlag oben: kein Zustand „CR anhängig“ nötig, weil leere Zeilen verworfen werden. Code folgt in M7b. |
| 3 | Nebenläufigkeit F-02/F-03 | **abgeschlossen (Prompt 007)**: Regeln R1–R4 und Zustellung pro Client in architecture.md §4, ADR-02/ADR-07, test_strategy §4.2/§4.3, CLAUDE.md |
| 4 | SI und Koordinatensystem F-01 in allen Dokumenten | **abgeschlossen (Prompt 007)**: Signaturen, Umrechnungstabelle, Snapshot- und Szenenbeispiele in SI (architecture.md §3.1/§3.3/§3.4), Funktionsnamen in problem_decomposition.md |
| 5 | Leistungsaussagen und Lastschätzung F-06 | **abgeschlossen (Prompt 007)**: unbelegte Aussagen ersetzt (architecture.md §4, ADR-02), KOMP-05 und robi_api.md §7 mit Messwerten, Messpflicht in M8/M10 |
| 6 | Plan M7a/M7b (F-04), Doctest-Regel inkl. privater Funktionen (F-07) | **abgeschlossen (Prompt 007)**: M7a/M7b im Plan; Doctest-Regel in test_strategy §2/§7 und als automatischer Architekturtest (M0) |

---

## Zweites Review (nach M0, Prompt 009)

M0 wurde unabhängig geprüft und freigegeben. Die folgenden Findings sind
**nicht blockierend** und werden beim zugeordneten Meilenstein bearbeitet.
Jedes Finding wurde vor der Dokumentation am Code nachgeprüft.

| ID | Finding | Prüfung (Prompt 009) | Bewertung | Auswirkung | Korrekturvorschlag | Meilenstein |
|----|---------|----------------------|-----------|------------|--------------------|-------------|
| F-11 | AST-Doctest-Prüfung berücksichtigt keine Definitionen in `if`/`try`-Blöcken | `definitions_without_doctest` auf Quelltext mit `def` in `if` und `try` → `[]` statt `['ohne', 'auch_ohne']` | **zutreffend** | Funktionen in bedingten Blöcken (z. B. Plattformweichen) entgehen der Doctest-Pflicht | Rekursion über **alle** Anweisungsblöcke (`body`, `orelse`, `finalbody`, `handlers`); Gegenprobe-Test | **M1** (erstes Model-Modul unter der Regel) |
| F-12 | `>>>` garantiert keinen gültigen Doctest | Docstring `'Vergleich: a >>> b ist kein Python'` → nicht gemeldet; `DocTestParser` findet 0 Beispiele | **zutreffend** | Ein Docstring, der `>>>` nur im Fliesstext enthält, gilt als Doctest. (Die Ausführung der echten Doctests prüft pytest bereits.) | Mit `doctest.DocTestParser` prüfen, dass mindestens **ein ausführbares Beispiel** vorhanden ist; Gegenprobe-Test | **M1** |
| F-13 | `pendingPings` kann bei ausbleibenden Antworten unbegrenzt wachsen | `main.js` Zeile 54: Eintrag pro gesendetem Ping, Löschung nur bei `pong` (Zeile 30), kein Leeren beim Verbindungsabbruch | **zutreffend** | Kleines Speicherleck im Browser bei hängender Verbindung (1 Eintrag/s) | Einträge beim Trennen leeren und Alter bzw. Anzahl begrenzen | **M11** (View) |
| F-14 | Keine vollständige Reproduzierbarkeit der Abhängigkeitsversionen | Nur Mindestversionen (`>=`), keine Lock- oder Constraints-Datei. Belegt in Prompt 008: frische venv erhielt fastapi 0.165.2, Projekt-venv hat 0.165.1 (unterschiedliches Warnverhalten) | **zutreffend** | Unterschiedliche Umgebungen können sich unterschiedlich verhalten, auch bei der Vorführung | Gepinnte Constraints-Datei (z. B. `constraints.txt` aus `pip freeze`) für Test und Vorführung; `pyproject.toml` behält Mindestversionen | **M13** (Feinschliff/Vorführung) |
| F-15 | uvicorn-Worker-Anzahl nicht explizit auf 1 gesetzt | `uvicorn.run(...)` ohne `workers`; Default `None` → uvicorn liest `WEB_CONCURRENCY`. Experiment `WEB_CONCURRENCY=2 python -m robiemu`: Warnung „You must pass the application as an import string to enable 'reload' or 'workers'“, **Server startet nicht**, obwohl vorher „RobiEmu läuft auf …“ ausgegeben wurde | **zutreffend** (mit konkreter Folge) | Umgebungsvariable kann den Start verhindern; mehrere Worker widersprächen zudem ADR-02 (ein Prozess, eine Event-Loop, ein Model-Zustand) | `workers=1` explizit setzen, Startmeldung erst nach erfolgreichem Start (uvicorn-Startup) ausgeben | **behoben** (M10, Prompt 040): `uvicorn.Server` mit `Config(workers=1, reload=False)` (`__main__.uvicorn_config`); Startmeldung erst nach dem Binden beider Ports, mit den tatsächlich gebundenen Ports; Exit-Code 1 bei gescheitertem Start. Regressionstests: Konfiguration mit `WEB_CONCURRENCY=4` hat 1 Worker; echter Start mit `WEB_CONCURRENCY=4` → ein Prozess ohne Kindprozesse, Seite erreichbar, Exit-Code 0. Mutation „Worker aus Umgebung“ erkannt. |

**Status (Prompt 009):** F-11 und F-12 sind mit M1 **behoben** (umgesetzt und mit Gegenproben getestet, freigegeben in Prompt 010):
`tests/architecture/rules.py` durchläuft alle Anweisungsblöcke und verlangt
mindestens ein ausführbares Beispiel (`doctest.DocTestParser`). Gegenproben:
`test_doctest_rule_checks_conditional_blocks` und
`test_doctest_rule_requires_real_example`. F-13, F-14 und F-15 sind offen und
ihren Meilensteinen zugeordnet.

---

## Drittes Review (M1, Commit `7433baa`, Prompt 011)

M1 wurde unabhängig geprüft und freigegeben. Die drei Findings wurden vor der
Übernahme am Code geprüft und im Rahmen von M2 behoben.

| ID | Finding | Prüfung (Prompt 011) | Bewertung | Korrektur | Status |
|----|---------|----------------------|-----------|-----------|--------|
| F-16 | `ray_circle_distance()` kann wegen der EPS-Toleranz leicht negativ werden | Ursprung `1 + EPS/2` ausserhalb, Strahl weg vom Kreis → `-5.0e-10` | **zutreffend** | Rückgabe `max(far, 0.0)` (Austrittszweig); Doctest, Regressionstest und Eigenschaftstest (2000 Ursprünge im Toleranzband um den Rand) | **behoben** |
| F-17 | Unendliche Radien, NaN-Koordinaten und selbstüberschneidende Polygone werden nicht abgefangen | `Circle` mit Radius `inf` bzw. NaN-Mittelpunkt, Polygone mit NaN-/inf-Ecke, doppelter Ecke oder Selbstüberschneidung bei Fläche ≠ 0: alle **akzeptiert**. Die „Fliege“ wurde nur zufällig über Fläche 0 abgelehnt (mit irreführender Meldung „kollinear“). | **zutreffend** | Validierung in den Konstruktoren (eine Quelle für alle Nutzer): `Circle` mit endlichem Radius und Mittelpunkt; `Polygon` mit endlichen, verschiedenen Ecken, Fläche ≠ 0 und `is_simple_polygon` (neu: `segments_intersect`). `scene_io` prüft zusätzlich alle Zahlen (endlich, kein `bool`) und meldet Geometriefehler mit Pfad. | **behoben** |
| F-18 | Der Eigenschaftstest für Strahl–Strecke kann Schnitte zwischen Abtastpunkten übersehen | Mutation „Treffer mit u > 0.5 verwerfen“: Der Test schlug **nur** wegen der Abdeckungsbedingung fehl (`assert 174 > 200`). Die Abtastprüfung selbst erkannte keinen verschluckten Treffer, weil sie einen Abtastpunkt bis 1e-12 genau auf dem Strahl verlangt. | **zutreffend** | Ersetzt durch eine analytische Kontrollrechnung (vorzeichenbehaftete Abstände der Endpunkte zur Strahlgeraden, unabhängig von der Implementierung formuliert). Sie vergleicht Treffer, Nicht-Treffer und Distanz. Gegenprobe: Die Mutationen `u > 0.8`, `u > 1.2` und `t < 0.1` werden jetzt erkannt. | **behoben** |

---

## Viertes Review (M2, Commit `fb384d9`, Prompt 014)

M2 wurde unabhängig geprüft und freigegeben.

| ID | Finding | Prüfung (Prompt 014) | Bewertung | Korrektur / Vorgehen | Status |
|----|---------|----------------------|-----------|----------------------|--------|
| F-19 | Extrem grosse Ganzzahlen verursachen in `scene_io.py` bei `math.isfinite()` einen unbehandelten `OverflowError` | `scene_from_dict` mit `arena.width = 10**400` → `OverflowError: int too large to convert to float` (statt `SceneFormatError`). Realistisch, weil `json.loads` lange Ganzzahlliterale als `int` liefert. `10**308` ist noch darstellbar und wird akzeptiert. | **zutreffend** | `_number` wandelt zuerst mit `float()` um und fängt `OverflowError` als `SceneFormatError` („Zahl ausserhalb des darstellbaren Bereichs“) ab; danach Endlichkeitsprüfung. Doctest und Regressionstest (3 Pfade, über JSON). Gegenprobe gegen `fb384d9`: `3 failed`. | **behoben** (M3, Prompt 014) |
| F-20 | `obstacle_shapes()` erzeugt die Randwände bei jedem Aufruf neu | Zutreffend: `Arena.wall_shapes()` baut 4 Polygone (inkl. Validierung) pro Aufruf. Die Auswirkung ist ohne Messung unbekannt. | **zutreffend**, Relevanz offen | **Keine vorzeitige Optimierung.** Untersuchen bei den Performance-Messungen in M10 (NFR-02/03), z. B. Profiling der Sensorberechnung pro Request. | **behoben** (M8.1, Prompt 029): `environment._wall_shapes` mit `lru_cache` pro Spielfeldgrösse; `obstacle_shapes` 160 → 0,4 µs, Physikschritt frei 344 → 178 µs (performance.md §2.3) |

---

## Fünftes Review (M3, Commit `4212eed`, Prompt 016)

M3 wurde unabhängig geprüft und freigegeben.

| ID | Finding | Prüfung (Prompt 016) | Bewertung | Korrektur / Vorgehen | Status |
|----|---------|----------------------|-----------|----------------------|--------|
| F-21 | `integrate_pose()` und `wheel_rotation()` validieren nicht alle physikalischen Eingaben | `v_left = nan` → Pose aus NaN (still); `wheel_base = 0` → `ZeroDivisionError`; `wheel_base = −0.14` → stillschweigend falsche Bewegung; `v_right = inf` → `math domain error`; `wheel_diameter = 0` → `ZeroDivisionError`; `speed = nan` → `nan` | **zutreffend** | `_check_finite`/`_check_positive` in `kinematics.py`: Geschwindigkeiten endlich, Radabstand und Raddurchmesser endlich und > 0. Doctests und 10 Regressionstests. | **behoben** (M4, Prompt 016) |
| F-22 | `set_pattern_led()` validiert die Datentypen nicht vollständig | `row=True` und `row=1.0` werden als Zeile 1 akzeptiert; `on='nein'` wird als Zeichenkette gespeichert; `row='1'` → `TypeError` | **zutreffend** | Typprüfung (Ganzzahlen ohne `bool`, `on` als `bool`) zusammen mit dem Protokoll-Parsing von `setPatternLED` (W-05, LED-02) | **behoben** (M7a, Prompt 025): `robot.check_led_position` (Ganzzahl ohne bool, 0–3/0–2) und `on` als bool im Model; Umwandlung externer Werte im Protokoll-Parser; 8 Regressionstests (Gegenprobe gegen `90eff89`: 6 failed, 2 passed) |
| F-23 | Die vollständige Radkontur muss im Kollisionsradius berücksichtigt werden | Das Profil kannte keine Radgeometrie; bei b = 0.14 m liegen die Radmitten bei ±0.07 m, also ausserhalb des Gehäuses (±0.06 m). Ein Radius nur über die Kontur (0.100 m um die Gehäusemitte) schlösse die Räder nicht ein. | **zutreffend** | Profil um `wheel_width` (Annahme 0.026 m), `collision_center`, `collision_radius` und `wheel_corners()` erweitert. `__post_init__` prüft, dass der Kreis Kontur **und** Räder umschliesst. V4.1: r = 0.1102 m (berechnet). Gegenprobe-Test und Mutation C6. | **behoben** (M4, Prompt 016) |

**Ergänzung zu F-20 (Messung in M4):** Ein Simulationsschritt mit
Kollisionsprüfung kostet bei 6 Formen (Beispielszene) gemessen ca. 0.17 ms
bei freier Fahrt und ca. 2.3 ms, wenn der Robi an einer Wand blockiert ist
(Bisektion bei jedem Schritt; vorher 3.5 ms mit festen 40 Halbierungen).
Kandidat für M10: Vorauswahl nur der Formen nahe der Bahn (Broad Phase).
Keine Optimierung vor der Messung in M10.

**Ergänzung Prompt 018:** Wiederholte Messung (5 × 2000 Schritte): frei
Median 178.2 µs, blockiert Median 2276.8 µs. Optimierungskandidaten K-1
(Kontaktgenauigkeit reduzieren) bis K-4, alle Messwerte mit Testbedingungen
und die Herleitung der Eindringtiefen-Schranke stehen in
[`collision_model.md`](collision_model.md). F-20 bleibt offen für M10.
**Stand Prompt 029:** F-20 in M8.1 behoben (siehe Tabelle).

---

## Sechstes Review (M4, Commit `07eaaff`, Prompt 019)

M4 wurde unabhängig geprüft und freigegeben.

| ID | Finding | Prüfung (Prompt 019) | Bewertung | Korrektur / Vorgehen | Status |
|----|---------|----------------------|-----------|----------------------|--------|
| F-24 | Der feste Prüfabstand von 2 mm verhindert Tunneling nicht bei beliebig kleinen Robi-Radien | Mini-Profil mit r = 0.283 mm, 1-µm-Wand 1 mm vor dem Mittelpunkt, 4 mm Bahn: Endposition x = 4.000 mm, **getunnelt**. Ursache: Kein Durchqueren ist nur garantiert, wenn δ/2 < r. | **zutreffend** | `sample_spacing(r) = min(MAX_SAMPLE_SPACING, r/2)`. Damit gilt δ/2 ≤ r/4 (Marge: Tiefe am Prüfpunkt ≥ 3r/4). Für V4.1 unverändert 2 mm. Regressionstest `test_small_radius_does_not_tunnel_through_thin_wall`; Gegenprobe gegen `07eaaff`: `1 failed`. | **behoben** (M5, Prompt 019) |
| F-25 | Bei bestehenden Überlappungen gilt die Starttiefe als Limit; Einschränkungen dokumentieren | Empirisch belegt: Gleiten bei konstanter Tiefe (0.489 m in 5 s bei 30 mm Tiefe), Durchfahren einer Wand, wenn der Mittelpunkt jenseits der Wandmitte liegt (Randwand: Verlassen des Spielfelds), Blockade Richtung Wandmitte | **zutreffend** | Einschränkungen in `collision_model.md` §2.6 dokumentiert. **Keine** Änderung des Algorithmus (Vorgabe). Mögliche spätere Massnahme im UI (M11): Überlappungen beim Platzieren verhindern. | **dokumentiert**; ergänzt um Anforderung **ENV-12** für **M11** (Prompt 020): Bei aktivierten Randwänden darf der Robi nach manueller Überlappung das Spielfeld nicht durch die Randwand verlassen |
| F-26 | Gültigkeitsgrenzen der unentdeckten Eindringtiefe präzisieren (Überlappungen, EPS) | Schranken mit Limit L = max(EPS, p₀) neu hergeleitet: (a) immer `L + δ/2` (Lipschitz), (b) Gerade `L + r_L − √(r_L² − δ²/4)` mit r_L = r − L, gültig für r_L > δ/2 und Mittelpunkt ausserhalb, (c) Bogen + δ²/(8ρ_min). V4.1-Tabelle: 4.537 µm (p₀ = 0) bis 532 µm (p₀ = 109 mm); ab r − p₀ ≤ 1 mm nur 1 mm. | **zutreffend** | `collision_model.md` §2.5 ergänzt; EPS verschiebt die Schranken ohne Überlappung nur um 1 nm. | **behoben** (Dokumentation, Prompt 019) |

---

## Siebtes Review (M5, Commit `4a7b129`, Prompt 022)

M5 wurde unabhängig geprüft und freigegeben.

| ID | Finding | Prüfung (Prompt 022) | Bewertung | Korrektur | Status |
|----|---------|----------------------|-----------|-----------|--------|
| F-27 | Farb-Overrides in `FloorCharacteristic` können SEN-07/SEN-08 verletzen | Akzeptiert wurden: `#2ecc71 → 300` (Grün hell), `#ffffff → 800` (Weiss dunkel), `#000000 → 50` (Schwarz hell), auch `#2ECC71 → 300` (Grossschreibung) | **zutreffend** | `_check_override_semantics` im Konstruktor: Weiss (`#ffffff`) < Schwelle, Schwarz (`#000000`) ≥ Schwelle, **jeder grüne Farbton** ≥ Schwelle (gross/klein egal); andere Farben frei. 6 Regressionstests und eine Gegenprobe (gültige Overrides). Gegenprobe gegen `4a7b129`: `8 failed, 1 passed` (die Gegenprobe besteht auch dort). | **behoben** (M6, Prompt 022) |
| F-28 | `max_range · values_per_meter` kann unendlich werden (`OverflowError` in `no_hit_value`) | `DistanceCharacteristic(1e200, 1e200)`: `no_hit_value`, `value(None)` und `value(1e199)` → `OverflowError: cannot convert float infinity to integer` | **zutreffend** | Zusätzliche Prüfung „Produkt endlich“ im Konstruktor. Weil `value()` die Distanz auf `max_range` begrenzt, ist damit jeder Wert endlich. 2 Regressionstests. | **behoben** (M6, Prompt 022) |

---

## Achtes Review (M6, Commit `90eff89`, Prompt 025)

M6 wurde unabhängig geprüft und freigegeben. Die Findings wurden vor der
Dokumentation am Code geprüft.

| ID | Finding | Prüfung (Prompt 025) | Bewertung | Vorgehen | Status |
|----|---------|----------------------|-----------|----------|--------|
| F-29 | `move_object()`/`rotate_object()` akzeptieren über `float()` auch `bool` und numerische Zeichenketten | `move_object('robot', True, '0.5')` → Pose (1.0, 0.5); `rotate_object('robot', '1.0')` → Heading 1.0 | **zutreffend** | Strikte Typvalidierung (Zahlen ohne `bool`, keine Texte) an der Schnittstelle der Simulation bzw. im Web-Controller | **behoben** (M9, Prompt 031): `geometry.finite_number` (keine `bool`, keine Texte, endlich, zu grosse Ganzzahlen → `ValueError`) in `move_object`, `rotate_object` und der Geschwindigkeitsprüfung; Doctests und Web-Tests (`test_invalid_messages_error_without_state_change`, `test_no_partial_change_when_second_coordinate_invalid`) |
| F-30 | Tiefe Unveränderlichkeit von Snapshots setzt unveränderliche Szenendaten voraus | `Scene(..., obstacles=[...])` wird akzeptiert. Der Snapshot enthält die **Liste**; nachträgliches `append` von aussen ändert einen **bereits erstellten** Snapshot (`['o', 'neu']`). Über `scene_io` geladene Szenen sind nicht betroffen (dort Tupel). | **zutreffend** (ernster als reine Dokumentation) | `Scene` (und `Polygon`) wandeln Sequenzen beim Erzeugen in Tupel um bzw. lehnen veränderliche Container ab; Regressionstest mit Liste | **behoben, vorgezogen** (M8.1, Prompt 029): Voraussetzung des Sensor-Caches (keine veralteten Werte). `Scene.__post_init__` und `Polygon.__post_init__` wandeln in Tupel um; Doctests und `test_scene_built_from_lists_cannot_go_stale`. **Erweitert (Prompt 030):** dieselbe Umwandlung für die Cache-relevanten Profildaten (`RobotProfile.outline`/`sensors`, `FloorCharacteristic.overrides`); `test_profile_built_from_lists_cannot_go_stale`. Umfang: nur Container, die in Szene oder Profil stecken; alle Klassen sind `frozen`-Dataclasses. |
| F-31 | Sensor im Hindernis: Trefferpunkt = Sensorursprung statt Hindernisrand | `value = 0`, `distance = 0.0`, `hit == origin` bestätigt | **zutreffend** (beabsichtigt, SEN-11) | Ausnahmesemantik für die Visualisierung in `architecture.md` §3.1 dokumentiert (keinen Strahl zeichnen, Sensor als „im Hindernis“ markieren); Darstellung in M9/M11 | **dokumentiert** |

---

## Neuntes Review (M8 und M8.1, Commit `ee9a484`, Prompt 031)

M8 und M8.1 wurden unabhängig geprüft und freigegeben. F-20 und F-30 sind als
behoben akzeptiert. Die neuen Findings wurden vor der Dokumentation am Code
nachgestellt (Prompt 031).

| ID | Finding | Prüfung (Prompt 031) | Bewertung | Vorgehen | Status |
|----|---------|----------------------|-----------|----------|--------|
| F-32 | `Runtime.start()` startet die Sim-Loop vor dem TCP-Server; schlägt das Binden fehl, läuft die Loop weiter. Fehler beim Herunterfahren können die Freigabe verhindern. | Port vorher belegt: `start()` wirft `OSError` (errno 98), danach läuft die Sim-Loop weiter (4 Schritte in 50 ms). `stop()` bricht die Loop nicht ab, wenn `tcp.close()` wirft. Headless räumt `asyncio.run` am Ende die Tasks ab (kein verwaister Prozess), die Methode selbst aber nicht. | **zutreffend** | Bearbeitung in **M10** (Runtime im `lifespan`): bei Startfehler bereits gestartete Teile beenden; `stop()` gibt alle Teile frei, auch wenn ein Teil fehlschlägt. | **behoben** (M10, Prompt 040): `start()` räumt bei Fehler **und** Abbruch alles ab (`except BaseException`); `stop()` beendet die Tasks im `finally`, auch wenn `tcp.close()` wirft oder der Stop abgebrochen wird. Überwachte Tasks: Ein unerwartetes Ende (Ausnahme, normales Ende, fremder Abbruch) wird im done-Callback abgeholt, protokolliert, genau einmal gemeldet und beendet die App (Webserver bzw. headless mit Exit-Code 1). Regressionstests in `test_runtime_lifecycle.py` (belegter Port, Abbruch beim Start und Stop, Fehler in `close()`, Sim-Absturz, kein unbeobachteter Task-Fehler); Mutationen M10–M12, M19 erkannt. |
| F-33 | `FixedStepAccumulator.advance()` verwirft bei Überschreiten von `max_steps` auch den Restbruchteil eines Schritts, ohne ihn in `dropped` zu zählen. | `advance(0.1234)` mit `dt = 0.01`, `max_steps = 10`: 10 Schritte, `dropped = 0.02`, `pending = 0`; 0,0034 s gehen ungezählt verloren. | **zutreffend** | Bearbeitung in **M10**: Rest in `pending` behalten, nur ganze überzählige Schritte verwerfen. | **behoben** (M10, Prompt 040): Bruchteil bleibt in `pending`. Regression dt = 0,01 s, max_steps = 5, elapsed = 0,105 s → 5 Schritte, dropped 0,05 s, pending 0,005 s; Zeitbilanz `Σ elapsed = Schritte · dt + dropped + pending` über je 5000 zufällige Aufrufe (5 Seeds, mit Überläufen). Mutation M1 erkannt. |
| F-34 | Der feste `BOX_MARGIN` garantiert bei sehr kleinen Kreisen nicht dieselben Ergebnisse wie das Raycasting mit Diskriminanten-Toleranz. Gegenbeispiel: r = 1e-5 m, Mittelpunkt (0.5, 0), Ursprung (0, 2e-5), Richtung (1, 0), Bereich 1 m. | Gegenbeispiel bestätigt: ohne Vorfilter 0.5, mit Vorfilter `None`. Ursache: Die Diskriminante wird bis `-EPS` akzeptiert, also Strahlen bis √(r² + EPS) ≈ 3,3e-5 m vom Mittelpunkt. **Zusätzlich gefunden:** Polygone mit langen Kanten. `ray_segment_distance` akzeptiert `u ∈ [-EPS, 1+EPS]`, also bis EPS · Kantenlänge hinter einer Ecke; bei 4000 m Kantenlänge (4e-6 m > 1e-6 m) ging ebenfalls ein Treffer verloren (reproduziert). | **zutreffend** | `geometry.hit_tolerance` pro Form (Kreis √(r² + EPS) − r, Polygon EPS · (längste Kante + 2)) und `hit_box` = Bounding Box + Toleranz; `BOX_MARGIN` bleibt als Rand für Rundungsfehler. Keine allgemeine Optimierung. Kontrollmessung: Miss 131 → 148 µs (frei), Treffer unverändert 0,3 µs. | **behoben** (M9, Prompt 031): Regressionstests `test_f34_*` (Gegenbeispiel, Kreise 1e-7…1 m an der Toleranzgrenze, Kanten bis 4000 m hinter Ecken, fast parallele Strahlen); Mutationen „Toleranz 0“, „nur Kreis“, „Polygon ohne Kantenlänge“ werden erkannt. |

---

## Zehntes Review (M9, Commit `f612ca8`, Prompt 040)

M9 wurde unabhängig anhand des Commits `f612ca8` geprüft und endgültig
freigegeben. Die neuen Findings wurden vor der Behebung am Code nachgestellt
(Prompt 040, Stand `f612ca8`).

| ID | Finding | Prüfung (Prompt 040) | Bewertung | Vorgehen | Status |
|----|---------|----------------------|-----------|----------|--------|
| F-35 | Die JSON-Fehlerbehandlung ist unvollständig: `json.loads()` liest `1e400` als `inf`; als Ping-ID kommt der Wert unverändert in die Antwort, deren Serialisierung (`allow_nan=False`) scheitert. Zu prüfen auch überlange Ganzzahlen und tief verschachteltes JSON. | Nachgestellt mit `handle_client_message`: `{"type":"ping","id":1e400}` → Antwort `id: inf`, danach `encode` → `ValueError: Out of range float values…`; 5000-stellige Ganzzahl → `ValueError: Exceeds the limit (4300 digits)…` (nicht abgefangen, bricht den Handler ab); 100 000-fach verschachtelte Liste → `RecursionError`. Im Handler ist `RecursionError` ein `RuntimeError` und beendete die Verbindung **stillschweigend**; 3000-fach verschachtelte Ping-ID wurde unverändert zurückgeschickt. **Zusätzlich:** Ein `ValueError` aus dem Dekodieren hätte den Handler unkontrolliert beendet. | **zutreffend** | Einfache, nachvollziehbare Validierung in `messages.decode`: Längengrenze 16 384 Zeichen; `parse_float` lehnt Überlauf ab; Ziffern-Grenze und `RecursionError` → `MessageError`; Ping-ID nur `null`, Text ≤ 64 Zeichen, Ganzzahl ≤ ±2⁵³ oder endliche Zahl. Zusätzlich fängt der Handler unerwartete Fehler einer Nachricht ab (Meldung „interner Fehler“, Verbindung bleibt). | **behoben** (M10, Prompt 040): Doctests in `decode`, `_finite_float`, `_ping_id`, `parse_client_message`; Integrationserwartung `1e999` angepasst (jetzt beim Dekodieren abgelehnt). Python 3.12 dekodiert 5000-fach verschachtelte Listen ohne `RecursionError`; innerhalb der Längengrenze lehnt die Feldprüfung sie ab. Mutationen M5–M7 erkannt. |
| F-36 | `ClientHub._drop()` entfernt einen Browser und schliesst ihn asynchron. Bis zum tatsächlichen Schliessen kann der Empfangs-Handler weitere Aktionen ausführen. | Code-Analyse: Der Endpunkt wartete mit `websocket.receive()` unabhängig vom Hub. **Experimentell bestätigt** (M10-Stand mit dem alten, ungesperrten Empfang): Ein echter, nicht lesender Browser wird nach dem Sende-Timeout entfernt, die **danach** gesendete Aktion `set_paused: true` wird trotzdem ausgeführt (`test_f36_dropped_browser_cannot_change_state` schlägt fehl: `paused` ist `True`). Hängt auch das Schliessen (Client liest nicht), blieb der Empfangs-Task bestehen, bis die TCP-Verbindung starb (Code-Analyse). | **zutreffend** | `Channel.gone` (gesetzt beim Entfernen) und `ClientHub.receive()`: wartet auf Nachricht **oder** Entfernen, bricht den wartenden Empfang ab und liefert für entfernte Browser `None`, auch bei gleichzeitigem Eintreffen. Der Endpunkt endet dann sofort. Sender endet per Abbruch, Close-Task ist durch `send_timeout` begrenzt, `hub.close()` beendet alle Empfänge beim Herunterfahren. | **behoben** (M10, Prompt 040): Doctests `ClientHub.receive`/`is_connected`; Integrationstest `test_f36_dropped_browser_cannot_change_state` (echter, nicht lesender Socket wird entfernt; danach gesendete Aktion ändert nichts); kontrolliertes Herunterfahren mit offenen Verbindungen. Mutationen M8, M9 erkannt. |

