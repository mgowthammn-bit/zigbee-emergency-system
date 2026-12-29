#!/usr/bin/env python3
"""
Optional USB Serial -> Localhost HTTP bridge for physical ESP32 coordinators.
Requires: pip install pyserial
Usage:    python firmware/serial_bridge.py COM3 http://127.0.0.1:8000/api/telemetry
"""

import json
import sys
import urllib.request


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python firmware/serial_bridge.py <PORT> [API_URL] [BAUD]")
        sys.exit(1)

    port = sys.argv[1]
    api_url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000/api/telemetry"
    baud = int(sys.argv[3]) if len(sys.argv) > 3 else 115200

    try:
        import serial  # type: ignore
    except ImportError:
        print("pyserial is not installed. Run: pip install pyserial")
        sys.exit(1)

    print(f"Listening on {port} @ {baud} baud -> forwarding to {api_url}")
    with serial.Serial(port, baud, timeout=1) as ser:
        while True:
            raw = ser.readline().decode("utf-8", errors="ignore").strip()
            if not raw or not raw.startswith("{"):
                continue
            try:
                payload = json.loads(raw)
                req = urllib.request.Request(
                    api_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    print(f"[forwarded {resp.status}] {raw}")
            except Exception as exc:
                print(f"[skip] {raw} ({exc})")


if __name__ == "__main__":
    main()
