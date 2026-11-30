# PGA-6DOF Attitude Benchmark

Learned prediction of the coupled orbit and tumbling motion (6 degrees of freedom) of an asymmetric rigid satellite, comparing a standard neural network against models with built-in rigid-body geometry.

**Status:** research prototype on simulated data. Results, figures and a small symmetry demo are public. The benchmark implementation is not (see [What is withheld](#what-is-public-and-what-is-withheld)).

[Deutsche Fassung weiter unten](#deutsche-fassung)

---

## Latest result: Kalman filter + known physics + learned residual torque

The satellite is subject to disturbances for which the classical model has no formula: internal fuel slosh (a hidden state that is never measured) and asymmetric eddy-current braking. Every method receives the same window of 20 noisy measurements (5 % on position, velocity and angular velocity, 5° on attitude) and then predicts 150 steps on its own.

| Method | What it is |
|---|---|
| UKF ideal | Unscented Kalman filter plus rigid-body equations with known inertia and gravity gradient. It is not given the disturbance. |
| **Two-in-One** | The same UKF provides the start state. Each prediction step is the known rigid-body physics plus a small network that adds only the missing disturbance, as a bounded correction to the angular velocity computed in the body frame. |
| UKF full physics | Reference: the same filter with the complete equations, including slosh and braking. |

Mean over seeds 0–4, 48 unseen trajectories per seed (range over seeds in parentheses). Lower is better, except in the last row, where 1 is correct.

| Measure | UKF ideal | Two-in-One | UKF full physics |
|---|---|---|---|
| Attitude error, steps 1–30 (degrees) | 8.7 | 4.5 | 2.5 |
| Attitude error, steps 1–75 (degrees) | 27.6 | 10.8 | 5.3 |
| Attitude error, mean over 150 steps (degrees) | 68.1 (62.6–75.3) | **28.3** (27.0–32.5) | 12.3 (11.1–13.9) |
| Position error, mean over 150 steps (orbit radius = 1) | 0.108 | 0.100 | 0.088 |
| Tumbling energy at the end (true value = 1) | 1.67 | 0.90 | 0.99 |

- Two-in-One was better than the ideal UKF on attitude in all five seeds and closes about 71 % of the gap between the ideal filter and the full-physics reference.
- A filter that knows the disturbance as a formula remains more than twice as accurate.
- The position error is essentially unchanged. The learned part corrects rotation only.
- The model still brakes slightly too much over long horizons (final tumbling energy 0.74–0.95 of the true value).

Limitations specific to this result:

- The residual model was trained on 900 simulated flights of the **same satellite** with the same disturbance. It has not been tested on a different object.
- The disturbances are simulated and deliberately strong.
- The "ideal" UKF was denied the disturbance on purpose. Operational filters often estimate unknown disturbance torques with simple augmented states, which this comparison does not include.
- One model size and one training budget. The implementation is not public.

![Two-in-One benchmark, seed 0](two_in_one_benchmark.png)

*Seed 0. Top: attitude and position error over the 150 predicted steps. Bottom left: tumbling energy relative to the start. Figure labels are in German.*

## Summary

- A geometric wrapper around an ordinary small network reduces the 200-step position error by a factor of about 9 and the attitude error by a factor of about 11 compared with a standard MLP of the same size (mean over 5 random seeds).
- The gain comes from the wrapper: the model sees the scene from the satellite's own frame, composes each step as an exact rigid motion, and advances the orbit in the inertial frame.
- Replacing the ordinary network inside the wrapper with geometric-algebra layers (geometric product or commutator product) did **not** help in these tests. The plain network inside the wrapper was the most accurate and the fastest.
- With magnetic damping and 5 % sensor noise on the initial state, the hybrid model stays within about 13–16 % of the error of a perfect simulator started from the same noisy measurement.

## Task

A simulator generates trajectories of an asymmetric rigid body on a bound orbit around a central body. Orbit and rotation are coupled through the gravity-gradient torque. Each model receives one state (position, velocity, orientation, angular velocity) and predicts the state one time step later. For evaluation it is given only the initial state and then predicts 200 steps on its own output (free rollout), on trajectories it has never seen.

## Models

All models have about 62,000 parameters and are trained with identical data, batches, optimiser, learning-rate schedule and number of steps (4,000).

| Model | Input and output handling | Inner network |
|---|---|---|
| Standard MLP | raw state in world coordinates | MLP |
| **PGA hybrid** | geometric wrapper (projective geometric algebra) | MLP |
| PGA network | same wrapper | layers using the geometric product |
| Bivector network | same wrapper | layers using the commutator product |

## Results: lab benchmark

Mean error over a 200-step free rollout, median over 16 unseen trajectories, averaged over seeds 0–4. Trained on 600 trajectories. Lower is better.

| Model | Position error (orbit radius = 1) | Attitude error (degrees) | Angular-momentum error (relative) | Energy error (relative) |
|---|---|---|---|---|
| Standard MLP | 0.403 | 78.3 | 5.4e-2 | 1.8e-2 |
| **PGA hybrid** | **0.047** | **6.9** | 6.8e-3 | 2.7e-3 |
| PGA network | 0.227 | 22.9 | 1.8e-2 | 5.9e-3 |
| Bivector network | 0.074 | 10.3 | 6.6e-3 | 2.4e-3 |

The hybrid beat the standard MLP on all four measures in all five seeds. Between the hybrid and the bivector network, angular-momentum and energy errors are within seed-to-seed variation.

With only 50 training trajectories, the hybrid remained ahead of the bivector network (position error 0.113 vs 0.160, attitude error 15.5° vs 28.3°).

![Lab benchmark, seed 0](pga_vs_mlp_ergebnis.png)

*Seed 0. Left: one test trajectory. Right: violation of the conservation laws during the free rollout.*

## Results: disturbance and noise benchmark

The simulator additionally includes a dipole magnetic field that damps the tumbling through eddy currents, so energy and angular momentum are no longer conserved. "Noisy start" adds Gaussian measurement noise to the initial state (position: 5 % of the orbital distance, attitude: 5°, one sigma). Models are trained on clean data. Mean over 200 steps, median over 32 unseen trajectories, averaged over seeds 0–4.

| Measure | Clean start: Standard MLP | Clean start: PGA hybrid | Noisy start: Standard MLP | Noisy start: PGA hybrid | Noisy start: physics limit |
|---|---|---|---|---|---|
| Position error (orbit radius = 1) | 0.482 | 0.096 | 0.490 | 0.370 | 0.328 |
| Attitude error (degrees) | 86.4 | 25.4 | 87.1 | 43.6 | 37.5 |
| Energy deviation from truth | 3.1e-2 | 5.7e-3 | 3.5e-2 | 1.7e-2 | 1.7e-2 |
| Angular-momentum deviation from truth | 8.5e-2 | 1.1e-2 | 9.5e-2 | 4.3e-2 | 3.8e-2 |

"Physics limit" is the exact simulator started from the same noisy measurement. No model can do better, because the error is already in the measurement. Under noise the hybrid was better than the standard MLP on all four measures in four seeds and on three in one.

![Disturbance and noise benchmark, seed 0](realitaets_benchmark.png)

*Seed 0. Top right and bottom left: error over time, with the physics limit in grey. Bottom right: loss of tumbling energy through magnetic damping.*

## What is public and what is withheld

| Public in this repository | Proprietary core, available for collaboration |
|---|---|
| Benchmark results and figures | Implementation of the PGA hybrid model |
| Description of task, models and evaluation | Simulator with gravity-gradient and magnetic-damping torques |
| `public_demo_top.py`: a small symmetry demo on a free spinning top | Training and evaluation pipeline, including the noise benchmark |
| | Two-in-One model (filter, physics step and learned residual) |

The demo shows one principle only: a model that works in the body's own frame is exactly equivariant under rotations and shifts of the scene. It is not the benchmark model.

## Limitations

- All data are simulated. Nothing here has been tested on flight or observation data.
- Normalised units. The satellite is deliberately oversized and the magnetic damping deliberately strong so that both effects are visible within 200 steps. Real eddy-current damping acts over days to years.
- The magnetic dipole axis is fixed in space, and the field acts only as a damping torque.
- One model size, one training budget, one satellite shape, five seeds, trained on a CPU.
- The dynamics are chaotic. Every model eventually diverges from the true trajectory; the benchmark measures how fast.
- The geometric-algebra networks were tested in one untuned design each. Other designs may perform differently.

## Run the demo

```bash
pip install torch
python public_demo_top.py
```

Typical output:

```
Model                             Parameters    One-step error    Symmetry violation
Plain MLP (world coordinates)          5,901          3.04e-05              1.57e-02
Body-frame MLP                         5,388          1.44e-05              9.54e-07
```

## Contact

Interested in the full implementation, a joint evaluation on real data, or a research collaboration? Please open an issue in this repository.

---

# Deutsche Fassung

Gelernte Vorhersage der gekoppelten Bahn- und Taumelbewegung (6 Freiheitsgrade) eines asymmetrischen starren Satelliten. Verglichen wird ein gewöhnliches neuronales Netz mit Modellen, in die die Geometrie starrer Körper eingebaut ist.

**Stand:** Forschungs-Prototyp auf simulierten Daten. Öffentlich sind Ergebnisse, Diagramme und eine kleine Symmetrie-Demo. Die Implementierung des Benchmarks ist nicht öffentlich.

## Neuestes Ergebnis: Kalman-Filter + bekannte Physik + gelerntes Rest-Störmoment

Der Satellit hat Störungen, für die das klassische Modell keine Formel hat: Treibstoff-Schwappen im Inneren (ein versteckter Zustand, der nie gemessen wird) und eine asymmetrische Wirbelstrom-Bremsung. Alle Verfahren bekommen dasselbe Fenster aus 20 verrauschten Messungen (5 % auf Position, Geschwindigkeit und Drehgeschwindigkeit, 5° auf der Lage) und sagen danach 150 Schritte frei voraus.

| Verfahren | Was es ist |
|---|---|
| UKF ideal | Unscented-Kalman-Filter plus Starrkörper-Gleichungen mit bekanntem Trägheitstensor und Gravitationsgradient. Die Störung kennt er nicht. |
| **Two-in-One** | Derselbe UKF liefert den Startzustand. Jeder Vorhersageschritt ist die bekannte Starrkörper-Physik plus ein kleines Netz, das nur die fehlende Störung ergänzt, als begrenzte Korrektur der Drehgeschwindigkeit aus Sicht des Satelliten. |
| UKF volle Physik | Maßstab: derselbe Filter mit den vollständigen Gleichungen, einschließlich Schwappen und Bremsung. |

Mittel über die Startwerte 0–4, je 48 ungesehene Flüge (Spanne über die Startwerte in Klammern). Kleiner ist besser, außer in der letzten Zeile; dort ist 1 richtig.

| Kennzahl | UKF ideal | Two-in-One | UKF volle Physik |
|---|---|---|---|
| Lagefehler, Schritte 1–30 (Grad) | 8,7 | 4,5 | 2,5 |
| Lagefehler, Schritte 1–75 (Grad) | 27,6 | 10,8 | 5,3 |
| Lagefehler, Mittel über 150 Schritte (Grad) | 68,1 (62,6–75,3) | **28,3** (27,0–32,5) | 12,3 (11,1–13,9) |
| Positionsfehler, Mittel über 150 Schritte (Bahnradius = 1) | 0,108 | 0,100 | 0,088 |
| Taumel-Energie am Ende (wahrer Wert = 1) | 1,67 | 0,90 | 0,99 |

- Two-in-One war bei der Lage in allen fünf Startwerten besser als der ideale UKF und schließt rund 71 % der Lücke zwischen idealem Filter und dem Maßstab mit voller Physik.
- Ein Filter, der die Störung als Formel kennt, bleibt mehr als doppelt so genau.
- Der Positionsfehler ändert sich praktisch nicht. Der gelernte Teil korrigiert nur die Drehung.
- Auf lange Sicht bremst das Modell noch leicht zu stark (Taumel-Energie am Ende 0,74–0,95 des wahren Werts).

Einschränkungen speziell zu diesem Ergebnis:

- Das Restmodell wurde auf 900 simulierten Flügen **desselben Satelliten** mit derselben Störung trainiert. An einem anderen Objekt ist es nicht getestet.
- Die Störungen sind simuliert und absichtlich stark.
- Dem „idealen“ UKF wurde die Störung absichtlich vorenthalten. Operative Filter schätzen unbekannte Störmomente oft mit einfachen Zusatz-Zuständen mit; das enthält dieser Vergleich nicht.
- Eine Modellgröße und ein Trainingsumfang. Die Implementierung ist nicht öffentlich.

Diagramm: `two_in_one_benchmark.png` (siehe oben).

## Zusammenfassung

- Eine geometrische Hülle um ein gewöhnliches kleines Netz senkt den Positionsfehler über 200 Schritte etwa um den Faktor 9 und den Lagefehler etwa um den Faktor 11 gegenüber einem gleich großen Standard-MLP (Mittel über 5 Startwerte).
- Der Gewinn stammt aus der Hülle: Das Modell sieht die Szene aus Sicht des Satelliten, setzt jeden Schritt als exakte Starrkörper-Bewegung zusammen und schreibt die Bahn im raumfesten System fort.
- Netze mit geometrischer Algebra im Inneren (geometrisches Produkt oder Kommutator-Produkt) haben in diesen Tests **nicht** geholfen. Das gewöhnliche Netz in der Hülle war am genauesten und am schnellsten.
- Mit Magnetfeld-Dämpfung und 5 % Sensorrauschen am Startzustand bleibt das Hybrid-Modell etwa 13–16 % über dem Fehler eines perfekten Simulators, der von derselben verrauschten Messung startet.

## Aufgabe

Ein Simulator erzeugt Flüge eines asymmetrischen starren Körpers auf einer gebundenen Bahn um einen Zentralkörper. Bahn und Drehung sind über das Gravitationsgradienten-Moment gekoppelt. Jedes Modell bekommt einen Zustand (Position, Geschwindigkeit, Lage, Drehgeschwindigkeit) und sagt den Zustand einen Zeitschritt später voraus. Bewertet wird die freie Vorhersage: Das Modell bekommt nur den Startzustand und rechnet 200 Schritte auf seinen eigenen Ausgaben weiter, auf Flügen, die es nie gesehen hat.

## Modelle

Alle Modelle haben rund 62.000 Parameter und werden mit denselben Daten, Batches, Optimierer, Lernraten-Verlauf und derselben Schrittzahl (4.000) trainiert.

| Modell | Ein- und Ausgabe | Inneres Netz |
|---|---|---|
| Standard-MLP | Rohzustand in Weltkoordinaten | MLP |
| **PGA-Hybrid** | geometrische Hülle (projektive geometrische Algebra) | MLP |
| PGA-Netz | dieselbe Hülle | Schichten mit geometrischem Produkt |
| Bivektor-Netz | dieselbe Hülle | Schichten mit Kommutator-Produkt |

## Ergebnisse: Labor-Benchmark

Mittlerer Fehler über 200 Schritte freie Vorhersage, Median über 16 ungesehene Flüge, gemittelt über die Startwerte 0–4. Training auf 600 Flügen. Kleiner ist besser.

| Modell | Positionsfehler (Bahnradius = 1) | Lagefehler (Grad) | Drehimpuls-Fehler (relativ) | Energie-Fehler (relativ) |
|---|---|---|---|---|
| Standard-MLP | 0,403 | 78,3 | 5,4e-2 | 1,8e-2 |
| **PGA-Hybrid** | **0,047** | **6,9** | 6,8e-3 | 2,7e-3 |
| PGA-Netz | 0,227 | 22,9 | 1,8e-2 | 5,9e-3 |
| Bivektor-Netz | 0,074 | 10,3 | 6,6e-3 | 2,4e-3 |

Das Hybrid-Modell schlug das Standard-MLP in allen fünf Läufen in allen vier Messgrößen. Zwischen Hybrid und Bivektor-Netz liegen Drehimpuls- und Energie-Fehler innerhalb der Streuung zwischen den Läufen.

Mit nur 50 Trainingsflügen blieb das Hybrid-Modell vor dem Bivektor-Netz (Positionsfehler 0,113 gegen 0,160, Lagefehler 15,5° gegen 28,3°).

Diagramm: `pga_vs_mlp_ergebnis.png` (siehe oben).

## Ergebnisse: Benchmark mit Störungen und Rauschen

Der Simulator enthält zusätzlich ein Dipol-Magnetfeld, das das Taumeln über Wirbelströme abbremst; Energie und Drehimpuls sind dadurch nicht mehr erhalten. „Verrauschter Start“ heißt: Gaußsches Messrauschen am Startzustand (Position 5 % des Bahnabstands, Lage 5°, ein Sigma). Trainiert wird auf sauberen Daten. Mittel über 200 Schritte, Median über 32 ungesehene Flüge, gemittelt über die Startwerte 0–4.

| Messgröße | Sauberer Start: Standard-MLP | Sauberer Start: PGA-Hybrid | Verrauschter Start: Standard-MLP | Verrauschter Start: PGA-Hybrid | Verrauschter Start: Physik-Grenze |
|---|---|---|---|---|---|
| Positionsfehler (Bahnradius = 1) | 0,482 | 0,096 | 0,490 | 0,370 | 0,328 |
| Lagefehler (Grad) | 86,4 | 25,4 | 87,1 | 43,6 | 37,5 |
| Energie: Abweichung von der Wahrheit | 3,1e-2 | 5,7e-3 | 3,5e-2 | 1,7e-2 | 1,7e-2 |
| Drehimpuls: Abweichung von der Wahrheit | 8,5e-2 | 1,1e-2 | 9,5e-2 | 4,3e-2 | 3,8e-2 |

Die „Physik-Grenze“ ist der exakte Simulator, gestartet von derselben verrauschten Messung. Besser kann kein Modell sein, weil der Fehler schon in der Messung steckt. Unter Rauschen war das Hybrid-Modell in vier Läufen in allen vier Messgrößen besser als das Standard-MLP, in einem Lauf in drei.

Diagramm: `realitaets_benchmark.png` (siehe oben).

## Was öffentlich ist und was nicht

| Öffentlich in diesem Repository | Geschützter Kern, offen für Zusammenarbeit |
|---|---|
| Ergebnisse und Diagramme | Implementierung des PGA-Hybrid-Modells |
| Beschreibung von Aufgabe, Modellen und Auswertung | Simulator mit Gravitationsgradient und Magnetfeld-Dämpfung |
| `public_demo_top.py`: kleine Symmetrie-Demo an einem freien Kreisel | Trainings- und Auswertungs-Ablauf einschließlich Rausch-Benchmark |
| | Two-in-One-Modell (Filter, Physik-Schritt und gelerntes Restmodell) |

Die Demo zeigt nur ein Prinzip: Ein Modell, das im Körper-System rechnet, verhält sich bei Drehungen und Verschiebungen der Szene exakt symmetrisch. Sie ist nicht das Benchmark-Modell.

## Einschränkungen

- Alle Daten sind simuliert. Nichts wurde an Flug- oder Beobachtungsdaten getestet.
- Normierte Einheiten. Der Satellit ist absichtlich übergroß und die Magnetfeld-Dämpfung absichtlich stark, damit beide Effekte innerhalb von 200 Schritten sichtbar sind. Echte Wirbelstrom-Dämpfung wirkt über Tage bis Jahre.
- Die Dipol-Achse steht fest im Raum, und das Feld wirkt nur als Bremsmoment.
- Eine Modellgröße, ein Trainingsumfang, eine Satelliten-Form, fünf Startwerte, trainiert auf einer CPU.
- Die Dynamik ist chaotisch. Jedes Modell läuft irgendwann von der wahren Bahn weg; gemessen wird, wie schnell.
- Die Netze mit geometrischer Algebra wurden jeweils nur in einer ungetunten Bauart getestet. Andere Bauarten können anders abschneiden.

## Demo ausführen

```bash
pip install torch
python public_demo_top.py
```

## Kontakt

Interesse an der vollständigen Implementierung, einer gemeinsamen Auswertung auf echten Daten oder einer Forschungs-Zusammenarbeit? Bitte ein Issue in diesem Repository eröffnen.
