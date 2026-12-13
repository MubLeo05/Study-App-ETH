"""Prüft den Zähl-Server und zeigt die aktuellen Zahlen (braucht admin.json).

    python server\\check.py
"""
import os
import sys
import urllib.error
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from study_app import telemetry  # noqa: E402

print("Server:", telemetry.TELEMETRY_URL)
tok = telemetry.admin_token()
if not tok:
    sys.exit("Keine admin.json im Daten-Ordner gefunden.")

try:
    telemetry.fetch_stats("falscher-schluessel")
    print("WARNUNG: Server gibt Zahlen auch ohne gültigen Schlüssel heraus!")
except urllib.error.HTTPError as e:
    print("Ohne Schlüssel abgewiesen:", e.code, "(gut)")

test_id = uuid.uuid4().hex
telemetry._post("/ping", {"id": test_id, "version": "check"})
s = telemetry.fetch_stats(tok)
print(f"Mit Test-Ping:  {s['online']} gerade offen · {s['heute']} heute · {s['total']} gesamt")
telemetry._post("/bye", {"id": test_id})
s = telemetry.fetch_stats(tok)
print(f"Aktuell:        {s['online']} gerade offen · {s['heute']} heute · {s['total']} gesamt")
