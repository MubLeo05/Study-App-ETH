"""Anonyme Nutzungszählung (nur mit Zustimmung).

Die App sendet alle 5 Minuten ein Lebenszeichen mit einer zufälligen ID an den Zähl-Server
(Cloudflare Worker, Code in ./server). Es werden keine Namen, Noten oder Aufgaben übertragen.
Ohne Internet oder ohne Zustimmung passiert gar nichts.

Die Live-Zahl sieht nur, wer im Daten-Ordner eine Datei «admin.json» mit dem geheimen
Admin-Schlüssel hat (der Ersteller). Diese Datei ist nie Teil des Repos.
"""
from __future__ import annotations

import json
import os
import threading
import urllib.request
import uuid

from . import model

VERSION = "1.2"
# Adresse des Zähl-Servers (öffentlich, kein Geheimnis). Leer = Zählung aus.
TELEMETRY_URL = os.environ.get("STUDYAPP_TELEMETRY_URL", "https://study-app-eth.mubleo05.workers.dev")
INTERVAL = 5 * 60  # Sekunden

CONFIG_FILE = model.DATA_DIR / "telemetrie.json"
ADMIN_FILE = model.DATA_DIR / "admin.json"


def _read(path) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def load_config() -> dict:
    cfg = _read(CONFIG_FILE)
    if not isinstance(cfg.get("id"), str) or len(cfg["id"]) != 32:
        cfg["id"] = uuid.uuid4().hex
    cfg.setdefault("erlaubt", None)  # None = noch nicht gefragt
    return cfg


def save_config(cfg: dict) -> None:
    model.DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def _post(path: str, payload: dict, timeout: float = 5) -> None:
    req = urllib.request.Request(TELEMETRY_URL.rstrip("/") + path, data=json.dumps(payload).encode(),
                                 headers={"content-type": "application/json",
                                          "user-agent": f"Polytracker/{VERSION}"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout):
        pass


class Heartbeat:
    """Sendet im Hintergrund regelmässig ein Lebenszeichen. Fehler werden still ignoriert."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._stop = threading.Event()
        self._thread = None

    @property
    def active(self) -> bool:
        return bool(TELEMETRY_URL) and self.cfg.get("erlaubt") is True

    def start(self):
        if not self.active or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            try:
                _post("/ping", {"id": self.cfg["id"], "version": VERSION})
            except Exception:  # noqa: BLE001  (offline, Server weg, …)
                pass
            self._stop.wait(INTERVAL)

    def stop(self, say_bye: bool = True):
        was_running = self._thread is not None and self._thread.is_alive()
        self._stop.set()
        if say_bye and was_running and TELEMETRY_URL:
            try:
                _post("/bye", {"id": self.cfg["id"]}, timeout=2)
            except Exception:  # noqa: BLE001
                pass


# ---------------------------------------------------------------- nur für den Ersteller
def admin_token() -> str | None:
    tok = _read(ADMIN_FILE).get("token")
    return tok if isinstance(tok, str) and tok else None


def fetch_stats(token: str) -> dict:
    req = urllib.request.Request(TELEMETRY_URL.rstrip("/") + "/stats",
                                 headers={"authorization": f"Bearer {token}",
                                          "user-agent": f"Polytracker/{VERSION}"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode())
