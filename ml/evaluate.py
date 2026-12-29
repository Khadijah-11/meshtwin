"""Check what the features and the tree are worth.

1. Tree against a hand-written rule, on five different train/test splits.
2. The same tree with fewer inputs.
3. The trained tree with a wrong calibration, noisier sensors and a different cage.

Usage: python ml/evaluate.py   (run generate_dataset.py first)
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

import generate_dataset as sim
from features import FEATURES, add_features, to_matrix
from train_model import new_tree, split_by_episode

OUTPUT = Path(__file__).resolve().parent / "evaluation.txt"
RAW_SENSORS = ["v_out", "v_in", "do_in", "temp", "sal", "ph"]
lines = []


def log(text=""):
    print(text, flush=True)
    lines.append(text)


def rule(df):
    """The label thresholds applied directly to the features. Later lines win."""
    state = sim.STATES.index
    answer = np.full(len(df), state("NORMAL"))
    answer[(df.temp < sim.TEMP_LOW) | (df.temp > sim.TEMP_HIGH)] = state("THERMAL_STRESS")
    answer[df.loss_ema >= sim.FOULING_WARN_LOSS] = state("FOULING_WARN")
    answer[df.loss_ema >= sim.FOULING_CRIT_LOSS] = state("FOULING_CRIT")
    answer[df.sat_pct < sim.LOW_DO_SAT] = state("LOW_DO")
    answer[df.v_out > sim.STRONG_CURRENT] = state("STRONG_CURRENT")
    answer[df.sat_pct < sim.HYPOXIA_SAT] = state("HYPOXIA")
    answer[(df.flow_mismatch > 0) | (df.range_fault > 0) | (df.do_in <= 0.05)] = state("SENSOR_FAULT")
    return answer


def scores(df, answer):
    truth = df.label.map(sim.STATES.index)
    return accuracy_score(truth, answer), f1_score(truth, answer, average="macro",
                                                   labels=range(len(sim.STATES)), zero_division=0)


def compare(name, df, model):
    tree, hand = scores(df, model.predict(to_matrix(df))), scores(df, rule(df))
    log(f"{name:32s} tree {tree[0]:.3f} / {tree[1]:.3f}   rule {hand[0]:.3f} / {hand[1]:.3f}")
    return tree, hand


def fit(df, columns=FEATURES):
    return new_tree().fit(to_matrix(df, columns), df.label.map(sim.STATES.index))


def more_noise(df, factor, rng):
    """Raise the sensor noise to `factor` times the training noise."""
    df = df.copy()
    extra = np.sqrt(factor**2 - 1)
    for col in ("v_out", "v_in"):
        noisy = df[col] * (1 + rng.normal(0, 0.03 * extra, len(df))) + rng.normal(0, 0.01 * extra, len(df))
        df[col] = noisy.clip(lower=0).where(df[col] > 0, 0.0)
    for col, sigma in (("do_in", 0.1), ("temp", 0.1), ("sal", 0.15), ("ph", 0.02)):
        df[col] += rng.normal(0, sigma * extra, len(df))
    return df


def simulate_with(episodes=60, seed=777, **settings):
    """New episodes with some simulator constants changed."""
    saved = {name: getattr(sim, name) for name in settings}
    try:
        for name, value in settings.items():
            setattr(sim, name, value)
        return add_features(sim.simulate(episodes, seed))
    finally:
        for name, value in saved.items():
            setattr(sim, name, value)


def main():
    raw = pd.read_csv(sim.DATASET)
    df = add_features(raw)

    log("Scores are accuracy / macro F1 on held-out simulated episodes.")
    log("\n1. Tree against the hand-written rule")
    results = []
    for seed in range(5):
        train, test = split_by_episode(df, seed)
        model = fit(df.iloc[train])
        results.append(compare(f"split {seed}", df.iloc[test], model))
        if seed == 0:
            train0, test0, model0 = train, test, model
    (tree_acc, tree_f1), (rule_acc, rule_f1) = np.mean(results, axis=0)
    log(f"{'mean':32s} tree {tree_acc:.3f} / {tree_f1:.3f}   rule {rule_acc:.3f} / {rule_f1:.3f}")

    log("\n2. Tree with fewer inputs (split 0)")
    subsets = {
        "6 raw sensors only": RAW_SENSORS,
        "all 10 inputs": FEATURES,
        "without salinity and pH": [f for f in FEATURES if f not in ("sal", "ph")],
        "without smoothed flow loss": [f for f in FEATURES if f != "loss_ema"],
        "without O2 saturation": [f for f in FEATURES if f != "sat_pct"],
        "without the two fault flags": [f for f in FEATURES if f not in ("flow_mismatch", "range_fault")],
    }
    for name, columns in subsets.items():
        model = fit(df.iloc[train0], columns)
        acc, f1 = scores(df.iloc[test0], model.predict(to_matrix(df.iloc[test0], columns)))
        log(f"{name:32s} tree {acc:.3f} / {f1:.3f}")

    log("\n3. Trained tree when the world does not match the training data")
    held_out = raw.iloc[test0]
    for error in (-0.10, -0.05, 0.05, 0.10):
        shifted = held_out.assign(r0_clean=held_out.r0_clean * (1 + error))
        compare(f"clean-net calibration {error:+.0%}", add_features(shifted), model0)
    rng = np.random.default_rng(1)
    for factor in (2, 3):
        compare(f"sensor noise x{factor}", add_features(more_noise(held_out, factor, rng)), model0)
    compare("new episodes, same settings", simulate_with(), model0)
    compare("half the water renewal", simulate_with(EXCHANGE_EFFICIENCY=0.10), model0)
    compare("denser nets", simulate_with(CLEAN_SOLIDITY=(0.35, 0.50)), model0)

    OUTPUT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
