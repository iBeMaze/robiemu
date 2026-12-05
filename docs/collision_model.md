# Kollisionsmodell: Herleitung, Toleranzen, Messwerte (M4)

> **Status:** Dokumentation zu `src/robiemu/model/collision.py` (M4, Prompt 016),
> ergänzt in Prompt 018. Entscheidungsgrundlage: ADR-11, ENV-07, ENV-10,
> ENV-11, ENC-03. Alle Zahlen stammen aus ausgeführten Rechnungen bzw.
> Messungen (Abschnitt 5). Ergänzt in Prompt 019: F-24 (Prüfabstand abhängig
> vom Radius), F-25 (§2.6) und F-26 (§2.5).

## 1. Modell in Kürze

- **Robi:** Kreis mit Mittelpunkt `collision_center` (lokal, V4.1:
  Gehäusemitte, 0.04 m vor der Achse) und Radius `collision_radius`
  (V4.1: r = 0.110205 m, umschliesst Kontur und Räder).
- **Eindringtiefe** in eine Form: `p = r − signed_distance(Form, Mittelpunkt)`.
  Kollision heisst `p > EPS`, Berührung (`p ≈ 0`) ist keine Kollision.
- **Zulässig** ist eine Position, wenn für jede Form `p ≤ max(EPS, p_Start)`
  gilt (Herauslösen aus Überlappungen, ENV-11).
- **Bahnprüfung:** Der Mittelpunkt bewegt sich innerhalb eines Schritts exakt
  auf einer Geraden oder einem Kreisbogen. Geprüft wird in gleichen
  Zeitabständen mit höchstens `δ = min(MAX_SAMPLE_SPACING, r/2)` Bahnlänge
  zwischen zwei Prüfpunkten (V4.1: δ = 2 mm; `sample_spacing`, F-24). Am ersten unzulässigen Prüfpunkt bestimmt eine
  Bisektion den letzten zulässigen Zeitpunkt.

## 2. Maximale unentdeckte Eindringtiefe

Zwischen zwei Prüfpunkten wird nicht geprüft. Die Frage ist, wie tief der
Kreis dort höchstens in ein Hindernis eindringen kann, ohne dass ein Prüfpunkt
es bemerkt.

### 2.1 Gerade Bahn

Die Eindringtiefe in ein Polygon ist das Maximum über seine Kanten, in einen
Kreis die Tiefe zu dessen Mittelpunkt. Entlang einer geraden Bahn ist der
Abstand zu einer Kante, solange der Lotfusspunkt auf der Kante liegt, eine
**lineare** Funktion des Wegs. Ihr Maximum im Intervall liegt an einem
Prüfpunkt und wird also erkannt. Unentdeckt bleiben kann nur Eindringen in
einen **Punkt**: eine konvexe Polygonecke, im Grenzfall einen sehr dünnen
Pfosten.

Worst Case: Ein Punkthindernis P liegt mittig zwischen zwei Prüfpunkten A und
B im Abstand δ, seitlich im Abstand h zur Bahn. An A und B gilt
`|PA| = |PB| = √(h² + δ²/4)`. Unentdeckt bleibt P, solange
`√(h² + δ²/4) ≥ r` gilt. Die grösste Eindringtiefe `r − h` ergibt sich bei
`h = √(r² − δ²/4)`:

```text
p_max,gerade = r − √(r² − δ²/4)  ≈  δ² / (8 r)       (für δ ≪ r)
```

V4.1 (r = 0.110205 m, δ = 0.002 m): **4.5371 µm** (Näherung 4.5370 µm).

Für ein kreisförmiges Hindernis mit Radius ρ_H wirkt es wie ein Punkt bei
einem Kreis mit Radius r + ρ_H. Die Schranke wird dann kleiner:
`δ² / (8 (r + ρ_H))`.

### 2.2 Gekrümmte Bahn (Kurve, Drehung an Ort)

Auf einem Kreisbogen mit Radius ρ weicht der Mittelpunkt zwischen zwei
Prüfpunkten zusätzlich um die Bogenhöhe (Sagitta) von der Sehne ab:
`σ = ρ (1 − cos(φ/2)) ≈ δ² / (8 ρ)`. Daraus folgt die Schranke

```text
p_max,Bogen ≤ r − √(r² − δ²/4) + δ² / (8 ρ)
```

Der Bahnradius des Mittelpunkts ist der Abstand zum Momentanpol, und dieser
liegt auf der Radachse (lokal x = 0). Deshalb gilt
`ρ ≥ ρ_min = |collision_center.x|`. Für V4.1 ist ρ_min = 0.04 m (Drehung an
Ort) mit σ ≤ **12.5 µm**, insgesamt also **p_max ≤ 17.04 µm**. Bei normalen
Kurven ist ρ grösser und die Schranke liegt zwischen 4.5 und 17 µm.

> **Korrektur (Prompt 018):** In Prompt 016 war pauschal „≈ 4.5 µm“
> angegeben. Das gilt nur für gerade Bahnen. Für Drehungen an Ort beträgt die
> Schranke bis 17 µm. Der Modul-Docstring wurde korrigiert.

### 2.3 Gültigkeitsgrenzen

Die Schranken gelten unter folgenden Voraussetzungen:

1. **Konstante Radgeschwindigkeiten** während des Schritts. Das ist durch das
   Modell gegeben (MOT-08), die Bahn ist dann exakt Gerade oder Kreisbogen.
2. **Statische Hindernisse** während des Schritts. Werden Hindernisse
   verschoben (UI, ENV-06), gilt der neue Zustand ab dem nächsten Schritt.
   Die dabei entstehende Überlappung behandelt ENV-11.
3. **δ ≪ r und δ ≪ ρ_min:** Die Näherungen setzen kleine Winkel zwischen
   den Prüfpunkten voraus. Gilt das nicht (z. B. ein Profil mit
   `collision_center` sehr nahe an der Achse, ρ_min → 0), greift nur die
   allgemeine Grobschranke `p ≤ δ/2 + EPS = 1 mm`. Sie folgt daraus, dass jeder
   Bahnpunkt höchstens δ/2 vom nächsten Prüfpunkt entfernt ist. Liegt der
   Mittelpunkt exakt auf der Achse (ρ_min = 0), bewegt er sich beim Drehen an
   Ort nicht, und es gibt nichts zu prüfen.
4. **Kein Durchqueren:** Ein Hindernis vollständig zu durchqueren, erfordert,
   dass der Mittelpunkt es überquert. Dann liegt er an einem Prüfpunkt
   höchstens δ/2 daneben. Mit δ = min(2 mm, r/2) gilt δ/2 ≤ r/4, die
   Eindringtiefe dort beträgt also mindestens 3r/4, und die Überlappung wird
   erkannt. Das gilt **für jeden Radius** (F-24: Vorher war δ fest 2 mm, und ein
   Robi mit r = 0.28 mm sprang durch eine 1-µm-Wand). Das gilt für **beliebig dünne** Hindernisse (getestet bis 1 µm
   Dicke). Die Schranken oben betreffen nur **streifende** Kontakte.
5. **Endergebnis:** Nach der Bisektion ist die **Endposition** jedes Schritts
   immer zulässig (`p ≤ max(EPS, p_Start)`). Die Schranke gilt nur für
   Zwischenpositionen, die nie als Zustand gespeichert werden.

### 2.4 Empirische Prüfung (Prompt 018, Skript, nicht Teil der Testsuite)

| Fall | Ergebnis |
|------|----------|
| Gerade, Punkthindernis (Radius 1 nm) mittig zwischen zwei Prüfpunkten, an beiden genau berührend | Bewegung vollständig ausgeführt (nicht erkannt); grösste Eindringtiefe entlang der Bahn bei 100 001 Zwischenpunkten: **4.5371 µm** = Schranke. Die Schranke ist **scharf**. |
| Drehung an Ort (ρ = 0.04 m), 4 mm Bahn, 2 Prüfpunkte | Abweichung der Bahnmitte von der Sehnenmitte **12.4993 µm** (Sagitta-Näherung 12.5000 µm) |

### 2.5 Präzisierung: EPS und bestehende Überlappungen (F-26)

Ein Prüfpunkt gilt als zulässig, wenn seine Eindringtiefe `p ≤ L` ist, mit
dem Limit `L = max(EPS, p₀)` je Form (`p₀` = Eindringtiefe am Schrittanfang).
Die Schranken aus §2.1/§2.2 beschreiben deshalb, wie weit `p` zwischen zwei
Prüfpunkten **über L hinaus** steigen kann. Mit `r_L = r − L` gilt:

| Fall | Schranke für `p` zwischen Prüfpunkten | Gültig, wenn |
|------|---------------------------------------|--------------|
| (a) **immer** | `p ≤ L + δ/2`. Die vorzeichenbehaftete Distanz ist 1-Lipschitz, und jeder Bahnpunkt liegt höchstens δ/2 Bahnlänge vom nächsten Prüfpunkt entfernt. | jede Bahn, jede Form, auch wenn der Mittelpunkt **im** Hindernis liegt |
| (b) Gerade | `p ≤ L + r_L − √(r_L² − δ²/4) ≈ L + δ²/(8 r_L)` | Mittelpunkt ausserhalb der Form (signed distance > 0) und `r_L > δ/2` |
| (c) Bogen | (b) zusätzlich `+ δ²/(8 ρ_min)` | wie (b), Bahnradius ≥ ρ_min |

Konsequenzen:

- **Ohne Überlappung** (`L = EPS = 1 nm`): `p ≤ EPS + 4.537 µm` (Gerade) bzw.
  `≤ EPS + 17.037 µm` (Drehung an Ort). EPS verschiebt die Schranken aus §2.1
  und §2.2 also nur um 1 nm.
- **Mit Überlappung** wächst die mögliche Überschreitung, weil `r_L` kleiner
  wird. Werte für V4.1 (r = 110.205 mm, δ = 2 mm; Rechnung Prompt 019):

  | p₀ | r_L | Überschreitung von L, Gerade | Bogen (ρ = 0.04 m) |
  |----|-----|------------------------------|--------------------|
  | 0 | 110.205 mm | 4.537 µm | 17.037 µm |
  | 30 mm | 80.205 mm | 6.234 µm | 18.734 µm |
  | 100 mm | 10.205 mm | 49.111 µm | 61.611 µm |
  | 109 mm | 1.205 mm | 532.284 µm | 544.784 µm |
  | ≥ r − 1 mm | ≤ 1 mm (= δ/2) | nur Grobschranke (a): 1 mm | 1 mm |

- **Mittelpunkt im Hindernis** (`p₀ > r`): Die Eindringtiefe ist dort das
  Minimum der Abstände zu den Kanten, eine konkave Funktion. Ihr Maximum kann
  zwischen zwei Prüfpunkten liegen; es gilt nur (a).
- In allen Fällen gilt weiterhin: Die **Endposition** jedes Schritts erfüllt
  `p ≤ L` (Bisektion), die Überschreitungen betreffen nur nie gespeicherte
  Zwischenpositionen. Über mehrere Schritte nimmt `L` je Form nicht zu.

### 2.6 Einschränkungen der Regel „Startüberlappung als Limit“ (F-25)

Die Regel `L = max(EPS, p₀)` ermöglicht das Herauslösen (ENV-11) mit
minimalem Aufwand. Sie hat folgende **bewusst in Kauf genommene**
Einschränkungen. Der Algorithmus bleibt unverändert (Entscheid Prompt 019).

1. **Gleiten in der Überlappung:** Bewegungen, bei denen die Eindringtiefe
   konstant bleibt, sind unbegrenzt erlaubt. Beispiel (Prompt 019): Der Robi
   überlappt eine Wand um 30 mm und fährt parallel 5 s mit `drive(100)`. Er
   legt 0.489 m zurück, die Tiefe bleibt 30.00 mm.
2. **Durchfahren statt Herauslösen:** Liegt der Kollisionsmittelpunkt in einem
   Hindernis jenseits von dessen Mitte, nimmt die Tiefe in **beide**
   Richtungen ab, also auch auf der Gegenseite. Beispiel: Mittelpunkt bei
   y = −0.040 m in einer 5 cm dicken Wand (Mitte −0.025 m). Fahrt nach unten
   ergibt nach 5 s y = −0.529 m, der Robi ist durch die Wand hindurch. Bei einer
   **Randwand** kann der Robi so das Spielfeld verlassen. Zurück Richtung
   Wandmitte bleibt er blockiert.
3. **Keine Richtungsführung:** Das Limit sagt nur „nicht tiefer“. Welcher
   Ausweg gewählt wird, bestimmen allein die Sollwerte des Steuerprogramms.
4. **Limit pro Schritt und pro Form:** Das Limit wird zu Beginn jedes Schritts
   neu bestimmt. Die Tiefe in einer Form nimmt über Schritte nicht zu. Ein
   anderes Hindernis, das zu Beginn nicht überlappt, ist normal geschützt
   (Limit EPS).
5. **Höhere unentdeckte Überschreitung** bei tiefer Startüberlappung (§2.5).

Ursache aller Punkte ist eine Überlappung, die nur durch **manuelle
Szenenbearbeitung** entstehen kann (ENV-06/ENV-11). Bei normalem Betrieb ohne
Startüberlappung treten sie nicht auf.

**Anforderung für M11 (ENV-12, Prompt 020):** Bei aktivierten Randwänden darf
der Robi nach einer manuell verursachten Überlappung das Spielfeld **nicht
durch die Randwand verlassen** (Einschränkung 2). Die Umsetzung erfolgt mit
der manuellen Szenenbearbeitung in M11, z. B. indem Platzierungen mit
Überlappung einer Randwand verhindert oder korrigiert werden. Der
Kollisionsalgorithmus bleibt bis dahin unverändert.

## 3. Numerische Toleranzen

| Grösse | Wert | Ort | Bedeutung |
|--------|------|-----|-----------|
| `EPS` | 1e-9 m (bzw. m²) | `geometry` | Allgemeine Vergleichstoleranz. Berührung (Eindringtiefe ≤ EPS) ist keine Kollision. Kollinearität, Randpunkte, Mindestfläche und -kantenlänge von Polygonen. |
| Limit je Form | `max(EPS, p_Start)` | `collision.overlap_limits` | Zulässige Eindringtiefe im Schritt; erlaubt das Herauslösen (ENV-11). |
| `MAX_SAMPLE_SPACING` | 2e-3 m | `collision` | Obergrenze der Bahnlänge zwischen Prüfpunkten. Wirksamer Abstand `δ = sample_spacing(r) = min(2 mm, r/2)` (F-24; V4.1: 2 mm). |
| `sample_count` | `ceil(L/δ − 1e-12)` | `collision` | `1e-12` verhindert einen zusätzlichen Prüfpunkt durch Rundung, wenn L ein exaktes Vielfaches von δ ist. |
| `CONTACT_TOLERANCE` | 1e-10 m | `collision` | Genauigkeit des Kontaktpunkts entlang der Bahn. Die Bisektion endet, wenn das Restintervall ≤ 0.1 nm Bahn entspricht (`bisection_steps`: 24 Schritte bei 0.977 mm Bahn pro 10-ms-Schritt). Der Kontaktpunkt liegt immer auf der zulässigen Seite. |
| `_SINC_SERIES_LIMIT` | 1e-4 | `kinematics` | Unterhalb dieses Arguments nutzt `sinc` die Reihe 1 − x²/6 (Abbruchfehler < x⁴/120 ≈ 8e-19). |
| `_ENCODER_TOLERANCE` | 1e-6 Schritte | `kinematics` | Gleicht Summationsfehler aus, damit eine volle Umdrehung exakt 528 Schritte ergibt. |
| Gleitkomma-Auflösung | ≈ 2.2e-16 m bei \|x\| ≈ 1 m | Python `float` | Liegt etwa 5.7 Grössenordnungen unter `CONTACT_TOLERANCE` und 6.7 unter `EPS`; die Toleranzen sind daher numerisch erreichbar. |

**Zusammenspiel:** `CONTACT_TOLERANCE` (0.1 nm) < `EPS` (1 nm). Die Bisektion
findet den Kontakt also genauer, als `EPS` zwischen Berührung und Kollision
unterscheidet. Nach einem blockierten Schritt steht der Robi damit innerhalb
von `EPS` am Hindernis, und der nächste Schritt in dieselbe Richtung ist
sofort blockiert (getestet: `test_fully_blocked_changes_nothing_including_encoders`).

## 4. Optimierungskandidaten für M10 (nicht umgesetzt)

> Gemäss Vorgabe (F-20, Prompt 018) **keine** Optimierung vor den Messungen in
> M10. Die folgenden Punkte sind Kandidaten mit erwarteter Wirkung. Die
> Wirkungen sind **Schätzungen**, nicht gemessen.

| Kandidat | Idee | Erwartete Wirkung (Schätzung) | Auswirkung auf das Verhalten |
|----------|------|-------------------------------|------------------------------|
| **K-1: Kontaktgenauigkeit reduzieren** | `CONTACT_TOLERANCE` z. B. von 1e-10 m auf 1e-6 m (1 µm) | Bisektion 10 statt 24 Schritte bei 0.977 mm Bahn. Ein blockierter Schritt hat dann etwa 11 statt 25 Zulässigkeitsprüfungen, also grob 2.2-mal weniger Aufwand (Schätzung ≈ 1.0 ms statt ≈ 2.3 ms). | Der Robi bleibt bis zu 1 µm **vor** dem Kontakt stehen, nie dahinter. Das liegt weit unter der Sensorauflösung (Ganzzahlen, PAR-01) und der unentdeckten Eindringtiefe (≤ 17 µm). Zu beachten: Bei einer Toleranz > `EPS` ist der nächste Schritt nicht mehr „sofort blockiert“, sondern rückt erneut bis zu 1 µm vor. Tests mit `abs=1e-9` am Kontakt müssten angepasst werden. |
| K-2: Vorauswahl der Formen (Broad Phase) | Nur Formen prüfen, deren Abstand zum Startmittelpunkt ≤ Bahnlänge + r ist | Bei 6 Formen und nur einer Wand in Reichweite etwa 6-mal weniger Abstandsberechnungen | keine (exakt dieselben Ergebnisse) |
| K-3: Randwände zwischenspeichern | `Arena.wall_shapes()` einmal statt bei jedem Aufruf erzeugen (F-20) | wirkt nur, wenn `obstacle_shapes` pro Schritt aufgerufen wird | keine |
| K-4: Blockade früh erkennen | Ist der Robi am Startpunkt bereits in Kontakt und führt schon ein winziger Teilschritt zu `p > Limit`, Bisektion überspringen | blockierter Schritt nahe beim Aufwand eines freien Schritts | keine, wenn die Bedingung exakt formuliert ist |

## 5. Bisherige Performance-Messwerte

**Testbedingungen (alle Messungen):**
- Linux x86_64, 16 Kerne, `.venv` Python 3.12.16, lokal.
- Gemessen mit `time.perf_counter` über n Wiederholungen derselben Operation;
  angegeben ist der Mittelwert pro Operation.
- Im Hintergrund lief der (untätige) RobiEmu-Webserver.
- Keine CPU-Isolierung oder Frequenzfixierung. Die Werte sind Richtwerte,
  keine Abnahmemessungen nach NFR-11 (diese folgen in M8/M10 unter laufender
  Simulation).

| Datum / Prompt | Messung | Bedingungen | Ergebnis |
|----------------|---------|-------------|----------|
| Prompt 004 | Basislinie TCP ohne Model: `drive(10)` mit Original-`RobiAPI` gegen minimalen asyncio-Server | localhost, 5000 Requests, 1 Lauf | 49 277 Req/s, Median 0.020 ms, p99 0.026 ms |
| Prompt 004 | dito `getDistSensorValues()` | dito | 25 111 Req/s, Median 0.039 ms, p99 0.069 ms |
| Prompt 007 | WebSocket-Ping über echten Client (nur Information) | 200 Pings, 1 Lauf | Median 0.055 ms, Max. 0.291 ms |
| Prompt 016 | `collision.move`, freie Fahrt | Beispielszene (6 Formen: 2 Hindernisse, 4 Wände), dt = 10 ms, 2000 Schritte, 1 Lauf | 170.1 µs/Schritt |
| Prompt 016 | `collision.move`, blockiert an Ostwand, **feste 40** Bisektionsschritte | dito | 3517.5 µs/Schritt |
| Prompt 016 | dito, **toleranzbasiert** (24 Schritte) | dito | 2268.9 µs/Schritt |
| Prompt 016 | Laufzeit `tests/unit/test_collision.py` (vor und nach der Bisektions- und Testanpassung) | pytest | 35.12 s → 6.75 s |
| **Prompt 018** | `collision.move`, freie Fahrt `drive(100)` | wie Prompt 016, **5 Läufe × 2000 Schritte** | Median **178.2 µs** (min 173.5, max 179.8) |
| **Prompt 018** | `collision.move`, freie Drehung `turn(100)` | dito | Median **176.0 µs** (min 175.8, max 177.1) |
| **Prompt 018** | `collision.move`, blockiert an Ostwand | dito | Median **2276.8 µs** (min 2215.9, max 2310.2) |

**Einordnung (für M10):** Bei einem Physiktakt von 100 Hz (dt = 10 ms)
entspricht ein blockierter Robi etwa 23 % eines Kerns allein für die
Kollision, ein freier etwa 1.8 %. Sensorberechnung (M5), Broadcast und
TCP-Last kommen hinzu. Ob NFR-03 (Echtzeitabweichung < 1 %) erfüllt wird,
zeigt erst die Messung in M10. Bei Bedarf werden die Kandidaten aus
Abschnitt 4 geprüft.
