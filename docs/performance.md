# Performance-Messungen

Messungen gemäss NFR-02 und NFR-11. Rohdaten liegen in `benchmarks/results/`,
das Messskript ist `benchmarks/tcp_performance.py`.

> **Abgrenzung:** §1 und §2 enthalten die **TCP-Abnahme von M8**: headless,
> also Simulation mit 100 Hz und TCP-Server in einer Event-Loop, **ohne**
> Weboberfläche und ohne WebSocket-Broadcast. §3 enthält die **kombinierte
> Abnahme von M10** (TCP + WebSocket-Broadcast + Runtime + echter Browser:
> NFR-02, NFR-03, NFR-10 gleichzeitig unter Last; Skript
> `benchmarks/combined_performance.py`).

## 1. M8 – TCP-Antwortzeit (Prompt 028)

> **Korrektur (Prompt 029): Diese Messwerte sind unter Fremdlast entstanden.**
> Während der Läufe um 12:24/12:25 liefen zwei verwaiste Server-Prozesse
> (gestartet 12:20:30 und 12:21:07) mit je ~99 % CPU. Es waren Überbleibsel
> des Hängers in `TcpServer.close()`, der in Prompt 028 gefunden und behoben
> wurde, und eines Tests, der hängende Prozesse nicht beendete. Ohne
> Fremdlast lag derselbe Code-Stand für Sensorabfragen bei einem Median von
> **0,89–0,93 ms** statt 1,18–1,30 ms (§2.4). Die Werte unten bleiben als
> Protokoll erhalten. Für den Vorher-Nachher-Vergleich gelten die sauberen
> Vorher-Messungen in §2.

### 1.1 Umgebung und Bedingungen

| Punkt | Wert |
|-------|------|
| Hardware | 13th Gen Intel Core i7-1360P, 16 logische CPUs, 30 GiB RAM (Notebook) |
| Betriebssystem | Linux 7.3.3-300.fc45.x86_64 (Fedora), glibc 2.44 |
| Python | 3.12.16 (`.venv`) |
| Server | `python -m robiemu --headless --tcp-port 0`, eigener Prozess pro Szenario, Physik 100 Hz (`dt` = 10 ms), Abgabe nach 16 Requests (R4) |
| Client | 1 Client, eigener Prozess, Raw-Socket mit `TCP_NODELAY`, `127.0.0.1` |
| Messgrösse | Antwortzeit aus Client-Sicht: `perf_counter_ns` vom Senden bis zur vollständig gelesenen Antwortzeile |
| Szenen | „frei“: Beispielszene (Arena 2,0 × 1,5 m mit Randwänden, 2 Hindernisse, 4 Bodenmarkierungen); Robi dreht an Ort (`turn ±40`). „blockiert“: `benchmarks/scenes/wall_contact.json` (Arena 1 × 1 m, 1 Wand); Robi fährt mit `drive 100` gegen die Wand, bestätigt durch unveränderten Frontsensor (30) vor und nach der Messung. |
| Last | 5000 Requests je Szenario, nacheinander (wie die RobiAPI) bzw. gepipelint in Blöcken à 16 und 100; Dauerlast 15 s ohne Pause; Leerlauf 10 s |
| Datum | 2026-12-06, zwei Durchläufe (12:24 und 12:25, Load average 3,3–4,0 durch Desktop und Hintergrundprozesse) |

### 1.2 Ergebnisse (Antwortzeiten in ms)

Durchlauf 1 (`benchmarks/results/m8_run1.json`):

| Szenario | Requests | Dauer s | Median | p95 | p99 | Max | Requests/s |
|----------|---------:|--------:|-------:|----:|----:|----:|-----------:|
| Motorbefehle frei | 5000 | 0,44 | 0,089 | 0,143 | 0,323 | 1,154 | 11'484 |
| Sensorabfragen frei | 5000 | 7,27 | **1,254** | 2,303 | 3,011 | 3,630 | 687 |
| Motorbefehle blockiert | 5000 | 0,42 | 0,069 | 0,142 | 0,318 | 2,105 | 11'801 |
| Sensorabfragen blockiert | 5000 | 7,21 | **1,181** | 2,234 | 3,757 | 4,120 | 693 |
| Gepipelint, Blöcke à 16 | 4992 | 3,04 | 9,676 | 10,017 | 10,701 | 17,742 | 1'644 |
| Gepipelint, Blöcke à 100 | 5000 | 3,15 | 36,615 | 62,319 | 69,939 | 81,753 | 1'586 |
| Dauerlast gemischt (15 s) | 19'400 | 15,05 | **1,131** | 2,131 | 2,349 | 3,285 | 1'289 |

Durchlauf 2 (`benchmarks/results/m8_run2.json`):

| Szenario | Requests | Dauer s | Median | p95 | p99 | Max | Requests/s |
|----------|---------:|--------:|-------:|----:|----:|----:|-----------:|
| Motorbefehle frei | 5000 | 0,31 | 0,039 | 0,115 | 0,286 | 1,312 | 16'162 |
| Sensorabfragen frei | 5000 | 7,65 | **1,302** | 2,349 | 3,021 | 3,449 | 654 |
| Motorbefehle blockiert | 5000 | 0,30 | 0,034 | 0,102 | 0,239 | 2,083 | 16'848 |
| Sensorabfragen blockiert | 5000 | 7,27 | **1,187** | 2,241 | 3,824 | 4,204 | 688 |
| Gepipelint, Blöcke à 16 | 4992 | 3,04 | 9,679 | 10,173 | 12,501 | 13,588 | 1'642 |
| Gepipelint, Blöcke à 100 | 5000 | 3,07 | 35,796 | 60,654 | 63,468 | 71,571 | 1'631 |
| Dauerlast gemischt (15 s) | 20'100 | 15,04 | **1,130** | 1,768 | 2,326 | 3,399 | 1'336 |

Bei gepipelinten Requests ist die Antwortzeit die Zeit vom Senden des
**ganzen Blocks** bis zur jeweiligen Antwort. Sie enthält also die Wartezeit
hinter den vorderen Requests im Block. Mit NFR-02 ist sie nicht vergleichbar,
denn die RobiAPI sendet nie gepipelint.

### 1.3 Simulationszeit gegenüber Laufzeit (Auswirkung der TCP-Last)

Vom Server beim Beenden gemeldet. „Abweichung“ ist (Physikschritte · `dt` −
Laufzeit) / Laufzeit. Laufzeit = gesamte Server-Laufzeit inklusive Start und
Verbindungsaufbau. Ein Schritt (10 ms) ist die Auflösung. Bei kurzen Läufen
(< 1 s) macht das bis −1,6 % aus, ohne dass Zeit verloren geht.

| Szenario | Lauf 1: Laufzeit s / Abw. % / max. Loop-Abstand ms | Lauf 2: Laufzeit s / Abw. % / max. Loop-Abstand ms |
|----------|----------------------|----------------------|
| Leerlauf (10 s, verbunden) | 10,203 / −0,03 / 11,3 | 10,203 / −0,02 / 11,6 |
| Motorbefehle frei | 0,638 / −1,21 / 11,1 | 0,512 / −0,37 / 11,1 |
| Sensorabfragen frei | 7,478 / −0,11 / 14,2 | 7,852 / −0,03 / 13,4 |
| Motorbefehle blockiert | 3,630 / −0,28 / 12,2 | 3,504 / −0,11 / 11,5 |
| Sensorabfragen blockiert | 10,418 / −0,07 / 13,9 | 10,472 / −0,01 / 13,6 |
| Gepipelint à 16 | 3,238 / −0,25 / 28,0 | 3,242 / −0,05 / 22,1 |
| Gepipelint à 100 | 3,354 / −0,13 / 46,9 | 3,267 / −0,22 / 39,1 |
| Dauerlast (15 s) | 15,252 / −0,02 / 12,6 | 15,245 / −0,04 / 12,2 |

In keinem Szenario wurde Zeit verworfen (`verworfen 0.000 s`). Die
Simulationszeit folgt der Echtzeit auch unter TCP-Last auf besser als 0,3 %
(Läufe ≥ 3 s). Die vollständige NFR-03-Abnahme mit Broadcast folgt in M10.

### 1.4 Beurteilung NFR-02 (Median < 1 ms, p99 < 5 ms)

| Request-Art | Median | p99 | NFR-02 |
|-------------|--------|-----|--------|
| Motor- und LED-Befehle (frei und blockiert) | 0,03–0,09 ms | 0,24–0,32 ms | **erfüllt** |
| `getDistSensorValues` (frei und blockiert) | 1,18–1,30 ms | 3,0–3,8 ms | **nicht erfüllt** (Median), p99 erfüllt |
| Dauerlast gemischt (je zur Hälfte) | 1,13 ms | 2,3 ms | **nicht erfüllt** (Median), p99 erfüllt |

**NFR-02 ist in M8 für Sensorabfragen nicht erfüllt.** Das p99-Kriterium ist
in allen sequenziellen Szenarien erfüllt.

### 1.5 Ursachenanalyse

Gemessen mit `timeit` und `cProfile` direkt am Model (ohne Netzwerk, gleiche
Umgebung):

| Operation | Zeit pro Aufruf |
|-----------|-----------------|
| `answer_line("drive 50")` (Parsen + Befehl + Antwort) | 3,1 µs |
| `Simulation.sensor_values()`, Startpose Beispielszene | 857 µs |
| `Simulation.sensor_values()`, Robi drehend / blockiert | 1111 µs / 1047 µs |
| `Simulation.step(0.01)` frei / Startpose | 458 µs / 341 µs |
| `Simulation.step(0.01)` blockiert an der Wand | 998 µs |

1. **Hauptursache: Die Sensorberechnung im Model kostet allein 0,86–1,11 ms.**
   Netzwerk und asyncio kosten zusammen etwa 0,03–0,09 ms (Median der
   Motorbefehle). Der Median von ~1,2 ms für `getDistSensorValues` entspricht
   also fast ganz der Model-Rechenzeit.
2. Laut Profil fallen pro Abfrage etwa **184 Aufrufe von
   `point_segment_distance` in `point_in_polygon` an** (Randprüfung jeder
   Polygonkante vor dem Strahlverfahren, für Boden- und
   „Sensor-im-Hindernis“-Prüfungen). Dazu kommen etwa **32
   `is_simple_polygon`-Prüfungen**, weil Polygone bei jeder Abfrage neu
   erzeugt und validiert werden. Arithmetik mit `Vec2`-Objekten
   (`__sub__`, `normalized`, `dot`) dominiert die reine Rechenzeit.
3. **p95/p99** (2,2–3,8 ms): Trifft eine Abfrage auf einen laufenden
   Physikschritt (0,34–1,0 ms, bei Rückstand mehrere hintereinander), wartet
   sie, bis dieser fertig ist. Blockiert kostet ein Schritt wegen der
   Kontaktauflösung etwa doppelt so viel, daher ist p99 dort höher.
4. **Gepipelinte Last, Loop-Abstand bis 47 ms:** Wenn Daten schon gepuffert
   sind, kehrt `reader.read()` ohne Suspendierung zurück. Abgegeben wird nur
   alle 16 Requests mit `sleep(0)` (R4). Der fällige Timer der Sim-Loop wird
   in asyncio erst **hinter** dem schon bereiten Handler-Schritt eingereiht.
   Bis die Sim-Loop läuft, vergehen daher bis zu 2–3 Abschnitte à 16
   Requests. Bei Sensorabfragen sind das je ~14 ms. Der Akkumulator holt die
   Schritte nach, es geht keine Zeit verloren. Die Physik wird aber in
   Bündeln gerechnet.

### 1.6 Vergleich der Abgabe nach N Requests (R4, Wert 16 vorläufig)

Explorative Messung (Prompt 028) mit einem Server-Wrapper, der nur
`tcp_yield_every` setzt. Sonst gleiche Bedingungen wie oben, je 1 Durchlauf,
5000 Requests:

| N | Gepipelint à 100: Median / p99 / Req/s | max. Loop-Abstand | Sequenziell gemischt: Median / p99 | max. Loop-Abstand |
|---|-----------------------------------------|-------------------|-------------------------------------|-------------------|
| 16 | 35,4 / 61,8 ms / 1667 | 37,8 ms | 1,122 / 2,316 ms | 12,2 ms |
| 4 | 31,6 / 62,2 ms / 1636 | 18,1 ms | 1,133 / 2,340 ms | 12,0 ms |
| 1 | 32,0 / 63,1 ms / 1578 | 11,8 ms | 1,110 / 2,296 ms | 11,9 ms |

N wirkt nur bei gepipelinter Last. Für die sequenzielle RobiAPI ist N
unerheblich. Kleinere N halten die Sim-Loop nahe am 10-ms-Takt und kosten bis
etwa 5 % Durchsatz.

### 1.7 Folgerungen und Optionen (Entscheid durch den Benutzer)

- **NFR-02:** Den Median für Sensorabfragen kann nur eine schnellere
  Sensorberechnung im Model unter 1 ms bringen. Am TCP-Server liegt es
  nicht. Mögliche Ansätze (nicht umgesetzt):
  - unveränderliche Hindernisformen einmal pro Szene vorbereiten statt pro
    Abfrage (entfällt `is_simple_polygon`)
  - Bounding-Box-Vorfilter vor `point_in_polygon` und Strahltests
  - Randprüfung in `point_in_polygon` nur, wenn das Strahlverfahren nahe am
    Rand liegt

  Das betrifft dieselben Funktionen wie die Kollisionskandidaten K-1 bis K-4
  (`collision_model.md` §4/§5), die für M10 eingeplant sind.
- **R4 (N = 16):** funktional ausreichend. Die Sim-Loop wird auch bei
  ununterbrochener Flut nicht ausgehungert (Integrationstest). Unter
  gepipelinter Sensorlast verschiebt sie sich aber um bis zu 47 ms. N = 4
  halbiert das bei vernachlässigbaren Kosten.

## 2. M8.1 – Optimierung der Sensorberechnung (Prompt 029)

### 2.1 Umgebung, Bedingungen, Methode

- Gleiche Hardware, gleiches Betriebssystem, gleiche Python-Version und gleiche
  Szenen wie §1.1. Physik 100 Hz, 1 Client, Server und Client in getrennten
  Prozessen.
- **Ohne Fremdlast:** Vor den Messungen wurden die verwaisten Prozesse beendet
  (geprüft mit `ps`, danach Load average 1,4–2,3). Messzeit 13:22–13:31.
- **Vorher-Stand exakt rekonstruiert:** Das Model aus Commit `dee522a` ist in
  M8 unverändert geblieben, dazu kommt der restliche Code von M8 mit R4 N = 16
  (Kopie, `PYTHONPATH`). Einzige weitere Anpassung der Kopie:
  `Runtime.summary` meldet den Cache als 0 / 0, weil das alte Model keinen
  hat. `benchmarks/before_state.py` erzeugt genau diese Kopie (geprüft mit
  `diff -r` gegen die Kopie der Messung, §2.8).
- **Gleiche Methodik wie M8:** dieselben 8 Szenarien (`--scenarios m8`), jedes
  mit eigenem Server-Prozess. Vorher und Nachher wurden je zweimal und
  abwechselnd gemessen.
- **Zusätzliche, Cache-unfreundliche Szenarien:**
  - Abfragen im 1-ms- und 10-ms-Takt bei dauernd drehendem Robi. Im 10-ms-Takt
    ist jede Abfrage eine Neuberechnung (Trefferquote 0 %).
  - Regelmässige Szenenänderungen (Hindernis 30×/s gedreht).
  - Referenz: Motorbefehle im 10-ms-Takt.
- **CPU-Auslastung** im Messfenster: Server über `/proc/<pid>/stat`, Client über
  `process_time`. 100 % = ein Kern. Bei Fenstern < 0,2 s ist die Auflösung
  von 10 ms grob, deshalb sind dort Werte > 100 % möglich.
- Rohdaten in `benchmarks/results/`:
  - `m8_before_clean_run{1,2}.json`, `m8_before_clean_paced_run{1,2}.json` (Vorher)
  - `m8_1_run{1,2}.json` (Nachher)
  - `m8_1_model_stages.jsonl` (Mikromessungen)

### 2.2 Profiling der Sensorberechnung (Vorher-Stand)

`cProfile` (400 Aufrufe von `sense()`, mit Profiler-Overhead) und `timeit`
je Kategorie (Minimum aus 7 × 500). Zustand „frei“ (Beispielszene, Robi
dreht). Diese Werte sind **unter der oben genannten Fremdlast** entstanden. Die
Anteile sind aussagekräftig, die Absolutwerte etwa 50 % zu hoch (vgl. §2.3, O0).

| Kategorie | timeit µs | Anteil an `sense()` (≈ 1300 µs) | Aufrufe pro `sense()` |
|-----------|----------:|------:|------------------------|
| Point-in-Shape „Sensor im Hindernis“ (8 Ursprünge × 6 Formen) | ~510 | ~39 % | 48 `contains`, 248 `point_segment_distance` (Randprüfung jeder Kante) |
| Raycasting (8 Strahlen × 6 Formen) | ~360 | ~28 % | 48 `ray_shape_distance`, 160 `ray_segment_distance` |
| Erzeugung der Randwände (`Arena.wall_shapes`, 4 Polygone inkl. Validierung) | ~240 | ~18 % | 4 `Polygon.__post_init__`/`is_simple_polygon` |
| Boden: Point-in-Shape der Markierungen (2 × `floor_color_at`) | ~80 | ~6 % | 8 `contains` |
| Koordinatentransformationen (10 × `sensor_ray`/`sensor_point`) | ~19 | ~1,5 % | |
| Erzeugung `SensorReading` (10×) | ~12 | ~1 % | |
| Umrechnung der Kennlinien (10 × `value`) | ~9 | ~0,7 % | |
| Sortieren der Montagepunkte | ~0,5 | < 0,1 % | |

In `cProfile` erscheinen alle `dataclass`-Konstruktoren als `<string>:__init__`.
Die Erzeugung von `SensorReading` lässt sich dort nicht von `Vec2` oder
`Polygon` trennen und ist deshalb mit `timeit` isoliert gemessen.

**Abgeleitete Optimierungen.** Keine davon ändert ein Ergebnis, den
Kollisionsalgorithmus, die Sensoranzahl, die Reichweite oder den Physiktakt.
Die Vorfilter gibt es nur im Sensorpfad.

| Stufe | Optimierung | Begründung |
|-------|-------------|------------|
| O1 | Randwände pro Spielfeldgrösse zwischenspeichern (`environment._wall_shapes`, `lru_cache`; F-20) | `Arena` und die Polygone sind unveränderlich. Die Formen werden nur einmal erzeugt und validiert. Wirkt auch auf `step()` (`obstacle_shapes`), ohne den Kollisionsalgorithmus zu ändern. |
| O2 | Exakter Bounding-Box-Vorfilter vor „Ursprung im Hindernis“ (`geometry.in_box`, um `EPS` erweitert) | `contains` ⇒ Punkt in Box ± `EPS`. Ein `False` schliesst also exakt aus. Boxen werden einmal pro `sense()` berechnet. |
| O3 | Zustandsabhängiger Sensor-Cache in `Simulation` (§2.5) | Wiederholte Abfragen und Snapshots desselben Zustands rechnen nicht neu. |
| O4 | Exakter Strahl-Box-Vorfilter vor dem Raycasting (`geometry.ray_may_hit_box`, Slab-Test, Rand 10⁻⁶ m) | Der Rand ist viel grösser als die Treffertoleranzen (≈ 2·10⁻⁹ m bzw. 5·10⁻⁹ m bei Kreistangenten). |
| O5 | Box-Vorfilter wie O2 in `floor_color_at` | Wird nur von den Sensoren verwendet. |

### 2.3 Mikromessungen je Stufe (ohne Fremdlast)

`benchmarks/model_sensors.py`: Minimum aus 7 × 300 Aufrufen, µs pro Aufruf,
zwei Durchläufe. „Vorher“ ist der exakt rekonstruierte Stand. O0–O5 sind der
endgültige Code, bei dem die Optimierungen einzeln zugeschaltet werden
(`--stage`, „aus“ = Vorfilter lässt alles durch bzw. Cache umgangen).

| Stufe | `sense()` frei | `sense()` blockiert | Miss frei | Treffer | `step` frei | `step` blockiert | Snapshot nach Abfrage |
|-------|---------------:|--------------------:|----------:|--------:|------------:|-----------------:|----------------------:|
| Vorher (exakt) | 818 / 843 | 784 / 807 | 826 / 854 | = Miss | 341 / 347 | 749 / 770 | 1918 / 1984 |
| O0 (alles aus) | 858 / 875 | 808 / 853 | 866 / 879 | = Miss | 342 / 351 | 762 / 766 | 2057 / 2038 |
| O1 Randwände | 695 / 716 | 644 / 650 | 698 / 711 | = Miss | 176 / 179 | 587 / 591 | 1510 / 1513 |
| O2 + Box „im Hindernis“ | 364 / 367 | 305 / 311 | 368 / 370 | = Miss | 177 / 180 | 584 / 583 | 838 / 841 |
| O3 + Sensor-Cache | 365 / 362 | 304 / 306 | 367 / 366 | **0,3** | 181 / 178 | 585 / 591 | **100 / 103** |
| O4 + Strahl-Box | 180 / 184 | 166 / 160 | 191 / 186 | 0,3 | 188 / 176 | 593 / 586 | 103 / 100 |
| O5 + Box Boden | **128 / 131** | **158 / 154** | **127 / 129** | **0,3** | **178 / 178** | **585 / 592** | **102 / 104** |

O0 liegt 2–5 % über dem exakten Vorher-Stand (Aufruf der abgeschalteten
Vorfilter, Berechnung der Boxen). Die Stufenwerte sind deshalb als Beiträge der
einzelnen Optimierungen zu lesen. Ergebnis:
- Die Sensorberechnung ohne Cache (Miss) wird **6,5-mal** schneller (≈ 840 → 128 µs).
- Ein Cache-Treffer kostet **0,3 µs**.
- Ein Snapshot nach einer Abfrage braucht die Sensoren nicht noch einmal
  (≈ 1950 → 103 µs).
- Der Physikschritt wird durch O1 schneller: frei 344 → 178 µs, blockiert
  760 → 588 µs.

**Kerntyp und Leerlauf** (`sense()` alle 10 ms Physikschritt, danach 0 / 1 /
10 ms Pause, Median aus 400 Aufrufen, ohne Fremdlast, 13:34):

| Code | beliebiger Kern | P-Kern (CPU 0) | E-Kern (CPU 12) |
|------|-----------------|----------------|-----------------|
| Vorher | 0,850 / 0,824 / 0,830 ms | 0,831 / 0,827 / 0,838 ms | 1,575 / 1,610 / 1,616 ms |
| Nachher | 0,136 / 0,138 / 0,140 ms | 0,137 / 0,139 / 0,140 ms | 0,269 / 0,270 / 0,295 ms |

Nach einer Pause wird `sense()` nicht langsamer. Ein E-Kern des i7-1360P
rechnet aber etwa halb so schnell wie ein P-Kern. Auf einem E-Kern lag der
Vorher-Stand allein im Model schon über 1 ms, der Nachher-Stand liegt bei
≤ 0,3 ms.

**Korrigierter Irrtum:** Eine frühere, unter Fremdlast entstandene Messung
zeigte eine Verdopplung nach Leerlauf. Ich hatte sie zuerst als Abkühlen von
Takt und Caches gedeutet. Die Wiederholung ohne Fremdlast widerlegt das: Die
verwaisten Prozesse belegten Kerne, und der aufwachende Thread landete auf
E-Kernen.

### 2.4 TCP-Antwortzeiten vorher/nachher (ohne Fremdlast, 2 Durchläufe)

Median / p95 / p99 / Maximum in ms, Requests/s, CPU Server/Client im
Messfenster, Trefferquote des Sensor-Caches. Vorher: Lauf 1 | Lauf 2.

| Szenario | Vorher Median | Vorher p99 | Nachher Median | Nachher p95 | Nachher p99 | Nachher Max | Nachher Req/s | CPU S/C % | Treffer % |
|----------|--------------:|-----------:|---------------:|------------:|------------:|------------:|--------------:|----------:|----------:|
| Motorbefehle frei (5000) | 0,028 / 0,028 | 0,118 / 0,099 | 0,028 / 0,027 | 0,039 / 0,038 | 0,103 / 0,103 | 0,505 / 0,544 | 32'049 / 32'332 | 96 / 13 | – |
| **Sensorabfragen frei** (5000) | **0,929 / 0,930** | 1,394 / 1,612 | **0,025 / 0,025** | 0,067 / 0,065 | 0,085 / 0,098 | 0,797 / 0,825 | 31'986 / 32'850 | 89–98 / 14 | 99,7 |
| Motorbefehle blockiert (5000) | 0,025 / 0,030 | 0,044 / 0,125 | 0,028 / 0,028 | 0,049 / 0,037 | 0,117 / 0,080 | 1,441 / 0,992 | 29'581 / 31'393 | 10 / 1 | – |
| **Sensorabfragen blockiert** (5000) | **0,895 / 0,886** | 1,798 / 1,737 | **0,026 / 0,025** | 0,032 / 0,031 | 0,050 / 0,043 | 0,749 / 0,746 | 34'808 / 36'079 | 10 / 1 | 100,0 |
| Gepipelint à 16 (4992) | 7,419 / 7,432 | 7,913 / 8,143 | 0,101 / 0,091 | 0,281 / 0,138 | 0,637 / 0,501 | 1,008 / 0,824 | 96'071 / 118'514 | 76–94 / 12 | 99,8 |
| Gepipelint à 100 (5000) | 26,554 / 26,962 | 46,910 / 47,776 | 0,371 / 0,384 | 0,726 / 0,730 | 1,203 / 1,210 | 1,487 / 1,494 | 150'819 / 146'115 | 87–90 / 14 | 99,8 |
| **Dauerlast gemischt 15 s** | **0,825 / 0,828** | 1,375 / 1,366 | **0,028 / 0,028** | 0,048 / 0,040 | 0,103 / 0,095 | 0,933 / 0,940 | 30'516 / 31'682 | 93 / 13 | 99,3–99,4 |
| **Sensor, 1-ms-Takt** (5000) | **0,965 / 0,952** | 1,913 / 1,873 | **0,102 / 0,095** | 0,483 / 0,457 | 0,752 / 0,603 | 1,075 / 0,976 | 823 / 832 | 11–12 / 2 | 87,8–88,0 |
| **Sensor, 10-ms-Takt, nur Miss** (1500) | **1,032 / 1,025** | 1,889 / 1,949 | **0,327 / 0,328** | 0,532 / 0,553 | 0,636 / 0,656 | 0,909 / 0,985 | 96 / 96 | 6 / 0,5 | **0,0–0,1** |
| Referenz Motor, 10-ms-Takt (1500) | 0,172 / 0,156 | 0,463 / 0,576 | 0,179 / 0,166 | 0,310 / 0,315 | 0,402 / 0,392 | 0,711 / 0,721 | 97 / 98 | 4 / 0,5 | – |
| Sensor bei Szenenänderungen 30/s (5000) | – | – | 0,027 / 0,025 | 0,084 / 0,066 | 0,136 / 0,087 | 1,014 / 0,815 | 23'975 / 32'830 | 91–95 / 14 | 99,5–99,6 |

Wenige Requests im Messfenster der Leerlauf-, Motor- und Blockade-Szenarien
ergeben Trefferquoten wie 50 %, weil nur die zwei Kontrollabfragen gezählt
werden.

**Simulationszeit gegenüber Laufzeit (nachher):**
- Läufe ≥ 6 s: Abweichung −0,02 bis −0,16 %.
- Läufe < 1 s: −0,3 bis −2,6 %. Das ist die Auflösung von einem Schritt (10 ms)
  gegenüber Laufzeiten von 0,4–0,6 s inklusive Verbindungsaufbau, es geht keine
  Zeit verloren.
- Verworfene Zeit: in keinem Szenario.
- Grösster Abstand zwischen zwei Loop-Durchläufen: 10,5–12,2 ms (vorher bis
  33,3 ms bei gepipelinter Last). Zur Bedeutung dieses Werts siehe §2.6.

### 2.5 Sensor-Cache: Konzept und Invalidierung

- **Ort:** `Simulation._sensor_readings()` in der Fassade. `sensors.sense()`
  bleibt eine reine, unabhängig testbare Funktion.
- **Schlüssel = Eingaben von `sense()`:** `state.pose` (Gleichheit der drei
  Gleitkommazahlen), `scene` und `profile` (beide **Identität**). `sense()`
  liest vom Zustand nur die Pose. Das Profil ist pro Simulation fest (keine
  Methode ersetzt es); es steht trotzdem im Schlüssel, damit ein künftiger
  Profilwechsel nie veraltete Werte liefert (Test mit simuliertem Wechsel,
  Prompt 030).
- **Invalidierung automatisch über den Schlüssel**, nicht über einzelne
  Methoden. Jede Änderung der Pose (Physikschritt mit Bewegung, Verschieben
  oder Drehen des Robi) und jede Szenenänderung (Hindernis oder Markierung
  verschieben, drehen, entfernen, `reset`, `load_scene`) führt zur
  Neuberechnung. Szenen sind unveränderlich, jede Änderung erzeugt ein neues
  Objekt.
- **Keine Neuberechnung** bei Motorbefehlen, LEDs, Verbindungsstatus, Pause,
  Encoder oder Zeit allein, und bei Blockade (die Kollision liefert bitgenau
  dieselbe Pose, getestet).
- **Keine veralteten Werte:** keine zeitbasierte Gültigkeit. Voraussetzung ist,
  dass Szene und Profil unveränderlich sind. Alle beteiligten Klassen sind
  `frozen`-Dataclasses. Deshalb wurde **F-30 vorgezogen**: `Scene` und
  `Polygon` wandeln Listen in Tupel um, seit Prompt 030 auch `RobotProfile`
  (`outline`, `sensors`) und `FloorCharacteristic` (`overrides`). Eine
  gleiche, aber neu erzeugte Szene rechnet neu. Das ist sicher und billiger
  als ein tiefer Vergleich.
- **Kein fachlicher Zustand:** Der Cache ist nicht Teil von `state` oder
  `snapshot` und hat keine Seiteneffekte. `sensor_values()` liefert eine neue
  Liste, die Messungen bleiben unveränderliche `SensorReading`-Tupel.
  `sensor_cache_stats` (Treffer, Berechnungen) dient nur der Messung.
- **Auswirkung auf die Architektur:**
  - `_robot_snapshot` erhält die Messungen als Parameter. `snapshot()` und
    `sensor_values()` teilen sich damit eine Berechnung (vorher wurden die
    Sensoren für Abfrage und Snapshot doppelt berechnet).
  - Der Broadcast in M10 profitiert direkt davon.
  - Das Model bleibt ohne Uhr und ohne Transportlogik.

### 2.6 R4: N = 16 → 4

Bei gepipelinter Last (je 4992/5000 Requests, Code nachher, Lauf 1 | Lauf 2):

| | N = 4 (neu) | N = 16 |
|--|-------------|--------|
| à 16: Median / p99 ms | 0,101 / 0,637 · 0,091 / 0,501 | 0,088 / 0,140 · 0,091 / 0,514 |
| à 16: Requests/s | 96'071 · 118'514 | 170'817 · 143'412 |
| à 100: Median / p99 ms | 0,371 / 1,203 · 0,384 / 1,210 | 0,299 / 0,996 · 0,288 / 0,880 |
| à 100: Requests/s | 150'819 · 146'115 | 201'825 · 208'384 |
| max. Loop-Abstand | 10,5–10,6 ms | 10,6–10,8 ms |
| Echtzeitabweichung (Lauf < 0,1 s, Auflösung) | −1,4 bis −2,3 % | −0,4 bis −2,6 % |

Bewertung:
- Seit O1–O5 sind die Requests so billig, dass auch N = 16 die Sim-Loop
  nicht mehr verzögert (~10,6 ms).
- N = 4 kostet bei gepipelinter Last 20–40 % Durchsatz, liegt aber weit über
  dem Bedarf (die RobiAPI sendet nie gepipelint; sequenziell ~31'000
  Requests/s).
- Die Antwortzeiten bleiben weit unter NFR-02.
- N = 4 schützt die Sim-Loop bei künftig teureren Requests stärker. Der
  Entscheid bleibt bei 4.

**Bedeutung von „max. Loop-Abstand“ (10,5–10,8 ms):**
- Gemessen wird der **Abstand zwischen zwei aufeinanderfolgenden Durchläufen
  der Sim-Loop** (Wanduhr von Aufwachen zu Aufwachen, `runtime.LoopStats.max_gap`),
  das Maximum über den ganzen Lauf. Es ist **keine zusätzliche Verzögerung von
  10,6 ms** und keine Antwortzeit. Die Antwortzeiten der Requests stehen
  getrennt in §2.4.
- Der Sollabstand ist ein Physikschritt, also 10 ms. Der Anteil darüber
  (höchstens 0,5–0,8 ms) ist die **grösste Verspätung eines einzelnen
  Schritts**: Rechenzeit des Physikschritts (0,18–0,59 ms, §2.3) und Weckzeit
  von Timer und Betriebssystem. TCP-Requests verzögern die Loop also um
  weniger als 1 ms.
- Über alle Szenarien liegt der Wert bei 10,5–12,2 ms (§2.4). Auch im
  **Leerlauf ohne Requests** erreicht er 11,8–12,0 ms. Die Ausreisser bis
  ~2 ms stammen also von der Weckgenauigkeit des Systems, nicht von der
  TCP-Last.
- Die Verspätung summiert sich nicht auf: Der Akkumulator rechnet die
  Restzeit in den nächsten Schritt ein. Deshalb weicht die Simulationszeit
  höchstens 0,16 % von der Echtzeit ab, und es wird keine Zeit verworfen.
- Vorher lag der Wert bei gepipelinter Last bei bis zu 47 ms (unter
  Fremdlast, §1.5) bzw. 33 ms (ohne Fremdlast). Damals wurden Schritte
  tatsächlich gebündelt nachgeholt.

### 2.7 Beurteilung NFR-02 (verbindlich: Median < 1 ms, p99 < 5 ms)

Alle Szenarien mit Einzel-Requests erfüllen NFR-02, und zwar in beiden
Durchläufen und mit grosser Reserve:
- Höchster Median: 0,328 ms (10-ms-Takt, Trefferquote 0 %).
- Höchstes p99: 0,752 ms.
- Höchstes Maximum: 1,441 ms.

Auch die Szenarien ohne Cache-Treffer (nur Neuberechnungen) erfüllen das
Kriterium. Die Erfüllung beruht damit nicht auf Cache-freundlichen
Bedingungen. Im Vorher-Stand ohne Fremdlast waren die Dauerabfragen knapp
erfüllt (0,89–0,93 ms), der 10-ms-Takt mit 1,03 ms **nicht**.

**NFR-11:** Alle Messungen laufen lokal mit laufender Simulation (100 Hz).
Umgebung (§1.1), Dauer, Messzeit, Last und Szene (§2.1, §2.4) sind
dokumentiert, die Rohdaten liegen in `benchmarks/results/` (je mit
`environment`-Block). Die Aufrufe stehen in §2.8.

**M8 ist damit abgeschlossen** (Abnahmekriterien siehe implementation_plan.md).

### 2.8 Reproduktion

Aus dem Projektverzeichnis, venv aktiv. Vorher und Nachher wurden zweimal
abwechselnd gemessen. Vor jeder Messung wurde geprüft, dass keine fremden
Prozesse laufen (`uptime`, `pgrep -af robiemu`). Für spätere Code-Stände die
Befehle in einem Checkout des M8-Commits ausführen, weil
`before_state.py` den Arbeitsstand als Basis nimmt.

```bash
# Vorher-Stand erzeugen (Model aus dee522a, R4 N = 16)
python benchmarks/before_state.py /tmp/robiemu-before

# §2.4: TCP vorher/nachher, je Lauf 1 und 2
PYTHONPATH=/tmp/robiemu-before/src python benchmarks/tcp_performance.py \
    --scenarios m8 --out benchmarks/results/m8_before_clean_run1.json
PYTHONPATH=/tmp/robiemu-before/src python benchmarks/tcp_performance.py \
    --scenarios paced --out benchmarks/results/m8_before_clean_paced_run1.json
python benchmarks/tcp_performance.py --out benchmarks/results/m8_1_run1.json

# §2.3: Mikromessungen je Stufe (Ausgabe als JSON-Zeile, je zweimal)
ROBIEMU_SRC=/tmp/robiemu-before/src python benchmarks/model_sensors.py --label "Vorher"
for stage in O0 O1 O2 O3 O4 O5; do python benchmarks/model_sensors.py --stage $stage; done
```

`tcp_performance.py` ohne `--scenarios` misst alle Szenarien, darunter die
getakteten Szenarien, die Szenenänderungen (`headless_server.py --edit-hz`) und
den R4-Vergleich mit N = 16 (`headless_server.py --yield-every 16`). Jeder
Server ist ein eigener Prozess. Er wird auch bei Fehlern und Timeouts
beendet (Prompt 030).

**Kontrolle nach der Prüfung vor dem Commit (Prompt 030):** Das Profil steht
jetzt zusätzlich im Cache-Schlüssel (ein Identitätsvergleich), und
Profil-Container werden in Tupel umgewandelt. Eine Kontrollmessung mit
`model_sensors.py` (18:04, Load average 1,4) ergab `sense()` frei 123 µs,
blockiert 159 µs, Miss 131 / 164 µs, Treffer 0,3 µs, Physikschritt 173 / 572 µs.
Das liegt im Bereich der Stufe O5 in §2.3. Die TCP-Messungen wurden nicht
wiederholt.

**Kontrolle nach F-34 (Prompt 031):** Die Vorfilter-Boxen enthalten jetzt die
Treffertoleranz jeder Form (`hit_box`, pro `sense()` berechnet). Messung mit
`model_sensors.py` (21:03, Load average 1,3): `sense()` frei 137 µs, blockiert
171 µs, Miss 148 / 178 µs, Treffer 0,3 µs. Gegenüber Prompt 030 kostet eine
Neuberechnung damit etwa 10–13 % mehr. Hochgerechnet auf den ungünstigsten
TCP-Fall (10-ms-Takt, nur Neuberechnungen, Median 0,33 ms) sind das rund
+0,02 ms; NFR-02 bleibt mit grosser Reserve erfüllt. Die TCP-Messungen wurden
nicht wiederholt. Eine allgemeine Optimierung war ausdrücklich nicht verlangt.

## 3. M10 – Kombinierte Abnahme (Prompt 040)

NFR-02, NFR-03 und NFR-10 wurden erstmals **gleichzeitig** bei laufender
Webapp gemessen: ein Prozess mit Sim-Loop 100 Hz, Broadcast 30 Hz,
TCP-Server, mindestens einem echten, darstellenden Browser und einem
TCP-Client mit laufenden Requests. Die Simulation war nicht pausiert, der Robi
bewegte sich (Kreisfahrt) bzw. drückte gegen eine Wand.

### 3.1 Umgebung, Bedingungen, Methode

| Punkt | Wert |
|-------|------|
| Hardware | 13th Gen Intel Core i7-1360P, 16 logische CPUs, 30 GiB RAM (Notebook, **Akkubetrieb**, Energieprofil `performance`) |
| Betriebssystem | Linux 7.3.3-300.fc45.x86_64 (Fedora 45), glibc 2.44 |
| Python | 3.12.16 (`.venv`); uvicorn 0.55.0, FastAPI 0.165.1, websockets 17.4 |
| Browser | Chromium 158.0.8127.88 (Fedora-Build), headless über das DevTools-Protokoll, Fenster 1280 × 800 |
| Server | `benchmarks/web_server.py` = `python -m robiemu` plus Messpunkt `GET /bench/stats`; eigener Prozess pro Szenario; Physik 100 Hz, Broadcast 30 Hz, R4 N = 4 |
| TCP-Client | eigener Prozess (`multiprocessing`, spawn), Raw-Socket mit `TCP_NODELAY`, Antwortzeit aus Client-Sicht (`perf_counter_ns` vom Senden bis zur vollständigen Antwortzeile; gepipelint: ab dem Senden des Blocks) |
| Browser-Zählung | `window.robiemu.stats` im Chromium: **empfangen** (WebSocket-Nachrichten) und **dargestellt** (Snapshot in einem `requestAnimationFrame` gezeichnet) |
| Server-Zählung | **erzeugt** (Broadcast-Snapshots), **gesendet** (vom Hub an alle Browser übergeben), Loop-Schritte, verworfene Zeit, grösster Loop-Abstand, Loop-Abstände > 20 ms, Sensor-Cache, CPU-Zeit des Prozesses |
| Messfenster | 20 s je Szenario nach 1 s Einschwingen; Grenzen durch je eine Abfrage von `/bench/stats` und `window.robiemu.stats` |
| Szenen | Kreisfahrt: Beispielszene (`tests/fixtures/scenes/example.json`), `setLeftDriveSpeed 60` / `setRightDriveSpeed 20` (Radius ≈ 0,14 m, frei). Blockiert: `benchmarks/scenes/wall_contact.json`, `drive 100` gegen die Wand, 3 s Anlauf |
| Durchläufe | 2 vollständige Durchläufe à 9 Szenarien (2026-12-07, 20:12 und 20:15) |
| Rohdaten | `benchmarks/results/m10_run1.json`, `m10_run2.json` (mit `environment`-Block) |

**Fremdlast (geprüft und dokumentiert):** Vor jedem Durchlauf wurden die
Prozesse mit der aktuell höchsten CPU-Last (`top`, 1 s) und die gesamte
CPU-Auslastung festgehalten. Es liefen keine RobiEmu-Prozesse; der M9-Server
auf Port 8000 wurde vorher kontrolliert beendet.
- **Durchlauf 1:** System 1,3 % ausgelastet (Firefox, Desktop je < 8 % eines
  Kerns), Load average 1,3.
- **Durchlauf 2:** **Fremdlast durch Firefox** (Prozess „Isolated Web Content“
  104 %, „RDD“ = Mediendekodierung 29 %, also rund 1,4 Kerne), System 12,4 %
  ausgelastet, Load average 3,3. Das betrifft vor allem die ersten Szenarien
  (halbe Request-Rate bei Dauerlast, höhere Mediane). Die Werte bleiben als
  ungünstiger Fall stehen; auch sie erfüllen alle Kriterien.

### 3.2 Ergebnisse (Durchlauf 1 / Durchlauf 2)

Antwortzeiten in ms, Abweichung = (Schritte · 10 ms − Wanduhr) / Wanduhr.
„dargestellt/s“ ist der kleinste Wert aller darstellenden Browser.

| Szenario | Requests/s | Median | p95 | p99 | Max | Abweichung % | max. Loop ms | Cache % | dargestellt/s | CPU Server % |
|----------|-----------:|-------:|----:|----:|----:|-------------:|-------------:|--------:|--------------:|-------------:|
| Freie Kreisfahrt, Sensor/Motor abwechselnd ohne Pause | 32'351 / 16'431 | 0,024 / 0,035 | 0,059 / 0,121 | 0,137 / 0,331 | 10,8 / 16,2 | +0,012 / −0,001 | 13,5 / 16,2 | 99,4 / 98,8 | 30,01 / 30,02 | 92 / 89 |
| Blockiert an der Wand, `drive`/Sensor ohne Pause | 30'445 / 16'078 | 0,024 / 0,035 | 0,060 / 0,116 | 0,131 / 0,251 | 11,2 / 12,9 | +0,044 / +0,087 | 18,7 / 20,6 | 100,0 / 100,0 | 29,95 / 30,02 | 92 / 89 |
| Kontinuierliche Sensorabfragen | 34'457 / 18'137 | 0,022 / 0,032 | 0,056 / 0,101 | 0,106 / 0,223 | 8,4 / 16,2 | −0,009 / −0,035 | 12,6 / 16,3 | 99,7 / 99,4 | 30,00 / 29,96 | 91 / 89 |
| Sensorabfragen alle 10 ms (geringe Trefferquote) | 95 / 93 | **0,359 / 0,639** | 0,601 / 0,833 | **0,737 / 1,059** | 8,4 / 13,5 | +0,007 / −0,004 | 11,7 / 17,3 | **21,1 / 21,2** | 29,99 / 30,03 | 8 / 12 |
| Gepipelint, Blöcke à 16 | 106'499 / 60'474 | 0,089 / 0,139 | 0,195 / 0,401 | 0,495 / 1,002 | 9,3 / 15,1 | +0,010 / −0,003 | 11,9 / 15,0 | 99,8 / 99,7 | 30,00 / 29,99 | 93 / 92 |
| Gepipelint, Blöcke à 100 | 132'324 / 93'018 | 0,396 / 0,517 | 0,928 / 1,580 | 1,457 / 2,382 | 13,6 / 19,6 | +0,021 / +0,025 | 12,2 / 13,9 | 99,8 / 99,8 | 29,99 / 30,04 | 93 / 92 |
| Zwei Browser | 25'881 / 29'297 | 0,025 / 0,023 | 0,071 / 0,064 | 0,158 / 0,147 | 11,2 / 10,4 | +0,011 / +0,005 | 12,2 / 19,8 | 99,6 / 99,7 | 30,01 / 30,01 | 90 / 90 |
| Schneller + blockierter Browser | 32'540 / 28'139 | 0,023 / 0,024 | 0,059 / 0,071 | 0,114 / 0,150 | 12,2 / 14,3 | +0,009 / +0,026 | 21,3 / 15,8 | 99,7 / 99,6 | 29,96 / 29,96 | 91 / 90 |
| Browser-Verbindungen auf- und abbauen (5/s) | 22'814 / 31'565 | 0,027 / 0,023 | 0,084 / 0,060 | 0,194 / 0,125 | 12,7 / 9,5 | +0,023 / −0,028 | 17,5 / 12,7 | 99,6 / 99,7 | 30,05 / 30,01 | 90 / 91 |

**Snapshots (erzeugt → gesendet → empfangen → dargestellt), je Browser und s:**

| Szenario | erzeugt | gesendet (alle Browser) | empfangen | dargestellt | übersprungene Takte | max. Taktabstand ms | entfernte Browser |
|----------|--------:|------------------------:|----------:|------------:|--------------------:|--------------------:|------------------:|
| Einzelbrowser-Szenarien (7) | 29,95–30,04 | 29,95–30,04 | 29,95–30,04 | 29,95–30,04 | 0 | 33,6–38,6 | 0 |
| Zwei Browser | 30,01 / 29,96 | 60,02 / 59,91 | 30,01 und 30,01 / 29,96 und 29,96 | 30,01 und 30,01 / 30,01 und 30,01 | 0 | 34,7 / 33,6 | 0 |
| Schneller + blockierter Browser | 30,01 / 30,01 | 48,88 / 48,89 | 30,01 (schnell) | 29,96 (schnell) | 0 | 34,3 / 34,4 | **1 / 1** (der blockierte) |
| Verbindungen auf/ab | 30,00 / 30,01 | 34,99 / 35,01 | 30,00 / 30,01 | 30,05 / 30,01 | 0 | 35,2 / 34,0 | 0; je 106 Zyklen ohne Fehler |

- „gesendet“ enthält beim blockierten Browser die Snapshots, die bis zum
  Füllen der Socket-Puffer noch übergeben werden konnten; danach greift der
  Sende-Timeout (1 s) und der Hub entfernt ihn. Der schnelle Browser bleibt
  dabei bei 30 Darstellungen/s.
- „dargestellt“ kann minimal über „empfangen“ liegen, weil ein im Fenster
  empfangener Snapshot erst im nächsten Frame nach dem Fensterende gezählt
  wird bzw. umgekehrt (Randeffekt ≤ 1 Snapshot).
- Verworfene Simulationszeit: in **allen** Szenarien 0. Loop-Abstände über
  20 ms: höchstens 1 je Szenario (Höchstwert 21,3 ms).
- Browser-Konsole: in allen Szenarien ohne Fehler und Warnungen, keine
  Ausnahmen in der Seite.
- CPU-Last des TCP-Clients: 14–21 % eines Kerns (10-ms-Takt: ≈ 1 %).

### 3.3 Beurteilung

| Kriterium | Verbindlich | Ergebnis (beide Durchläufe, alle 9 Szenarien) | Erfüllt |
|-----------|-------------|-----------------------------------------------|---------|
| NFR-02 Median | < 1 ms | 0,022–0,639 ms (Höchstwert: 10-ms-Takt mit Trefferquote 21 % unter Fremdlast) | **ja** |
| NFR-02 p99 | < 5 ms | 0,106–2,382 ms (Höchstwert: Blöcke à 100 unter Fremdlast) | **ja** |
| NFR-03 Echtzeit | < 1 % | |Abweichung| ≤ 0,087 %, verworfene Zeit 0 | **ja** |
| NFR-10 Updates im Browser | ≥ 25/s im Durchschnitt | 29,95–30,05 **dargestellt**/s in jedem Browser | **ja** |
| NFR-11 Bedingungen | lokal, laufende Simulation, dokumentiert | §3.1, Rohdaten mit Umgebung | **ja** |

Einzelne Ausreisser (Maximum 8–20 ms) liegen in jedem Szenario weit über
dem p99, betreffen also weniger als 1 % der Requests. Ihre Ursache wurde
nicht untersucht (die Rohdaten enthalten nur Kennzahlen, keine Einzelwerte);
naheliegend sind Scheduling des Betriebssystems und Fremdlast. Für das
Maximum gibt es kein Kriterium; es ist hier offen ausgewiesen.

**M10 ist damit aus Sicht der Performance-Abnahme erfüllt.**

### 3.4 Optimierungskandidaten K-1 bis K-4 (collision_model.md)

**Nicht umgesetzt.** Zuerst wurde der bestehende Stand gemessen. Auch das
Szenario mit mechanisch blockiertem Robi (das teuerste für die Kollision)
bleibt mit p99 ≤ 0,25 ms, Abweichung ≤ 0,09 % und ohne verworfene Zeit weit
innerhalb der Kriterien. Ein Bedarf ist nicht belegt; Kontaktgenauigkeit,
Physikfrequenz, Sensoranzahl und Reichweite bleiben unverändert. F-20 war
bereits behoben.

### 3.5 Reproduktion

```bash
# Vorher prüfen: keine fremden RobiEmu-Prozesse, geringe Last
pgrep -af robiemu; uptime
python benchmarks/combined_performance.py --duration 20 --out benchmarks/results/m10_run1.json
python benchmarks/combined_performance.py --duration 20 --out benchmarks/results/m10_run2.json
# Einzelnes Szenario, z. B. zum Vergleich:
python benchmarks/combined_performance.py --duration 20 --only blocked
```

Jeder Server, Browser und Lastprozess wird auch bei Fehlern beendet. Ohne
Chromium bricht das Skript ab, weil die Abnahme einen echten Browser
verlangt.
