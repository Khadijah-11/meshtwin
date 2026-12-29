# Data

One row is one sensor reading, every 10 minutes. `ml/generate_dataset.py` writes the full set (400 episodes of 4 days, 230,400 rows) to `data/cage_dataset.csv`. That file is not in the repo because it takes under a minute to rebuild.

| File | Rows | Content |
|---|---|---|
| `data/esp_demo_short.csv` | 480 | One recording per state, for a quick demo |
| `data/esp_test_set.csv` | 2,664 | 37 recordings from episodes the model never saw |

| Column | Meaning |
|---|---|
| `run` | One continuous recording. The ESP32 is calibrated and reset at each new run |
| `r0_clean` | V_in / V_out of the clean net |
| `v_out`, `v_in` | Current outside and inside the cage, m/s |
| `do_in` | Dissolved oxygen inside, mg/L |
| `temp`, `sal`, `ph` | Temperature (C), salinity (psu), pH |
| `true_state` | Label, computed from the true physics (`label` in the full set) |
| `python_prediction`, `python_shown` | Tree answer in Python, before and after the stability rule |
| `true_*`, `density_kg_m3`, `events` | Hidden truth, for checking only. Never given to the model |

Only the six sensor columns are sent to the ESP32.

`FOULING_WARN` starts at 20 % flow loss, `FOULING_CRIT` at 45 %. `LOW_DO` is below 70 % oxygen saturation, `HYPOXIA` below 45 %. `STRONG_CURRENT` is above 0.5 m/s, `THERMAL_STRESS` below 14 C or above 26 C. When several apply, the order is sensor fault, hypoxia, strong current, low oxygen, fouling, thermal stress.
