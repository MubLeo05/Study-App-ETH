"""Datenmodell, Speichern/Laden und alle Berechnungen von Polytracker.

Die Daten liegen als JSON in  Dokumente\\StudyAppETH\\daten.json  (nicht im Repo).
"""
from __future__ import annotations

import ctypes
import datetime as dt
import json
import math
import os
import shutil
import uuid
from pathlib import Path

STATUS = ["offen", "in_arbeit", "erledigt", "entfaellt"]
STATUS_LABEL = {
    "offen": "○ Offen",
    "in_arbeit": "◐ In Arbeit",
    "erledigt": "✓ Erledigt",
    "entfaellt": "✕ Entfällt",
}
TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


# ---------------------------------------------------------------- Speicherort
def documents_dir() -> Path:
    """Echter «Dokumente»-Ordner (auch wenn er nach OneDrive umgeleitet ist)."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return Path.home() / "Documents"


DATA_DIR = Path(os.environ.get("STUDYAPP_DATA_DIR") or documents_dir() / "StudyAppETH")
DATA_FILE = DATA_DIR / "daten.json"


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def empty_data() -> dict:
    return {
        "version": 1,
        "studiengang": "BSc Maschineningenieurwissenschaften",
        "ziel_kp": 180,
        "semester": [],
    }


def new_semester(name: str, start: dt.date, pause_nach: int = 0, wochen: int = 14) -> dict:
    return {
        "id": new_id(),
        "name": name,
        "start": start.isoformat(),
        "pause_nach": pause_nach,
        "wochen": wochen,
        "faecher": [],
        "aufgaben_typen": [],
        "status": {},
    }


def new_fach(name: str, kp: float, block: str = "", benotet: bool = True) -> dict:
    return {
        "id": new_id(),
        "name": name,
        "kp": kp,
        "benotet": benotet,
        "pruefungsnote": None,
        "bonus": None,
        "bestanden": False,
        "block": block,
        "bemerkung": "",
    }


def new_aufgaben_typ(fach_id: str, name: str, offset: int = 1, tag: str = "So", zeit: str = "23:59") -> dict:
    return {"id": new_id(), "fach_id": fach_id, "name": name, "offset": offset, "tag": tag, "zeit": zeit}


def load() -> dict:
    if not DATA_FILE.exists():
        return empty_data()
    with open(DATA_FILE, encoding="utf-8-sig") as f:  # -sig: verträgt auch Dateien aus dem Editor (BOM)
        data = json.load(f)
    # Beim Start eine Sicherung des letzten Stands behalten
    try:
        shutil.copy2(DATA_FILE, DATA_DIR / "daten.backup.json")
    except OSError:
        pass
    return data


def save(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


# ---------------------------------------------------------------- Hilfen
def parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def fmt_kp(x) -> str:
    if x is None:
        return "–"
    x = float(x)
    return str(int(x)) if x.is_integer() else f"{x:g}"


def fmt_note(x) -> str:
    if x is None:
        return "–"
    return f"{x:.2f}".rstrip("0").rstrip(".") if not float(x).is_integer() else f"{x:.1f}"


def fmt_dt(d: dt.datetime) -> str:
    return f"{TAGE[d.weekday()]} {d:%d.%m.} {d:%H:%M}"


def find_fach(sem: dict, fach_id: str) -> dict | None:
    return next((f for f in sem["faecher"] if f["id"] == fach_id), None)


# Einträge aus einer abonnierten Vorlage kann man nicht löschen, nur ausblenden.
# Ausgeblendete Fächer/Übungen zählen nirgends mit (KP, Noten, Aufgaben).
def faecher(sem: dict) -> list[dict]:
    """Sichtbare Fächer des Semesters."""
    return [f for f in sem["faecher"] if not f.get("ausgeblendet")]


def typen(sem: dict) -> list[dict]:
    """Sichtbare Übungen (auch die Übungen ausgeblendeter Fächer fallen weg)."""
    hidden = {f["id"] for f in sem["faecher"] if f.get("ausgeblendet")}
    return [t for t in sem.get("aufgaben_typen", []) if not t.get("ausgeblendet") and t["fach_id"] not in hidden]


# ---------------------------------------------------------------- Wochen & Fristen
def current_week(sem: dict, today: dt.date | None = None) -> int:
    """0 = vor Start, -1 = Pausenwoche, wochen+1 = vorbei, sonst 1..wochen."""
    today = today or dt.date.today()
    start = parse_date(sem["start"])
    if today < start:
        return 0
    raw = (today - start).days // 7 + 1
    p = int(sem.get("pause_nach") or 0)
    if p > 0:
        if raw == p + 1:
            return -1
        if raw > p + 1:
            raw -= 1
    if raw > sem["wochen"]:
        return sem["wochen"] + 1
    return raw


def week_label(sem: dict, today: dt.date | None = None) -> str:
    w = current_week(sem, today)
    if w == 0:
        return "vor Start"
    if w == -1:
        return "Pause"
    if w > sem["wochen"]:
        return "vorbei"
    return f"Woche {w}"


def _week_offset_days(sem: dict, k: int) -> int:
    p = int(sem.get("pause_nach") or 0)
    return 7 * (k - 1) + (7 if p > 0 and k > p else 0)


def week_start(sem: dict, w: int) -> dt.date:
    return parse_date(sem["start"]) + dt.timedelta(days=_week_offset_days(sem, w))


def deadline(sem: dict, typ: dict, w: int) -> dt.datetime:
    """Frist für die Aufgabe des Typs in Woche w (Woche n + offset, Wochentag, Uhrzeit)."""
    k = w + int(typ.get("offset") or 0)
    day = parse_date(sem["start"]) + dt.timedelta(days=_week_offset_days(sem, k) + TAGE.index(typ["tag"]))
    hh, mm = (int(x) for x in typ.get("zeit", "23:59").split(":"))
    return dt.datetime.combine(day, dt.time(hh, mm))


def get_status(sem: dict, typ_id: str, w: int) -> str:
    st = sem.get("status", {}).get(typ_id, {}).get(str(w))
    if st:
        return st
    # Übungen aus einer Vorlage: Wochen ohne Abgabe ("frei") gelten als entfallen, bis man selbst etwas setzt
    typ = next((t for t in sem.get("aufgaben_typen", []) if t["id"] == typ_id), None)
    return "entfaellt" if typ and w in typ.get("frei", ()) else "offen"


def set_status(sem: dict, typ_id: str, w: int, status: str) -> None:
    sem.setdefault("status", {}).setdefault(typ_id, {})[str(w)] = status


def cell_state(sem: dict, typ: dict, w: int, now: dt.datetime | None = None) -> str:
    """Status plus Dringlichkeit: erledigt, entfaellt, ueberfaellig, bald, in_arbeit, offen."""
    now = now or dt.datetime.now()
    st = get_status(sem, typ["id"], w)
    if st in ("erledigt", "entfaellt"):
        return st
    dl = deadline(sem, typ, w)
    if dl < now:
        return "ueberfaellig"
    if st == "offen" and dl <= now + dt.timedelta(hours=48):
        return "bald"
    return st


def task_stats(sem: dict, now: dt.datetime | None = None, fach_id: str | None = None,
               weeks: list[int] | None = None) -> dict:
    now = now or dt.datetime.now()
    s = {"total": 0, "erledigt": 0, "in_arbeit": 0, "offen": 0, "ueberfaellig": 0, "bald": 0,
         "naechste": None, "naechste_text": ""}
    weeks = weeks or list(range(1, sem["wochen"] + 1))
    for typ in typen(sem):
        if fach_id and typ["fach_id"] != fach_id:
            continue
        for w in weeks:
            st = get_status(sem, typ["id"], w)
            if st == "entfaellt":
                continue
            s["total"] += 1
            if st == "erledigt":
                s["erledigt"] += 1
                continue
            s[st] += 1
            dl = deadline(sem, typ, w)
            if dl < now:
                s["ueberfaellig"] += 1
            else:
                if dl <= now + dt.timedelta(hours=48):
                    s["bald"] += 1
                if s["naechste"] is None or dl < s["naechste"]:
                    fach = find_fach(sem, typ["fach_id"])
                    s["naechste"] = dl
                    s["naechste_text"] = f"{fach['name'] if fach else '?'} · {typ['name']}"
    s["quote"] = s["erledigt"] / s["total"] if s["total"] else 0.0
    return s


def is_archived(sem: dict) -> bool:
    return bool(sem.get("abgeschlossen"))


def active_semester(data: dict) -> list[dict]:
    return [s for s in data["semester"] if not is_archived(s)]


def archived_semester(data: dict) -> list[dict]:
    return [s for s in data["semester"] if is_archived(s)]


def noten_vollstaendig(sem: dict) -> bool:
    """True, wenn jedes Fach ein Ergebnis hat (Note bzw. «bestanden» bei unbenoteten Fächern)."""
    if not faecher(sem):
        return False
    for f in faecher(sem):
        if f.get("benotet", True):
            if f.get("pruefungsnote") is None:
                return False
        elif not f.get("bestanden"):
            return False
    return True


def fehlende_noten(sem: dict) -> list[str]:
    out = []
    for f in faecher(sem):
        if f.get("benotet", True) and f.get("pruefungsnote") is None:
            out.append(f["name"])
        elif not f.get("benotet", True) and not f.get("bestanden"):
            out.append(f["name"])
    return out


def sem_schnitt(sem: dict) -> float | None:
    w = kp = 0.0
    for f in faecher(sem):
        n = endnote(f)
        if n is not None:
            w += n * float(f["kp"])
            kp += float(f["kp"])
    return w / kp if kp else None


def start_label(sem: dict, today: dt.date | None = None) -> str:
    """Kurzer Text mit Startdatum bzw. aktueller Woche, z. B. «Start 22.02.2027» oder «Woche 13»."""
    if is_archived(sem):
        return "abgeschlossen"
    w = current_week(sem, today)
    if w == 0:
        return f"Start {parse_date(sem['start']):%d.%m.%Y}"
    return week_label(sem, today)


def open_tasks(data: dict, now: dt.datetime | None = None, days_ahead: int = 7) -> list[dict]:
    """Alle offenen Aufgaben (aktive Semester), die überfällig sind oder bald fällig werden."""
    now = now or dt.datetime.now()
    limit = now + dt.timedelta(days=days_ahead)
    out = []
    for sem in active_semester(data):
        for typ in typen(sem):
            fach = find_fach(sem, typ["fach_id"])
            for w in range(1, sem["wochen"] + 1):
                st = get_status(sem, typ["id"], w)
                if st in ("erledigt", "entfaellt"):
                    continue
                dl = deadline(sem, typ, w)
                if dl <= limit:
                    out.append({"sem": sem, "typ": typ, "fach": fach, "woche": w, "frist": dl,
                                "status": st, "ueberfaellig": dl < now})
    out.sort(key=lambda t: t["frist"])
    return out


# ---------------------------------------------------------------- Noten & KP
def zp_schnitt(fach: dict) -> float | None:
    """Schnitt der eingetragenen Zwischenprüfungen (None, wenn das Fach keine hat oder noch keine Note da ist)."""
    n = int(fach.get("zp_anzahl") or 0)
    noten = [x for x in (fach.get("zp_noten") or [])[:n] if x is not None]
    return sum(noten) / len(noten) if noten else None


def pruefung_effektiv(fach: dict) -> float | None:
    """Prüfungsnote, ggf. mit Zwischenprüfungen verrechnet.

    Zwischenprüfungen zählen nur, wenn ihr Schnitt besser ist als die Abschlussprüfung:
    dann Note = (1 − g) · Prüfung + g · ZP-Schnitt  (g = Gewicht, z. B. 30 %).
    """
    p = fach.get("pruefungsnote")
    if p is None:
        return None
    z = zp_schnitt(fach)
    if z is not None and z > p:
        g = float(fach.get("zp_gewicht") or 30) / 100
        return (1 - g) * p + g * z
    return p


def endnote(fach: dict) -> float | None:
    """(Prüfungsnote, evtl. mit Zwischenprüfungen) + Bonus, auf 0.25 gerundet, höchstens 6."""
    p = pruefung_effektiv(fach)
    if p is None or not fach.get("benotet", True):
        return None
    b = fach.get("bonus") or 0.0
    # auf 0.25 runden, Hälften immer aufwärts (Pythons round() würde 4.125 auf 4.0 statt 4.25 runden)
    return min(6.0, math.floor((p + b) * 4 + 0.5 + 1e-9) / 4)


def all_faecher(data: dict):
    for sem in data["semester"]:
        for f in faecher(sem):
            yield sem, f


def block_info(data: dict) -> dict:
    """Prüfungsblöcke: bestanden, wenn alle Fächer benotet sind und der KP-gewichtete Schnitt ≥ 4 ist."""
    blocks: dict[str, dict] = {}
    for _, f in all_faecher(data):
        b = (f.get("block") or "").strip()
        if not b:
            continue
        blocks.setdefault(b, {"faecher": []})["faecher"].append(f)
    for b, info in blocks.items():
        fs = info["faecher"]
        noten = [(float(f["kp"]), endnote(f)) for f in fs]
        graded = [(kp, n) for kp, n in noten if n is not None]
        kp_g = sum(kp for kp, _ in graded)
        info["schnitt"] = sum(kp * n for kp, n in graded) / kp_g if kp_g else None
        info["vollstaendig"] = len(graded) == len(fs)
        info["bestanden"] = info["vollstaendig"] and info["schnitt"] is not None and info["schnitt"] >= 4
        info["kp"] = sum(float(f["kp"]) for f in fs)
        offen_kp = sum(kp for kp, n in noten if n is None)
        # Nötiger Schnitt in den offenen Fächern für Blockschnitt 4.0
        if offen_kp and graded:
            info["noetig"] = (4 * info["kp"] - sum(kp * n for kp, n in graded)) / offen_kp
        else:
            info["noetig"] = None
    return blocks


def fach_result(fach: dict, blocks: dict) -> dict:
    """Ergebnis eines Fachs: Note-Text, bestanden?, erworbene KP, Status-Text, Farbe."""
    n = endnote(fach)
    b = (fach.get("block") or "").strip()
    if not fach.get("benotet", True):
        note_txt = "bestanden" if fach.get("bestanden") else "–"
        ok = bool(fach.get("bestanden"))
        return {"note": note_txt, "ok": ok, "kp": float(fach["kp"]) if ok else 0.0,
                "status": "✓ bestanden" if ok else "offen", "farbe": "ok" if ok else "offen"}
    note_txt = fmt_note(n) if n is not None else "–"
    if b and b in blocks:
        info = blocks[b]
        if info["bestanden"]:
            return {"note": note_txt, "ok": True, "kp": float(fach["kp"]), "status": "✓ (Block)", "farbe": "ok"}
        if info["vollstaendig"]:
            return {"note": note_txt, "ok": False, "kp": 0.0, "status": "✕ Block nicht bestanden", "farbe": "bad"}
        return {"note": note_txt, "ok": False, "kp": 0.0,
                "status": "Block offen" if n is not None else "offen", "farbe": "offen"}
    if n is None:
        return {"note": "–", "ok": False, "kp": 0.0, "status": "offen", "farbe": "offen"}
    if n >= 4:
        return {"note": note_txt, "ok": True, "kp": float(fach["kp"]), "status": "✓ bestanden", "farbe": "ok"}
    return {"note": note_txt, "ok": False, "kp": 0.0, "status": "✕ nicht bestanden", "farbe": "bad"}


def kp_summary(data: dict) -> dict:
    blocks = block_info(data)
    earned = possible = 0.0
    w_sum = kp_g = 0.0
    per_sem = {}
    for sem in data["semester"]:
        e = p = 0.0
        for f in faecher(sem):
            r = fach_result(f, blocks)
            e += r["kp"]
            p += float(f["kp"])
            n = endnote(f)
            if n is not None:
                w_sum += n * float(f["kp"])
                kp_g += float(f["kp"])
        per_sem[sem["id"]] = {"erworben": e, "moeglich": p}
        earned += e
        possible += p
    return {"erworben": earned, "moeglich": possible, "schnitt": w_sum / kp_g if kp_g else None,
            "benotete_kp": kp_g, "per_sem": per_sem, "blocks": blocks}
