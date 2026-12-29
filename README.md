# MeshTwin

**Detecting clogged fish-cage nets with two flow sensors and an ESP32.**

Algae and shellfish grow on the nets of sea cages. Less water gets through, oxygen drops and the fish suffer. MeshTwin compares the current outside and inside the cage to estimate how clogged the net is, and watches oxygen, temperature, salinity and pH to tell fouling apart from other problems.

This is a hackathon prototype. The physics is based on published research, **the sensor data is simulated**, and the detection runs on a real ESP32.

4th place, TechNovate Hackathon (BlueTech), Faculty of Sciences, Agadir, December 2026. Team AquaNexus.

![Dashboard with a heavily fouled net](docs/images/dashboard.png)

## How it works

```mermaid
flowchart LR
  A[Cage simulation] --> B[6 virtual sensors<br>noise and faults]
  B -- USB, every 0.5 s --> C[ESP32<br>features + decision tree]
  C -- state --> D[Web dashboard]
  C -- Wi-Fi --> E[Phones]
```

The dashboard simulates a 20 m sea bass cage off Agadir. You can change the current, foul the net or break a sensor, and the ESP32 answers with one of eight states: normal, fouling warning, fouling critical, low oxygen, hypoxia, strong current, thermal stress or sensor fault.

![The ESP32 answering over USB, in an earlier English version of the dashboard](docs/images/esp32_live.png)

*The board answering live: 216 µs per reading, 19 ms round trip.*

## Results

All scores are on **simulated** episodes that were held out from training. They show that the method is consistent, not how it would perform at sea.

| Decision tree with | Accuracy |
|---|---|
| the 6 raw sensor values | 72.3 % |
| raw values + engineered features | **91.9 %** |

The features do most of the work:

- **Smoothed flow loss**, `1 - (V_in / V_out) / r0`, where `r0` is the ratio measured on the clean net. It holds its value at slack water, when the ratio is only noise. Without it the score falls to 72.5 %.
- **Oxygen saturation** instead of mg/L, so cold and warm water can be compared.
- **Two fault flags**: one flow sensor reads zero while the other sees water moving, or a value is impossible in seawater.

What we learned by testing it further (`ml/evaluate.py`):

- **A hand-written rule does as well as the tree**: 92.4 % against 91.9 % on average over five splits. The labels are thresholds on the simulated physics, so this is expected. A learned model has to prove itself on real data.
- **Sensor noise is the main risk.** With twice the noise, the tree drops to 81 %.
- **Calibration matters.** A 10 % error on `r0` costs 3 to 5 points.
- **Early fouling is the hardest state** (precision 0.70), because it sits close to a normal net.

The firmware logic, compiled on a PC, gives the same answer as Python on all 2,664 rows of the test recordings.

## Try it

**Dashboard.** Open `dashboard/index.html` in Chrome or Edge. Without a board it runs the same model in the browser. The interface is in French.

**With an ESP32.**
1. Open `firmware/MeshTwin_Cage_ESP32/MeshTwin_Cage_ESP32.ino` in the Arduino IDE, choose *ESP32 Dev Module* and upload.
2. Close the Serial Monitor, open the dashboard and click **Connecter l'ESP32 (USB)**.
3. Click **Auto-test ESP**. The log should show 40/40.

The last live run on a board was the hackathon version. This tidied sketch has only been checked on a PC, so if it does not compile or the auto-test does not show 40/40, please open an issue.

Phones can join the `MeshTwin` Wi-Fi and open `http://192.168.4.1`. If Wi-Fi makes the board reset, run `python tools/phone_server.py` and use the laptop's hotspot.

**Rebuild the data and the model.**
```
pip install -r requirements.txt
python ml/generate_dataset.py
python ml/train_model.py
python ml/build_test_sets.py
python ml/evaluate.py
python -m pytest tests
```

## What is in the repo

| Folder | Content |
|---|---|
| `ml/` | Simulator, features, training and evaluation |
| `firmware/` | ESP32 sketch, with the exported tree |
| `dashboard/` | 3D web dashboard and phone page |
| `notebooks/` | First prototype: a simulated two-branch test bench |
| `tools/` | Replay a recording to the ESP32, phone server |
| `blender/` | Script that builds the 3D cage |
| `docs/` | [Sources](docs/SOURCES.md) and [data format](docs/DATA.md) |

## Limits and next steps

- No measurement from a real cage yet. The simulator is tuned to the range of oxygen drops measured by Makridis et al. (2017), which is not a validation.
- The alarm thresholds are our own choices and need checking with fish farmers.
- Next: measure flow loss on real nets, record field data, then compare the rule and the tree again.

## Credits

Made by team AquaNexus. Embedded system (ESP32), data and AI model: [Khadija](https://github.com/Khadijah-11). The equations and values come from the papers listed in [docs/SOURCES.md](docs/SOURCES.md).

## License

All rights reserved. You are welcome to read the code, but please ask before using it: the project is still in development. See [LICENSE](LICENSE).
