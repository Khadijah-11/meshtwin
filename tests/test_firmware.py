"""The C code for the ESP32 must give the same answers as the Python code."""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from features import add_features, stabilise, to_matrix
from train_model import DASHBOARD_MODEL, FIRMWARE, MODEL_JSON, predict_json

ROOT = Path(__file__).resolve().parent.parent
SENSORS = ["run", "r0_clean", "v_out", "v_in", "do_in", "temp", "sal", "ph"]


@pytest.fixture(scope="module")
def host_output(tmp_path_factory):
    if shutil.which("g++") is None:
        pytest.skip("g++ is not installed")
    binary = tmp_path_factory.mktemp("build") / "host_test"
    subprocess.run(["g++", "-O2", "-I", FIRMWARE, ROOT / "tests" / "host_test.cpp", "-o", binary], check=True)
    df = pd.read_csv(ROOT / "data" / "esp_test_set.csv")
    rows = df[SENSORS].to_csv(index=False, header=False)
    out = subprocess.run([binary], input=rows, capture_output=True, text=True, check=True).stdout
    return df, [tuple(map(int, line.split())) for line in out.splitlines()]


def test_golden_vectors(host_output):
    passed, total = host_output[1][0]
    assert passed == total == 40


def test_same_answers_as_python(host_output):
    df, lines = host_output
    features = add_features(df.assign(episode=df.run))
    raw = predict_json(json.loads(MODEL_JSON.read_text()), to_matrix(features))
    shown = stabilise(df.run, raw, features.loss_ema)
    assert lines[1:] == list(zip(raw, shown))


def test_dashboard_uses_the_same_model():
    text = DASHBOARD_MODEL.read_text().split("const MODEL = ")[1].rstrip().rstrip(";")
    assert json.loads(text) == json.loads(MODEL_JSON.read_text())
