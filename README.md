# PGA-6DOF Attitude Benchmark

A small physics-hybrid model for predicting how a spacecraft tumbles, tested on real NASA attitude data against a Transformer ten times its size.

**Status:** research prototype. Results and one figure are public; the implementation is not ([details](#what-is-public)). [Deutsche Kurzfassung](#deutsche-kurzfassung) below.

![Attitude error on 15 unseen maneuvers and model size](david_vs_goliath.png)

## The result

Every method watches 20 noisy attitude measurements, then predicts the next 150 seconds on its own. Numbers are the attitude error in degrees over 15 orbit maneuvers that no model saw during training. Lower is better.

| | Two-in-One (ours) | Transformer | Neural ODE | Kalman filter (UKF) | UKF + linear residual |
|---|---|---|---|---|---|
| Median | **0.214** | 0.260 | 0.277 | 0.268 | 0.272 |
| Mean | **0.233** | 0.268 | 0.263 | 0.276 | 0.280 |
| Worst maneuver | 0.370 | 0.390 | **0.358** | 0.402 | 0.417 |
| Learned parameters | 60,531 | 599,299 | 172,171 | 0 | 0 |
| Two-in-One better in | – | 13 of 15 | 12 of 15 | 14 of 15 | 13 of 15 |
| Sign test p | – | 0.007 | 0.035 | 0.001 | 0.007 |

- Two-in-One has the lowest median and mean error and wins the head-to-head comparison against every other method.
- The margin is about 20 % against the Kalman filter and 18 % against the Transformer. It is consistent, not dramatic.
- On the single worst maneuver the Neural ODE is slightly better.
- Per prediction step the Transformer took about 2.5 times as long as Two-in-One on one CPU core. The plain Kalman filter is faster than both.

## How it works

Two-in-One combines three parts:

1. **A Kalman filter** (UKF) turns the noisy measurements into a start state.
2. **Known physics** (rigid-body equations) advances the state each step.
3. **A small network** adds only what the equations miss, as a bounded correction to the rotation rate.

A safety gate hands control back to the plain Kalman filter when the spacecraft behaves unlike anything in the training data. In this test it triggered on 2 % of the test segments and changed the result very little.

## Setup

- **Data:** definitive attitude (DEFATT) of the four spin-stabilised MMS spacecraft, from NASA's public [MMS Science Data Center](https://lasp.colorado.edu/mms/sdc/public/). After each orbit maneuver the spacecraft ring for hours.
- **Split:** 50 maneuvers from 2016–2020, 35 for training and 15 for testing. Maneuvers from the same days are kept on the same side, so the test days are unseen.
- **Noise:** 0.02° on attitude and 0.002°/s on rate, added artificially.
- **Training:** one model per method, trained once on the 35 training maneuvers.

## Limitations

- One random seed. The ranking has not been repeated with other seeds or other splits.
- The Transformer and the Neural ODE were each tested in one design without tuning. Tuned versions may do better.
- The reference is NASA's attitude solution, which is itself the output of a ground filter, not raw sensor data.
- Timing was measured in Python on a cloud CPU and varied by about 60 % between two measurements. Only the order is reliable, and none of it was measured on flight hardware.
- In an earlier test with a separate model per maneuver, Two-in-One failed badly on one of ten maneuvers (1.68° against 0.19° for the Kalman filter) after a burn changed the spin rate far beyond the training range. The safety gate was added because of that case. The 15 test maneuvers here contained no comparable outlier, so the gate is not yet proven.

## Earlier results in simulation

| Test | Baseline | Ours | Reference |
|---|---|---|---|
| Coupled orbit and tumbling, 200-step free prediction, attitude error | Standard network: 78.3° | Geometric hybrid of the same size: 6.9° | – |
| Unknown disturbance (fuel slosh, eddy-current braking), 150 steps, attitude error | Kalman filter without the disturbance: 68.1° | Two-in-One: 28.3° | Kalman filter that knows the disturbance: 12.3° |

Both are means over five seeds. Three things did not work: geometric-algebra layers inside the network gave no gain over a plain network in the same geometric wrapper, estimating attitude from light curves stayed at chance level, and the hybrid without a Kalman filter in front did not beat an ideal filter.

## What is public

| Public here | Withheld, available for collaboration |
|---|---|
| Results and the figure above | Two-in-One model and training pipeline |
| `public_demo_top.py`, a small symmetry demo | Simulator and all benchmark scripts |

The demo shows one principle only: a model that works in the body's own frame respects rotations and shifts of the scene exactly. It is not the benchmark model.

```bash
pip install torch
python public_demo_top.py
```

## Contact

Interested in the implementation, a joint evaluation on raw sensor data, or a research collaboration? Please open an issue in this repository.

---

## Deutsche Kurzfassung

Ein kleines Physik-Hybrid-Modell sagt die Taumelbewegung von Satelliten voraus und wurde auf echten NASA-Lagedaten (MMS-Mission) getestet. Es kombiniert einen Kalman-Filter, bekannte Starrkörper-Physik und ein kleines Netz, das nur den fehlenden Rest lernt.

- **Ergebnis:** Auf 15 Bahnmanövern, die kein Modell im Training gesehen hat, liegt der Lagefehler im Median bei 0,214 Grad. Der Kalman-Filter kommt auf 0,268, ein zehnmal größerer Transformer auf 0,260 und ein Neural ODE auf 0,277 Grad.
- **Direkter Vergleich:** Das Modell ist in 12 bis 14 der 15 Manöver besser als jedes der anderen Verfahren (Vorzeichentest p zwischen 0,001 und 0,035).
- **Einschränkungen:** ein Startwert, Vergleichsmodelle nicht abgestimmt, künstliches Messrauschen, Vergleichswert ist die bereits gefilterte Lagelösung der NASA. Im schlechtesten Einzelfall ist das Neural ODE etwas besser.
- **Öffentlich** sind die Ergebnisse, das Diagramm und eine kleine Symmetrie-Demo. Die Implementierung ist nicht öffentlich.
