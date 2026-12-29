import numpy as np
import pandas as pd

import generate_dataset as sim
from features import add_features


def test_same_seed_gives_same_data():
    pd.testing.assert_frame_equal(sim.simulate(2, seed=3), sim.simulate(2, seed=3))


def test_oxygen_saturation_matches_published_check_value():
    # Garcia & Gordon (1992): 6.315 ml/L at 10 C and salinity 35
    assert abs(sim.oxygen_saturation(10.0, 35.0) / 1.42905 - 6.315) < 0.005


def test_fouled_net_lets_less_water_through():
    ratio = sim.flow_ratio(np.linspace(0.13, 0.80, 20))
    assert np.all(np.diff(ratio) <= 0)


def test_most_urgent_problem_wins():
    assert sim.true_state(True, 30, 0.6, 0.7, 30) == "SENSOR_FAULT"
    assert sim.true_state(False, 30, 0.6, 0.7, 30) == "HYPOXIA"
    assert sim.true_state(False, 90, 0.6, 0.1, 30) == "FOULING_CRIT"
    assert sim.true_state(False, 90, 0.0, 0.1, 20) == "NORMAL"


def test_dead_flow_sensor_does_not_change_the_loss_estimate():
    df = pd.DataFrame({
        "episode": 0, "v_out": [0.2] * 6, "v_in": [0.1, 0.1, 0.1, 0.0, 0.0, 0.0],
        "do_in": 7.0, "temp": 18.0, "sal": 36.0, "ph": 8.0, "r0_clean": 0.8,
    })
    out = add_features(df)
    assert out.loss_ema.iloc[2] == out.loss_ema.iloc[5]
    assert list(out.flow_mismatch) == [0, 0, 0, 1, 1, 1]
