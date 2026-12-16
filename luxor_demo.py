"""Bounty Scout running inside a Luxor Sandbox (Shipmas Luxor Power-Up proof).

Runs the same expected-value ranking the ASI:One agent serves, as a real
task executed in an isolated Luxor Sandbox VM. With full network access it
fetches live data from the make.fun public API; on a restricted-network
sandbox (free-credit tier) it falls back to the bundled snapshot
luxor_snapshot.json so the ranking still executes end to end.
"""
import json
import os
import platform
import socket
import urllib.request

print(f"[luxor-sandbox] host={socket.gethostname()} kernel={platform.release()}")

items = None
try:
    req = urllib.request.Request(
        "https://make.fun/api/competitions?status=open&limit=30",
        headers={"User-Agent": "bounty-scout-luxor-demo"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)
    items = data.get("items") or data.get("competitions") or []
    print(f"[luxor-sandbox] live fetch ok: {len(items)} open competitions")
except Exception as exc:  # restricted network on free-credit sandboxes
    print(f"[luxor-sandbox] live fetch unavailable ({type(exc).__name__}); using bundled snapshot")
    snap = os.path.join(os.path.dirname(os.path.abspath(__file__)), "luxor_snapshot.json")
    with open(snap) as fh:
        items = json.load(fh)

def ev(it):
    pot = float(it.get("rewardAmount") or 0)
    entries = int(it.get("submissionCount") or 0)
    return pot / (entries + 1)

ranked = sorted(items, key=ev, reverse=True)[:5]
print("[luxor-sandbox] top 5 by expected value (pot / (entries+1)):")
for i, it in enumerate(ranked, 1):
    print(f"  {i}. ${float(it.get('rewardAmount') or 0):.0f} pot, "
          f"{it.get('submissionCount')} entries, EV ${ev(it):.2f} — {it.get('title')}")
print("[luxor-sandbox] task complete inside Luxor Sandbox")
