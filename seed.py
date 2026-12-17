"""
seed.py - load the past incidents from incidents.json into Hindsight memory.

Run once before your demo:   python seed.py
"""

import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

import memory  # noqa: E402


def main() -> None:
    incidents = json.loads(Path(__file__).with_name("incidents.json").read_text(encoding="utf-8"))
    client = memory.get_client()

    print(f"Creating memory bank '{memory.BANK_ID}'...")
    memory.ensure_bank(client)

    print(f"Saving {len(incidents)} past incidents to Hindsight (a few seconds each)...")
    failed = 0
    for i, inc in enumerate(incidents, start=1):
        try:
            memory.save_incident(client, inc)
            print(f"  [{i}/{len(incidents)}] {inc['id']} saved")
        except Exception as e:
            failed += 1
            print(f"  [{i}/{len(incidents)}] {inc['id']} FAILED: {e}")
            if failed == 1 and i == 1:
                print("\nThe first save failed. Check HINDSIGHT_BASE_URL and HINDSIGHT_API_KEY in your .env file.")
                sys.exit(1)
    if failed:
        print(f"\n{failed} incident(s) failed. You can run 'python seed.py' again.")

    print("Done. Testing memory with a quick search...")
    for m in memory.find_similar(client, "payment-service HikariPool connection timeout after deploy", limit=3):
        print(f"  found {m['incident']} ({m['date']}): {m['fact'][:90]}")

    client.close()
    print("\nMemory is ready. Now run:  streamlit run app.py")


if __name__ == "__main__":
    main()
