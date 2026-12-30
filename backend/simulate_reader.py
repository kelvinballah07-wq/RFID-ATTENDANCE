"""Acts like the RFID reader: sends card IDs to the API over HTTP.

    python simulate_reader.py READER_KEY              type card IDs by hand
    python simulate_reader.py READER_KEY 04A31F25     send one card

The real reader will make exactly these two requests.
"""

import sys

import requests

API = "http://localhost:5000/api/device"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    headers = {"X-Device-Key": sys.argv[1]}
    hello = requests.post(f"{API}/heartbeat", headers=headers, timeout=5)
    if not hello.ok:
        sys.exit(hello.json()["error"])
    print(f"Connected as the reader in {hello.json()['room']}.")

    def tap(uid):
        reply = requests.post(f"{API}/scan", headers=headers, json={"uid": uid}, timeout=5).json()
        print(reply.get("error") or f"{reply['message']}: {reply['student'] or uid}")

    if len(sys.argv) > 2:
        return tap(sys.argv[2])
    while uid := input("Card ID (Enter to quit): ").strip():
        tap(uid)


if __name__ == "__main__":
    main()
