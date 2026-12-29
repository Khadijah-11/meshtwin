"""Simulate a sea bass cage off Agadir and record it with noisy virtual sensors.

Each episode is four days at one sample every 10 minutes. The label of a sample is
computed from the true physical state, never from the sensor readings.

Tags such as [L91] point to docs/SOURCES.md. ASSUMPTION marks values we chose ourselves.

Usage: python ml/generate_dataset.py [episodes] [seed]
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATASET = Path(__file__).resolve().parent.parent / "data" / "cage_dataset.csv"

# Cage geometry (ASSUMPTION: a typical Mediterranean gravity cage)
CAGE_DIAMETER = 20.0  # m
CAGE_DEPTH = 8.0  # m
CAGE_VOLUME = math.pi * (CAGE_DIAMETER / 2) ** 2 * CAGE_DEPTH  # m3
FRONT_AREA = CAGE_DIAMETER * CAGE_DEPTH  # m2, side facing the current

# Share of the incoming flow that really renews the cage water.
# ASSUMPTION, tuned so the oxygen drop falls in the 10-50 % range of [M17].
EXCHANGE_EFFICIENCY = 0.20
MIN_MIXING_SPEED = 0.012  # m/s, mixing left at slack water (ASSUMPTION)
SAMPLE_MINUTES = 10

# Agadir sea temperature per month: mean, min, max in C [SST]
SEA_TEMPERATURE = {
    1: (17.2, 14.7, 19.6), 2: (16.6, 14.5, 19.4), 3: (16.9, 15.0, 19.1),
    4: (17.5, 14.9, 20.9), 5: (18.0, 15.1, 21.0), 6: (19.0, 16.4, 22.6),
    7: (19.8, 17.4, 22.8), 8: (20.3, 18.4, 24.2), 9: (20.5, 18.9, 23.4),
    10: (20.1, 17.2, 22.8), 11: (18.7, 15.7, 22.2), 12: (17.8, 15.1, 20.1),
}
SALINITY_RANGE = (35.8, 36.5)  # psu, near Cape Ghir [J25]
PH_NORMAL = (8.00, 8.10)  # [J25]
PH_UPWELLING = (7.85, 7.95)  # [J25]

# European sea bass: standard metabolic rate in mg O2/kg/h by temperature [C99]
METABOLISM_TEMP = np.array([10, 15, 20, 25])
METABOLISM_RATE = np.array([36, 65, 89, 91])
ROUTINE_FACTOR = 1.8  # routine vs standard metabolism (ASSUMPTION, see [C99])
MEAL_FACTOR = 1.47  # +47 % oxygen uptake after a meal [JP09]
MEAL_HOURS = [(8, 10), (15, 17)]  # ASSUMPTION
DENSITY_RANGE = (5.0, 25.0)  # kg/m3 [M17] [W25a]

# Net solidity = share of the net area that is solid
CLEAN_SOLIDITY = (0.13, 0.35)  # [N20]
MAX_SOLIDITY = 0.80  # heavily fouled net [L25]
MAX_DRAG = 1.55  # drag coefficient levels off [L25]

# Label thresholds
LOW_DO_SAT = 70.0  # % saturation [M17]
HYPOXIA_SAT = 45.0  # % saturation [JP09] [N25]
FOULING_WARN_LOSS = 0.20  # flow lost compared with the clean net (ASSUMPTION)
FOULING_CRIT_LOSS = 0.45  # ASSUMPTION
STRONG_CURRENT = 0.50  # m/s (ASSUMPTION, see [W25b])
TEMP_LOW, TEMP_HIGH = 14.0, 26.0  # C (ASSUMPTION, see [SZ22] [C99])

STATES = ["NORMAL", "FOULING_WARN", "FOULING_CRIT", "LOW_DO", "HYPOXIA",
          "STRONG_CURRENT", "THERMAL_STRESS", "SENSOR_FAULT"]


def drag_coefficient(solidity):
    """Drag of a net panel facing the flow, Loland (1991) [L91]."""
    cd = 0.04 + (-0.04 + 0.33 * solidity + 6.54 * solidity**2 - 4.88 * solidity**3)
    return np.minimum(cd, MAX_DRAG)


def flow_ratio(solidity):
    """Speed behind the net divided by speed in front of it [L91]."""
    return np.clip(1.0 - 0.46 * drag_coefficient(solidity), 0.25, 1.0)


def oxygen_saturation(temp, sal):
    """Dissolved oxygen at 100 % saturation in mg/L, Garcia & Gordon (1992) [GG92]."""
    ts = np.log((298.15 - temp) / (273.15 + temp))
    a = [2.00907, 3.22014, 4.05010, 4.94457, -0.256847, 3.88767]
    b = [-6.24523e-3, -7.37614e-3, -1.03410e-2, -8.17083e-3]
    ln_c = (a[0] + a[1]*ts + a[2]*ts**2 + a[3]*ts**3 + a[4]*ts**4 + a[5]*ts**5
            + sal * (b[0] + b[1]*ts + b[2]*ts**2 + b[3]*ts**3) - 4.88682e-7 * sal**2)
    return np.exp(ln_c) * 1.42905  # ml/L to mg/L


def oxygen_uptake(temp, fed):
    """Oxygen used by the fish in mg/kg/h. np.interp keeps the 25 C value above 25 C."""
    rate = np.interp(temp, METABOLISM_TEMP, METABOLISM_RATE) * ROUTINE_FACTOR
    return rate * (MEAL_FACTOR if fed else 1.0)


def true_state(fault, sat, loss, v_out, temp):
    """Label of one sample. The most urgent problem wins."""
    if fault:
        return "SENSOR_FAULT"
    if sat < HYPOXIA_SAT:
        return "HYPOXIA"
    if v_out > STRONG_CURRENT:
        return "STRONG_CURRENT"
    if sat < LOW_DO_SAT:
        return "LOW_DO"
    if loss >= FOULING_CRIT_LOSS:
        return "FOULING_CRIT"
    if loss >= FOULING_WARN_LOSS:
        return "FOULING_WARN"
    if temp < TEMP_LOW or temp > TEMP_HIGH:
        return "THERMAL_STRESS"
    return "NORMAL"


def random_window(rng, n, min_len, max_len):
    length = int(rng.integers(min_len, max_len))
    start = int(rng.integers(0, n - length))
    return start, start + length


def simulate_fouling(rng, n):
    """Fouling level from 0 to 1. It grows with time and may be cleaned once."""
    start = rng.choice([0.0, 0.0, rng.uniform(0, 0.4), rng.uniform(0.3, 0.9)])
    growth = rng.choice([0.0, rng.uniform(0.0, 0.004)])
    fouling = np.clip(start + growth * np.arange(n), 0, 1)
    if start > 0.5 and rng.random() < 0.4:
        cleaning = rng.integers(n // 3, n)
        fouling[cleaning:] = 0.05
    return fouling


def add_events(rng, v, temp, sat_out, ph, sal):
    """Add storms, slack water, upwelling and heatwaves in place. Returns their names."""
    n = len(v)
    events = []
    if rng.random() < 0.30:
        s, e = random_window(rng, n, 18, 72)
        v[s:e] += rng.uniform(0.35, 0.8) * np.hanning(e - s)
        events.append("storm")
    if rng.random() < 0.30:
        s, e = random_window(rng, n, 36, 144)
        v[s:e] *= rng.uniform(0.05, 0.3)
        events.append("slack")
    if rng.random() < 0.25:  # cold, low-oxygen, low-pH water [J25]
        s, e = random_window(rng, n, 72, 288)
        shape = np.hanning(e - s)
        temp[s:e] -= rng.uniform(1.5, 3.5) * shape
        sat_out[s:e] -= rng.uniform(0.10, 0.25) * shape
        ph[s:e] -= (ph[s:e] - rng.uniform(*PH_UPWELLING)) * shape
        sal[s:e] -= 0.3 * shape
        events.append("upwelling")
    if rng.random() < 0.20:
        s, e = random_window(rng, n, 72, 288)
        temp[s:e] += rng.uniform(3, 7) * np.hanning(e - s)
        events.append("heatwave")
    return events


def simulate_oxygen(hour, v_in, temp, do_out, density):
    """Oxygen in the cage, treated as one well-mixed volume.

    dC/dt = (C_out - C) / tau - consumption, solved exactly over each time step.
    """
    dt = SAMPLE_MINUTES * 60.0
    do_in = np.empty(len(hour))
    previous = do_out[0] - 0.3
    for k in range(len(hour)):
        fed = any(start <= hour[k] < end for start, end in MEAL_HOURS)
        renewal = EXCHANGE_EFFICIENCY * max(v_in[k], MIN_MIXING_SPEED) * FRONT_AREA  # m3/s
        tau = CAGE_VOLUME / renewal
        consumption = density * oxygen_uptake(temp[k], fed) / 3.6e6  # mg/L/s
        consumption *= np.clip(previous / 2.0, 0.2, 1.0)  # fish use less when O2 runs out (ASSUMPTION)
        equilibrium = do_out[k] - consumption * tau
        previous = equilibrium + (previous - equilibrium) * math.exp(-dt / tau)
        do_in[k] = previous
    return np.clip(do_in, 0.3, None)


def read_current_meter(rng, speed):
    """3 % + 0.01 m/s noise. The turbine stalls below 0.02 m/s (ASSUMPTION)."""
    n = len(speed)
    reading = speed * (1 + rng.normal(0, 0.03, n)) + rng.normal(0, 0.01, n)
    reading[speed < 0.02] = 0.0
    return np.clip(reading, 0, None)


def inject_fault(rng, sensors, v_in):
    """Break one sensor for a while. Returns the fault mask and the fault name."""
    n = len(v_in)
    s, e = random_window(rng, n, 12, 72)
    kind = str(rng.choice(["vin_dead", "vout_dead", "do_stuck", "ph_drift", "do_spike"]))
    fault = np.zeros(n, bool)
    fault[s:e] = True
    if kind in ("vin_dead", "vout_dead"):
        sensors["v_in" if kind == "vin_dead" else "v_out"][s:e] = 0.0
        fault[s:e] = v_in[s:e] > 0.08  # a zero is only wrong when water is moving
    elif kind == "do_stuck":
        sensors["do_in"][s:e] = rng.choice([0.0, 20.0])
    elif kind == "ph_drift":
        sensors["ph"][s:e] = rng.uniform(5.0, 6.0) if rng.random() < 0.5 else rng.uniform(9.5, 10.5)
    elif kind == "do_spike":
        sensors["do_in"][s:e] = rng.uniform(15, 20, e - s)
    return fault, kind


def simulate_episode(rng, episode_id, days=4):
    n = days * 24 * 60 // SAMPLE_MINUTES
    t = np.arange(n) * SAMPLE_MINUTES / 60.0  # hours
    month = int(rng.integers(1, 13))
    temp_mean, temp_min, temp_max = SEA_TEMPERATURE[month]
    clean_solidity = rng.uniform(*CLEAN_SOLIDITY)
    density = rng.uniform(*DENSITY_RANGE)
    sal_start = rng.uniform(*SALINITY_RANGE)

    # Sea conditions: M2 tide (12.42 h) plus a residual current [M17], daily temperature cycle
    tide, residual = rng.uniform(0.04, 0.25), rng.uniform(0.0, 0.08)
    phase = rng.uniform(0, 2 * np.pi)
    v_out = np.abs(residual + tide * np.sin(2*np.pi*t/12.42 + phase)) + np.abs(rng.normal(0, 0.015, n))
    temp = temp_mean + 0.4 * np.sin(2*np.pi*(t - 15)/24) + np.cumsum(rng.normal(0, 0.03, n))
    temp = np.clip(temp, temp_min, temp_max)
    sat_out = rng.uniform(0.92, 1.0) + 0.03 * np.sin(2*np.pi*(t - 14)/24)
    ph_out = np.full(n, rng.uniform(*PH_NORMAL))
    sal = sal_start + np.cumsum(rng.normal(0, 0.003, n))
    fouling = simulate_fouling(rng, n)
    events = add_events(rng, v_out, temp, sat_out, ph_out, sal)
    v_out = np.clip(v_out, 0.0, 1.2)

    # Net: fouling makes it more solid, so less water gets through [G15]
    solidity = clean_solidity + fouling * (MAX_SOLIDITY - clean_solidity)
    r_clean = flow_ratio(clean_solidity)
    r = flow_ratio(solidity)
    loss = 1 - r / r_clean
    v_in = r * v_out

    do_out = sat_out * oxygen_saturation(temp, sal)
    do_in = simulate_oxygen(t % 24, v_in, temp, do_out, density)
    sat_in = 100 * do_in / oxygen_saturation(temp, sal)
    # Fish breathe out CO2, which lowers the pH (ASSUMPTION: 0.06 per mg/L of O2 used)
    ph_in = ph_out - 0.06 * np.clip(do_out - do_in, 0, None)

    sensors = {
        "v_out": read_current_meter(rng, v_out),
        "v_in": read_current_meter(rng, v_in),
        "do_in": do_in + rng.normal(0, 0.1, n),
        "temp": temp + rng.normal(0, 0.1, n),
        "sal": sal + rng.normal(0, 0.15, n),
        "ph": ph_in + rng.normal(0, 0.02, n),
    }
    fault = np.zeros(n, bool)
    if rng.random() < 0.25:
        fault, kind = inject_fault(rng, sensors, v_in)
        events.append("fault:" + kind)

    labels = [true_state(fault[k], sat_in[k], loss[k], v_out[k], temp[k]) for k in range(n)]
    return pd.DataFrame({
        "episode": episode_id, "t_h": t, "month": month,
        "v_out": sensors["v_out"].round(3), "v_in": sensors["v_in"].round(3),
        "do_in": sensors["do_in"].round(2), "temp": sensors["temp"].round(2),
        "sal": sensors["sal"].round(2), "ph": sensors["ph"].round(3),
        "r0_clean": round(float(r_clean), 4),
        "true_v_out": v_out.round(3), "true_fouling": fouling.round(3),
        "true_sn_eff": solidity.round(3), "true_loss": loss.round(3),
        "true_do_out": do_out.round(2), "true_do_in": do_in.round(2),
        "true_sat_in": sat_in.round(1), "density_kg_m3": round(density, 1),
        "events": "|".join(events) or "none", "label": labels,
    })


def simulate(episodes, seed):
    rng = np.random.default_rng(seed)
    return pd.concat([simulate_episode(rng, i) for i in range(episodes)], ignore_index=True)


def main():
    episodes = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
    df = simulate(episodes, seed)
    df.to_csv(DATASET, index=False)
    print(f"{len(df)} rows from {episodes} episodes written to {DATASET}")
    print(df.label.value_counts().to_string())

    drop = 100 * (1 - df.true_do_in / df.true_do_out)
    bands = pd.cut(df.true_v_out, [0, 0.05, 0.1, 0.2, 0.3, 1.2])
    print("\nMean oxygen drop in the cage by current speed (%):")
    print(drop.groupby(bands, observed=True).mean().round(1).to_string())


if __name__ == "__main__":
    main()
