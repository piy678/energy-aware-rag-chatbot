"""Simulated carbon signal provider (the course requires a simulated signal).

Rewrites carbon_signal.json every few seconds with the current time, so the signal never counts
as stale (older than 300 s). Values are gCO2e/kWh per region.

Usage:
    python scripts/simulate_signal.py --eu 180 --us 420
To change the values during a demo: press Ctrl+C and start it again with new numbers.
"""
import argparse
import json
import os
import time

parser = argparse.ArgumentParser()
parser.add_argument("--eu", type=float, default=180)
parser.add_argument("--us", type=float, default=420)
parser.add_argument("--file", default="carbon_signal.json")
parser.add_argument("--every", type=float, default=10, help="seconds between writes")
args = parser.parse_args()

print(f"Writing {args.file}: EU={args.eu}, US={args.us} gCO2e/kWh. Press Ctrl+C to stop.", flush=True)
while True:
    data = {"timestamp": time.time(), "regions": {"EU": args.eu, "US": args.us}}
    temporary = args.file + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.replace(temporary, args.file)
    except PermissionError:
        # Windows: another process (the QA service or a second simulator) has the file open right now.
        print("file busy, trying again in 1 s", flush=True)
        time.sleep(1)
        continue
    time.sleep(args.every)