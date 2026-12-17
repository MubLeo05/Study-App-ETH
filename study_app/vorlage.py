"""Studiengang-Vorlage: Fächer, KP und Übungen teilen und abonnieren.

Der Ersteller (wer «admin.json» hat) veröffentlicht ausgewählte Semester als Vorlage auf dem
Polytracker-Server. Alle anderen können sie abonnieren: neue oder geänderte Fächer und Übungen
erscheinen dann automatisch bei ihnen.

Geteilt werden nur: Semester (Name, Start, Wochen, Pause), Fächer (Name, KP, benotet, Block, Anzahl/Gewicht der Zwischenprüfungen) und
Übungen (Name, Fach, Abgabe-Regel, Wochen ohne Abgabe). Nie geteilt werden Noten (auch die der Zwischenprüfungen), Bonus,
Bemerkungen und der Aufgaben-Status – die bleiben auf dem eigenen Laptop. (Einzige Ausnahme: Wochen,
die der Ersteller auf «entfällt» setzt, gelten als «keine Abgabe» für alle.)

Regeln beim Zusammenführen (apply):
* Einträge aus der Vorlage tragen  "vorlage": True  und dieselbe ID wie beim Ersteller.
* Sie werden nie gelöscht oder bearbeitet, nur ausgeblendet ("ausgeblendet": True).
* Eigene Einträge bleiben unangetastet.
* Das Startdatum kommt aus der Vorlage, bis man es selbst ändert ("start_eigen": True).
* Entfernt der Ersteller etwas, an dem schon eigene Daten hängen (Note, Status …), wird es zu
  einem eigenen Eintrag statt zu verschwinden.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import urllib.request

from . import model, telemetry

VORLAGE_ID = "bsc-mavt"
VORLAGE_NAME = "BSc Maschinenbau ETH"
INTERVAL = 60 * 60  # Sekunden zwischen zwei Abrufen

SEM_KEYS = ("name", "pause_nach", "wochen")
FACH_KEYS = ("name", "kp", "benotet", "block", "zp_anzahl", "zp_gewicht")  # zp = Zwischenprüfungen
TYP_KEYS = ("fach_id", "name", "offset", "tag", "zeit", "frei")  # frei = Wochen ohne Abgabe

_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_ZEIT = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# ---------------------------------------------------------------- Server
def _url(vid: str) -> str:
    return telemetry.TELEMETRY_URL.rstrip("/") + f"/vorlage/{vid}"


def _headers() -> dict:
    return {"user-agent": f"Polytracker/{telemetry.VERSION}"}


def fetch(vid: str = VORLAGE_ID, timeout: float = 8) -> dict:
    """Lädt die Vorlage vom Server und prüft sie (ValueError, wenn sie kaputt ist)."""
    req = urllib.request.Request(_url(vid), headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return validate(json.loads(r.read().decode("utf-8")))


def publish(token: str, tpl: dict, vid: str = VORLAGE_ID, timeout: float = 10) -> dict:
    """Veröffentlicht die Vorlage (nur mit Admin-Schlüssel). Antwort: {"version": n, …}."""
    body = json.dumps(tpl, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(_url(vid), data=body, method="PUT",
                                 headers={**_headers(), "content-type": "application/json",
                                          "authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------------------------------------------------------------- Prüfen
def _text(x, n: int) -> str:
    return str(x).strip()[:n] if isinstance(x, (str, int, float)) else ""


def _int(x, lo: int, hi: int, default: int) -> int:
    try:
        return max(lo, min(hi, int(x)))
    except (TypeError, ValueError):
        return default


def _id(x, seen: set) -> str:
    if not isinstance(x, str) or not _ID.match(x) or x in seen:
        raise ValueError(f"ungültige ID: {x!r}")
    seen.add(x)
    return x


def validate(tpl) -> dict:
    """Baut aus fremden Daten eine saubere Vorlage (nur bekannte Felder, Grenzen geprüft)."""
    if not isinstance(tpl, dict) or not isinstance(tpl.get("semester"), list):
        raise ValueError("keine gültige Vorlage")
    try:
        ziel = float(tpl.get("ziel_kp") or 180)
    except (TypeError, ValueError):
        ziel = 180.0
    out = {"id": _text(tpl.get("id"), 40), "version": _int(tpl.get("version"), 0, 10**9, 0),
           "updated": _int(tpl.get("updated"), 0, 10**12, 0),
           "name": _text(tpl.get("name"), 80) or VORLAGE_NAME,
           "studiengang": _text(tpl.get("studiengang"), 120), "ziel_kp": max(0.0, min(1000.0, ziel)),
           "semester": []}
    seen: set = set()
    for s in tpl["semester"][:20]:
        if not isinstance(s, dict):
            raise ValueError("ungültiges Semester")
        sem = {"id": _id(s.get("id"), seen), "name": _text(s.get("name"), 60) or "Semester",
               "start": dt.date.fromisoformat(str(s.get("start"))).isoformat(),
               "pause_nach": _int(s.get("pause_nach"), 0, 30, 0), "wochen": _int(s.get("wochen"), 1, 30, 14),
               "faecher": [], "aufgaben_typen": []}
        fids = set()
        for f in (s.get("faecher") or [])[:80]:
            if not isinstance(f, dict):
                continue
            try:
                kp = max(0.0, min(200.0, float(f.get("kp") or 0)))
            except (TypeError, ValueError):
                kp = 0.0
            fid = _id(f.get("id"), seen)
            fids.add(fid)
            try:
                zp_g = max(0.0, min(100.0, float(f.get("zp_gewicht") or 30)))
            except (TypeError, ValueError):
                zp_g = 30.0
            sem["faecher"].append({"id": fid, "name": _text(f.get("name"), 80) or "Fach", "kp": kp,
                                   "benotet": bool(f.get("benotet", True)), "block": _text(f.get("block"), 60),
                                   "zp_anzahl": _int(f.get("zp_anzahl"), 0, 6, 0), "zp_gewicht": zp_g})
        for t in (s.get("aufgaben_typen") or [])[:300]:
            if not isinstance(t, dict) or t.get("fach_id") not in fids:
                continue
            tag = t.get("tag") if t.get("tag") in model.TAGE else "So"
            zeit = t.get("zeit") if isinstance(t.get("zeit"), str) and _ZEIT.match(t["zeit"]) else "23:59"
            frei = sorted({w for w in (t.get("frei") or [])[:30] if isinstance(w, int) and 1 <= w <= 30})
            sem["aufgaben_typen"].append({"id": _id(t.get("id"), seen), "fach_id": t["fach_id"],
                                          "name": _text(t.get("name"), 80) or "Übung",
                                          "offset": _int(t.get("offset"), -2, 10, 1), "tag": tag, "zeit": zeit,
                                          "frei": frei})
        out["semester"].append(sem)
    return out


# ---------------------------------------------------------------- Ersteller: Vorlage bauen
def build(data: dict, sem_ids: list[str], name: str) -> dict:
    """Vorlage aus den eigenen Daten – ohne Noten, Bemerkungen und Status."""
    sems = []
    for s in data["semester"]:
        if s["id"] not in sem_ids:
            continue
        sems.append({
            "id": s["id"], "name": s["name"], "start": s["start"],
            "pause_nach": int(s.get("pause_nach") or 0), "wochen": int(s["wochen"]),
            "faecher": [{"id": f["id"], "name": f["name"], "kp": float(f["kp"]),
                         "benotet": bool(f.get("benotet", True)), "block": f.get("block") or "",
                         "zp_anzahl": int(f.get("zp_anzahl") or 0), "zp_gewicht": float(f.get("zp_gewicht") or 30)}
                        for f in model.faecher(s)],
            "aufgaben_typen": [{"id": t["id"], "fach_id": t["fach_id"], "name": t["name"],
                                "offset": int(t.get("offset") or 0), "tag": t["tag"], "zeit": t.get("zeit", "23:59"),
                                # Wochen, die beim Ersteller «entfällt» sind (keine Abgabe), gelten für alle
                                "frei": sorted(int(w) for w, st in s.get("status", {}).get(t["id"], {}).items()
                                               if st == "entfaellt")}
                               for t in model.typen(s)],
        })
    return {"name": name, "studiengang": data.get("studiengang", ""), "ziel_kp": data.get("ziel_kp", 180),
            "semester": sems}


def fingerprint(tpl: dict) -> str:
    return json.dumps(tpl, sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------- Abonnenten: zusammenführen
def _has_user_data(f: dict) -> bool:
    return (f.get("pruefungsnote") is not None or bool(f.get("bonus")) or bool(f.get("bestanden"))
            or bool((f.get("bemerkung") or "").strip()) or any(x is not None for x in f.get("zp_noten") or []))


def _has_status(s: dict, typ_id: str) -> bool:
    return any(v != "offen" for v in s.get("status", {}).get(typ_id, {}).values())


def _merge_faecher(s: dict, ts: dict) -> None:
    local = {f["id"]: f for f in s["faecher"]}
    tids = {f["id"] for f in ts["faecher"]}
    own_typ_fids = {t["fach_id"] for t in s["aufgaben_typen"] if not t.get("vorlage")}
    result = []
    for tf in ts["faecher"]:
        f = local.get(tf["id"])
        if f is None:
            f = model.new_fach(tf["name"], tf["kp"], tf["block"], tf["benotet"])
            f["id"] = tf["id"]
        f.update({k: tf[k] for k in FACH_KEYS})
        f["vorlage"] = True
        result.append(f)
    for f in s["faecher"]:
        if f["id"] in tids:
            continue
        if f.get("vorlage"):
            if not (_has_user_data(f) or f["id"] in own_typ_fids):
                continue  # vom Ersteller entfernt, nichts Eigenes dran -> weg
            f.pop("vorlage")  # bleibt als eigenes Fach
        result.append(f)
    s["faecher"][:] = result


def _merge_typen(s: dict, ts: dict) -> None:
    local = {t["id"]: t for t in s["aufgaben_typen"]}
    tids = {t["id"] for t in ts["aufgaben_typen"]}
    fids = {f["id"] for f in s["faecher"]}
    result = []
    for tt in ts["aufgaben_typen"]:
        t = local.get(tt["id"]) or {"id": tt["id"]}
        t.update({k: tt[k] for k in TYP_KEYS})
        t["vorlage"] = True
        result.append(t)
    own = []
    for t in s["aufgaben_typen"]:
        if t["id"] in tids:
            continue
        if t.get("vorlage"):
            if t["fach_id"] in fids and _has_status(s, t["id"]):
                t.pop("vorlage")  # schon bearbeitet -> als eigene Übung behalten
            else:
                s.get("status", {}).pop(t["id"], None)
                continue
        if t["fach_id"] in fids:
            own.append(t)
    # eigene Übungen bleiben neben den anderen Übungen ihres Fachs
    for t in own:
        idx = max((i for i, x in enumerate(result) if x["fach_id"] == t["fach_id"]), default=None)
        if idx is None:
            result.append(t)
        else:
            result.insert(idx + 1, t)
    s["aufgaben_typen"][:] = result


def _detach(s: dict) -> None:
    """Semester gehört nicht mehr zur Vorlage: alles wird zu eigenen Einträgen."""
    for x in [s, *s["faecher"], *s["aufgaben_typen"]]:
        x.pop("vorlage", None)
    s.pop("vorlage_start", None)
    s.pop("start_eigen", None)


def apply(data: dict, tpl: dict) -> bool:
    """Führt die Vorlage in die Daten ein. True, wenn sich bei den Semestern etwas geändert hat."""
    abo = data.setdefault("abo", {})
    entfernt = set(abo.get("entfernt", []))
    before = json.dumps(data["semester"], sort_keys=True)
    by_id = {s["id"]: s for s in data["semester"]}
    tsem_ids = {s["id"] for s in tpl["semester"]}
    for ts in tpl["semester"]:
        if ts["id"] in entfernt:
            continue
        s = by_id.get(ts["id"])
        if s is None:
            s = model.new_semester(ts["name"], model.parse_date(ts["start"]), ts["pause_nach"], ts["wochen"])
            s["id"] = ts["id"]
            data["semester"].append(s)
            by_id[s["id"]] = s
        s["vorlage"] = True
        s.update({k: ts[k] for k in SEM_KEYS})
        s["vorlage_start"] = ts["start"]
        if not s.get("start_eigen"):
            s["start"] = ts["start"]
        _merge_faecher(s, ts)
        _merge_typen(s, ts)
    for s in data["semester"]:
        if s.get("vorlage") and s["id"] not in tsem_ids:
            _detach(s)
    abo.update(id=tpl["id"] or VORLAGE_ID, name=tpl["name"], version=tpl["version"], updated=tpl["updated"],
               entfernt=sorted(entfernt))
    return json.dumps(data["semester"], sort_keys=True) != before


def subscribe(data: dict, tpl: dict, replace: bool) -> None:
    if replace:
        data["semester"] = []
    data["abo"] = {"entfernt": []}
    if tpl.get("studiengang"):
        data["studiengang"] = tpl["studiengang"]
    if tpl.get("ziel_kp"):
        data["ziel_kp"] = tpl["ziel_kp"]
    apply(data, tpl)


def unsubscribe(data: dict) -> None:
    for s in data["semester"]:
        if s.get("vorlage"):
            _detach(s)
    data.pop("abo", None)


def summary(tpl: dict) -> list[str]:
    out = []
    for s in tpl["semester"]:
        kp = sum(f["kp"] for f in s["faecher"])
        out.append(f"{s['name']}: {len(s['faecher'])} Fächer, {model.fmt_kp(kp)} KP, "
                   f"{len(s['aufgaben_typen'])} Übungen, Start {model.parse_date(s['start']):%d.%m.%Y}")
    return out
