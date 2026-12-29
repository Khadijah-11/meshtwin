"""Replay a recording to the ESP32 and score its answers.

python tools/replay_to_esp.py COM3 data/esp_test_set.csv
python tools/replay_to_esp.py /dev/ttyUSB0 data/esp_demo_short.csv --rate 4

Close the Arduino Serial Monitor first: only one program can use the port.
"""
import argparse
import json
import time

import pandas as pd
import serial


class Esp32:
    def __init__(self, port):
        self.serial = serial.serial_for_url(port, baudrate=115200, timeout=2)
        time.sleep(2)  # the board restarts when the port opens
        self.serial.reset_input_buffer()

    def ask(self, message, accept):
        """Send one line and return the first JSON reply that `accept` agrees with."""
        self.serial.write((message + "\n").encode())
        for _ in range(20):
            try:
                reply = json.loads(self.serial.readline().decode(errors="ignore"))
            except ValueError:
                continue  # boot messages and empty lines
            if accept(reply):
                return reply
        return None


def replay(esp, df, rate):
    answers = []
    run = None
    for i, row in enumerate(df.itertuples()):
        if row.run != run:  # new recording: calibrate and clear the memory
            run = row.run
            esp.ask(f"R0,{row.r0_clean:.4f}", lambda m: "hello" in m)
            esp.ask("RESET", lambda m: "hello" in m)
        sample = (f"S,{i},{row.v_out:.3f},{row.v_in:.3f},{row.do_in:.2f},"
                  f"{row.temp:.2f},{row.sal:.2f},{row.ph:.3f}")
        reply = esp.ask(sample, lambda m: m.get("seq") == i) or {}
        answers.append({"esp_state": reply.get("state", "NO_ANSWER"), "esp_us": reply.get("us")})
        if rate:
            print(f"{i:5d}  true {row.true_state:15s} esp {answers[-1]['esp_state']}")
            time.sleep(1 / rate)
    return df.join(pd.DataFrame(answers, index=df.index))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("port")
    parser.add_argument("csv")
    parser.add_argument("--rate", type=float, default=0, help="rows per second, 0 = as fast as possible")
    parser.add_argument("--out", default="esp_results.csv")
    args = parser.parse_args()

    esp = Esp32(args.port)
    test = esp.ask("TEST", lambda m: "test" in m)
    if test is None:
        raise SystemExit("The ESP32 did not answer. Check the port and the sketch.")
    print(f"Self-test on the chip: {test['pass']}/{test['total']}")

    out = replay(esp, pd.read_csv(args.csv), args.rate)
    out.to_csv(args.out, index=False)
    print(f"Correct against the true state: {(out.esp_state == out.true_state).mean():.3f}")
    print(f"Same answer as Python: {(out.esp_state == out.python_shown).sum()}/{len(out)}")
    print(f"Mean time on the chip: {out.esp_us.mean():.0f} us\n")
    print(pd.crosstab(out.true_state, out.esp_state).to_string())


if __name__ == "__main__":
    main()
