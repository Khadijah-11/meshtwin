// Features and stability rule. Same maths as ml/features.py.
#pragma once
#include <math.h>

struct CageState {
  float r0 = 0.845f;       // clean-net flow ratio (V_in/V_out), set by calibration
  float loss_ema = 0.0f;   // held + smoothed flow-loss estimate
  int shown = 0;           // state shown to the farmer (after the stability rule)
  int cand = -1, cnt = 0;  // candidate new state and how many times in a row it was seen
};

// Stability rule: stops the alarm flickering around a threshold.
// A fouled net does not clean itself, so CRITICAL holds while the loss is >= 38 % (it starts
// at 45 %) and WARNING while it is >= 15 % (it starts at 20 %). Moving between NORMAL, WARN
// and CRIT takes 3 equal answers in a row. Every other state shows at once.
static const int CONFIRM_N = 3;
static const float CRIT_HOLD = 0.38f, WARN_HOLD = 0.15f;
static int stabilize(CageState& s, int raw) {
  if (s.shown == 2 && (raw == 1 || raw == 0) && s.loss_ema >= CRIT_HOLD) raw = 2;
  if (s.shown == 1 && raw == 0 && s.loss_ema >= WARN_HOLD) raw = 1;
  if (raw == s.shown) {
    s.cand = -1;
    s.cnt = 0;
    return raw;
  }
  int need = (raw <= 2 && s.shown <= 2) ? CONFIRM_N : 1;
  if (raw == s.cand)
    s.cnt++;
  else {
    s.cand = raw;
    s.cnt = 1;
  }
  if (s.cnt >= need) {
    s.shown = raw;
    s.cand = -1;
    s.cnt = 0;
  }
  return s.shown;
}
static void reset_memory(CageState& s) {
  s.loss_ema = 0.0f;
  s.shown = 0;
  s.cand = -1;
  s.cnt = 0;
}

static const float EMA_A = 0.3f;
static const float V_MIN_VALID = 0.05f;

// O2 solubility in seawater, mg/L  (Garcia & Gordon 1992, combined fit)
static float do_sat_mgL(float T, float S) {
  if (T < -2) T = -2;
  if (T > 40) T = 40;
  if (S < 0) S = 0;
  if (S > 45) S = 45;
  double Ts = log((298.15 - T) / (273.15 + T));
  double lnC = 2.00907 + 3.22014 * Ts + 4.05010 * Ts * Ts + 4.94457 * Ts * Ts * Ts - 0.256847 * pow(Ts, 4) +
               3.88767 * pow(Ts, 5) +
               S * (-6.24523e-3 - 7.37614e-3 * Ts - 1.03410e-2 * Ts * Ts - 8.17083e-3 * Ts * Ts * Ts) -
               4.88682e-7 * S * S;
  return (float)(exp(lnC) * 1.42905);
}

// raw sensors -> 10 model features (same order as FEATURES in ml/features.py)
static void make_features(CageState& st, float v_out, float v_in, float do_in, float temp, float sal,
                          float ph, float* x) {
  if (v_out >= V_MIN_VALID && v_in > 0.0f) {
    float loss_now = 1.0f - (v_in / v_out) / st.r0;
    if (loss_now < -0.5f) loss_now = -0.5f;
    if (loss_now > 1.0f) loss_now = 1.0f;
    st.loss_ema = (1.0f - EMA_A) * st.loss_ema + EMA_A * loss_now;
  }
  float sat = 100.0f * do_in / do_sat_mgL(temp, sal);
  float mismatch = ((v_out >= 0.08f && v_in == 0.0f) || (v_in >= 0.08f && v_out == 0.0f)) ? 1.0f : 0.0f;
  x[0] = v_out;
  x[1] = v_in;
  x[2] = st.loss_ema;
  x[3] = do_in;
  x[4] = sat;
  float rangeFault =
      (ph < 6.5f || ph > 9.5f || do_in > 16.0f || temp < 0.0f || temp > 40.0f || sal < 20.0f || sal > 45.0f)
          ? 1.0f
          : 0.0f;
  x[5] = temp;
  x[6] = sal;
  x[7] = ph;
  x[8] = mismatch;
  x[9] = rangeFault;
}
