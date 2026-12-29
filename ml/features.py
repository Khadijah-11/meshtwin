"""Turn the six sensor readings into model inputs.

firmware/MeshTwin_Cage_ESP32/cage_logic.h and dashboard/index.html repeat this maths, so
change all three together. tests/ checks the firmware version against this one.
"""
import numpy as np
import pandas as pd

from generate_dataset import STATES, oxygen_saturation

FEATURES = ["v_out", "v_in", "loss_ema", "do_in", "sat_pct", "temp", "sal", "ph",
            "flow_mismatch", "range_fault"]

SMOOTHING = 0.3  # weight of the newest flow-loss value
MIN_SPEED = 0.05  # m/s, below this V_in / V_out is mostly noise
CONFIRMATIONS = 3  # equal answers needed to move between NORMAL, WARN and CRIT
CRIT_HOLD, WARN_HOLD = 0.38, 0.15  # flow loss needed to keep an alarm on


def smoothed_loss(v_out, v_in, r_clean):
    """Flow lost to fouling, smoothed. Holds the last value when the water is too slow."""
    loss = 0.0
    out = np.empty(len(v_out))
    for i, (vo, vi, r0) in enumerate(zip(v_out, v_in, r_clean)):
        if vo >= MIN_SPEED and vi > 0.0:
            now = min(max(1.0 - (vi / vo) / r0, -0.5), 1.0)
            loss = (1 - SMOOTHING) * loss + SMOOTHING * now
        out[i] = loss
    return out


def add_features(df):
    """Return a copy of df with the engineered columns. Each episode starts with no memory."""
    df = df.copy()
    df["loss_ema"] = pd.concat([
        pd.Series(smoothed_loss(g.v_out, g.v_in, g.r0_clean), index=g.index)
        for _, g in df.groupby("episode", sort=False)
    ])
    # % saturation is comparable between cold and warm water, mg/L is not
    df["sat_pct"] = 100 * df.do_in / oxygen_saturation(df.temp.clip(-2, 40), df.sal.clip(0, 45))
    # one current meter reads zero while the other sees water moving
    df["flow_mismatch"] = (((df.v_out >= 0.08) & (df.v_in == 0))
                           | ((df.v_in >= 0.08) & (df.v_out == 0))).astype(float)
    # values that cannot happen in the sea
    df["range_fault"] = ((df.ph < 6.5) | (df.ph > 9.5) | (df.do_in > 16)
                         | (df.temp < 0) | (df.temp > 40)
                         | (df.sal < 20) | (df.sal > 45)).astype(float)
    return df


def to_matrix(df, columns=FEATURES):
    return df[list(columns)].values.astype(np.float32)


def stabilise(runs, answers, losses):
    """Stop the alarm flickering around a threshold. Same rule as stabilize() in cage_logic.h.

    A fouling alarm stays on until the loss is clearly lower, and moving between NORMAL, WARN
    and CRIT takes three equal answers in a row. Other states show at once.
    """
    normal, warn, crit = (STATES.index(s) for s in ("NORMAL", "FOULING_WARN", "FOULING_CRIT"))
    result = []
    current_run = None
    for run, answer, loss in zip(runs, answers, np.asarray(losses, np.float32)):
        if run != current_run:
            shown, candidate, count, current_run = normal, None, 0, run
        if shown == crit and answer in (normal, warn) and loss >= np.float32(CRIT_HOLD):
            answer = crit
        if shown == warn and answer == normal and loss >= np.float32(WARN_HOLD):
            answer = warn
        if answer == shown:
            candidate, count = None, 0
        else:
            count = count + 1 if answer == candidate else 1
            candidate = answer
            needed = CONFIRMATIONS if answer <= crit and shown <= crit else 1
            if count >= needed:
                shown, candidate, count = answer, None, 0
        result.append(shown)
    return result
