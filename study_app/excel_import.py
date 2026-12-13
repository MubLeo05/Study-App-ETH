"""Einmaliger Import aus der bisherigen Excel-Datei «ETH_Tracker.xlsx».

Liest das .xlsx direkt (nur Python-Standardbibliothek) und baut daraus die Semester,
Fächer, KP, Noten, Fristen-Regeln und den Status aller Übungen.
"""
from __future__ import annotations

import datetime as dt
import re
import zipfile
import xml.etree.ElementTree as ET

from . import model

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
STATUS_MAP = {"✓ Erledigt": "erledigt", "◐ In Arbeit": "in_arbeit", "○ Offen": "offen", "✕ Entfällt": "entfaellt"}
EXCEL_EPOCH = dt.date(1899, 12, 30)


class Workbook:
    def __init__(self, path: str):
        self.z = zipfile.ZipFile(path)
        self.strings = []
        if "xl/sharedStrings.xml" in self.z.namelist():
            root = ET.fromstring(self.z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                self.strings.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        wb = ET.fromstring(self.z.read("xl/workbook.xml"))
        rels = ET.fromstring(self.z.read("xl/_rels/workbook.xml.rels"))
        rel_map = {r.get("Id"): r.get("Target") for r in rels}
        self.sheet_files = {}
        for s in wb.find("m:sheets", NS):
            target = rel_map[s.get(f"{{{NS['r']}}}id")].lstrip("/")
            self.sheet_files[s.get("name")] = target if target.startswith("xl/") else "xl/" + target
        self._cache = {}

    def sheet(self, name: str) -> dict:
        if name not in self._cache:
            cells = {}
            root = ET.fromstring(self.z.read(self.sheet_files[name]))
            for c in root.iter(f"{{{NS['m']}}}c"):
                v = c.find("m:v", NS)
                t = c.get("t")
                if t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
                elif v is None or v.text is None:
                    continue
                elif t == "s":
                    val = self.strings[int(v.text)]
                elif t in ("str", "e"):
                    val = v.text
                elif t == "b":
                    val = v.text == "1"
                else:
                    val = float(v.text)
                cells[c.get("r")] = val
            self._cache[name] = cells
        return self._cache[name]

    def get(self, sheet: str, ref: str):
        v = self.sheet(sheet).get(ref)
        return None if v == "" else v


def _num(v):
    return float(v) if isinstance(v, (int, float)) else None


def _date(v) -> dt.date:
    return EXCEL_EPOCH + dt.timedelta(days=int(v))


def _time(v) -> str:
    mins = round(float(v) * 24 * 60)
    mins = min(mins, 23 * 60 + 59)
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _col(letter: str, shift: int) -> str:
    return chr(ord(letter) + shift)


def import_workbook(path: str) -> dict:
    wb = Workbook(path)
    data = model.empty_data()
    bach = "Bachelor"
    ects = "ECTS & Noten"
    sett = "Settings"

    titel = wb.get(bach, "B2") or ""
    m = re.match(r"(.*?)\s*·\s*(\d+)\s*KP", titel)
    if m:
        data["studiengang"], data["ziel_kp"] = m.group(1).strip(), int(m.group(2))

    # --- KP und Prüfungsart pro Fach (Basisjahr) aus «ECTS & Noten» B67:E79
    kp_liste = []
    for r in range(67, 80):
        name = wb.get(ects, f"B{r}")
        if not name or str(name).startswith("Total"):
            continue
        kp = _num(wb.get(ects, f"C{r}")) or 0
        sem_txt = str(wb.get(ects, f"D{r}") or "")
        pruef = str(wb.get(ects, f"E{r}") or "")
        block = {"Block A": "Basisprüfungsblock A", "Block B": "Basisprüfungsblock B"}.get(pruef, "")
        kp_liste.append({"name": name, "kp": kp, "sem": 1 if sem_txt.startswith("1") else 2,
                         "block": block, "bemerkung": wb.get(ects, f"I{r}") or ""})

    # --- Prüfungsnoten und Bonus aus den Blocktabellen (D = Note, E = Bonus, F = Bonus manuell)
    noten = {}
    for r in list(range(11, 15)) + list(range(21, 27)):
        name = wb.get(ects, f"B{r}")
        if not name:
            continue
        p = _num(wb.get(ects, f"D{r}"))
        bonus = (_num(wb.get(ects, f"E{r}")) or 0) + (_num(wb.get(ects, f"F{r}")) or 0)
        targets = ["Lineare Algebra 1", "Lineare Algebra 2"] if name == "Lineare Algebra 1 und 2" else [name]
        for t in targets:
            noten[t] = (p, bonus or None)
    edms_note = _num(wb.get(ects, "G35"))
    praktikum_ok = sum(1 for r in (36, 37, 38) if wb.get(ects, f"D{r}") == "✓ bestanden") == 3

    # --- Semester 1 und 2 mit Übungs-Tracker
    sem_defs = [
        {"sheet": "1. Sem HS26", "name": "1. Semester · HS 2026", "start": "C6", "pause": "C7",
         "rows": range(11, 20), "first_col": "C"},
        {"sheet": "2. Sem FS27", "name": "2. Semester · FS 2027", "start": "C23", "pause": "C24",
         "rows": range(28, 38), "first_col": "C"},
    ]
    for i, sd in enumerate(sem_defs, start=1):
        if sd["sheet"] not in wb.sheet_files:
            continue
        sem = model.new_semester(sd["name"], _date(wb.get(sett, sd["start"])),
                                 int(_num(wb.get(sett, sd["pause"])) or 0), 14)
        faecher_by_name = {}
        for k in kp_liste:
            if k["sem"] == i:
                f = model.new_fach(k["name"], k["kp"], k["block"])
                f["bemerkung"] = k["bemerkung"]
                if k["name"] in noten:
                    f["pruefungsnote"], f["bonus"] = noten[k["name"]]
                if k["name"] == "Engineering Design and Material Selection":
                    f["pruefungsnote"] = edms_note
                if k["name"] == "Praktikum Physik":
                    f["benotet"] = False
                    f["bestanden"] = praktikum_ok
                sem["faecher"].append(f)
                faecher_by_name[k["name"]] = f
        for j, r in enumerate(sd["rows"]):
            fname = wb.get(sett, f"B{r}")
            if not fname:
                continue
            if fname not in faecher_by_name:
                f = model.new_fach(fname, 0)
                sem["faecher"].append(f)
                faecher_by_name[fname] = f
            typ = model.new_aufgaben_typ(
                faecher_by_name[fname]["id"], wb.get(sett, f"C{r}") or "Übung",
                int(_num(wb.get(sett, f"D{r}")) or 0), wb.get(sett, f"E{r}") or "So",
                _time(wb.get(sett, f"F{r}") or 0.999))
            sem["aufgaben_typen"].append(typ)
            col = _col(sd["first_col"], j)
            for w in range(1, 15):
                v = wb.get(sd["sheet"], f"{col}{10 + w}")
                if v in STATUS_MAP and STATUS_MAP[v] != "offen":
                    model.set_status(sem, typ["id"], w, STATUS_MAP[v])
        data["semester"].append(sem)

    # --- 2. Studienjahr aus dem Blatt «Bachelor» (nur Fächer und KP, noch kein Tracker)
    def bachelor_rows(rows, block):
        out = []
        for r in rows:
            name = wb.get(bach, f"B{r}")
            kp = _num(wb.get(bach, f"C{r}"))
            if name and kp:
                f = model.new_fach(name, kp, block)
                f["pruefungsnote"] = _num(wb.get(bach, f"D{r}"))
                f["bemerkung"] = wb.get(bach, f"F{r}") or ""
                out.append(f)
        return out

    s3 = model.new_semester("3. Semester · HS 2027", dt.date(2027, 9, 20))
    s3["faecher"] = bachelor_rows(range(32, 37), "Prüfungsblock 1") + bachelor_rows([39], "")
    s4 = model.new_semester("4. Semester · FS 2028", dt.date(2028, 2, 21))
    s4["faecher"] = bachelor_rows(range(41, 47), "Prüfungsblock 2")
    s5 = model.new_semester("5. Semester · HS 2028", dt.date(2028, 9, 18))
    s6 = model.new_semester("6. Semester · FS 2029", dt.date(2029, 2, 19))
    ba = model.new_fach("Bachelorarbeit", 16)
    ba["bemerkung"] = "16 KP (Fokus-Vertiefung) bzw. 8 KP (Fokus-Projekt)"
    s6["faecher"].append(ba)
    data["semester"] += [s3, s4, s5, s6]
    return data
