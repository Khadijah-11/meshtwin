// Runs the firmware logic on a PC. Reads sensor rows on stdin, prints one line per row:
// the tree's answer, then the answer after the stability rule.
#include <cstdio>

#include "cage_logic.h"
#include "cage_model.h"
#include "golden_vectors.h"

int main() {
  int golden = 0;
  for (int i = 0; i < N_GOLDEN; i++) {
    float conf;
    if (predict_state(GOLDEN[i].x, &conf) == GOLDEN[i].expected) golden++;
  }
  printf("%d %d\n", golden, N_GOLDEN);

  CageState cage;
  int run, last = -1;
  float r0, v_out, v_in, do_in, temp, sal, ph;
  while (scanf("%d,%f,%f,%f,%f,%f,%f,%f", &run, &r0, &v_out, &v_in, &do_in, &temp, &sal, &ph) == 8) {
    if (run != last) {
      cage = CageState();
      cage.r0 = r0;
      last = run;
    }
    float x[10], conf;
    make_features(cage, v_out, v_in, do_in, temp, sal, ph, x);
    int raw = predict_state(x, &conf);
    printf("%d %d\n", raw, stabilize(cage, raw));
  }
}
