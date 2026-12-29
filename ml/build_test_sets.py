"""Cut short recordings from the held-out episodes, to replay to the ESP32.

data/esp_test_set.csv    five 12 h recordings per state
data/esp_demo_short.csv  one 10 h recording per state

Usage: python ml/build_test_sets.py   (run train_model.py first)
"""
import json

import numpy as np
import pandas as pd

from features import add_features, stabilise, to_matrix
from generate_dataset import DATASET, STATES
from train_model import MODEL_JSON, predict_json, split_by_episode

COLUMNS = ["run", "episode", "step", "t_h", "month", "r0_clean",
           "v_out", "v_in", "do_in", "temp", "sal", "ph",
           "true_state", "python_prediction", "python_shown",
           "true_fouling", "true_sn_eff", "true_loss", "true_v_out", "true_do_out", "true_sat_in",
           "density_kg_m3", "events"]


def cut_recordings(test, model, per_state, length, seed):
    rng = np.random.default_rng(seed)
    parts = []
    for state in STATES:
        hits = test[test.label == state]
        episodes = hits.episode.unique().copy()
        rng.shuffle(episodes)
        for episode in episodes[:per_state]:
            steps = hits[hits.episode == episode].step.values
            start = max(0, int(steps[len(steps) // 2]) - length // 2)
            rows = test[(test.episode == episode) & test.step.between(start, start + length - 1)]
            parts.append(rows.assign(run=len(parts)))
    out = pd.concat(parts, ignore_index=True).rename(columns={"label": "true_state"})

    # The chip starts every recording with an empty memory, so compute features per run
    features = add_features(out.assign(episode=out.run))
    answers = predict_json(model, to_matrix(features))
    shown = stabilise(out.run, answers, features.loss_ema)
    out["python_prediction"] = [STATES[i] for i in answers]
    out["python_shown"] = [STATES[i] for i in shown]
    return out[COLUMNS]


def main():
    df = pd.read_csv(DATASET)
    df["step"] = df.groupby("episode").cumcount()
    _, test = split_by_episode(df)
    model = json.loads(MODEL_JSON.read_text())
    for name, per_state, length, seed in (("esp_test_set.csv", 5, 72, 1), ("esp_demo_short.csv", 1, 60, 7)):
        out = cut_recordings(df.iloc[test], model, per_state, length, seed)
        out.to_csv(DATASET.parent / name, index=False)
        raw = (out.python_prediction == out.true_state).mean()
        shown = (out.python_shown == out.true_state).mean()
        print(f"{name}: {len(out)} rows, tree {raw:.3f}, after the stability rule {shown:.3f}")


if __name__ == "__main__":
    main()
