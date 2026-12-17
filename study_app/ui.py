"""Tkinter-Oberfläche von Polytracker."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from . import model, telemetry, vorlage

APP_NAME = "Polytracker"
APP_ID = "Polytracker.Desktop"  # eigene Taskleisten-Gruppe (sonst erscheint das Python-Symbol)
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# ---------------------------------------------------------------- Skalierung
S = 1.0  # Bildschirm-Skalierung (wird beim Start aus der DPI gesetzt)


def px(n: float) -> int:
    """Pixelmass passend zur Windows-Skalierung (100 %, 150 %, 200 % …)."""
    return int(round(n * S))


# ---------------------------------------------------------------- Farben & Schriften
# Farben nach dem ETH-Erscheinungsbild:
#   ETH-Blau #215CAF · Petrol #007894 · Grün #627313 · Bronze #8E6713 · Rot #B7352D · Purpur #A30774 · Grau #6F6F6F
ETH = {"blau": "#215CAF", "petrol": "#007894", "gruen": "#627313", "bronze": "#8E6713", "rot": "#B7352D",
       "purpur": "#A30774", "grau": "#6F6F6F"}
C = {
    "bg": "#F3F5F8", "card": "#FFFFFF", "border": "#E1E5EB", "shadow": "#E7EBF0", "text": "#1A2433",
    "muted": ETH["grau"], "faint": "#A2A7AE", "row_alt": "#F7F9FB",
    # Seitenleiste: dunkles ETH-Blau
    "side": "#102C57", "side_hover": "#173A6E", "side_sel": "#1F4A88", "side_text": "#E7EEF8",
    "side_muted": "#93A7C6",
    "accent": ETH["blau"], "accent_dark": "#184885", "accent_light": "#E6EEF8",
    # Status-Farben: bewusst die gewohnten Standardfarben (grün/orange/gelb/rot), nicht die ETH-Töne
    "ok": "#1E8E5A", "ok_bg": "#E3F4EA",             # erledigt / bestanden: grün
    "bad": "#D93A3A", "bad_bg": "#FDECEC",           # überfällig / nicht bestanden: rot
    "warn": "#D9730D", "warn_bg": "#FFF1E0",         # in Arbeit: orange
    "soon": "#A86A00", "soon_bg": "#FFF5D6",         # in den nächsten 48 h fällig: gelb
    "skip": "#A2A7AE", "skip_bg": "#F0F2F5", "week_bg": "#E6EEF8",
}
# Farbe pro Fach (Index in der Fächerliste des Semesters): ETH-Palette und ihre 80-%-Töne
FACH_FARBEN = [ETH["blau"], ETH["petrol"], ETH["gruen"], ETH["bronze"], ETH["rot"], ETH["purpur"],
               "#4D7DBF", "#3393A9", "#81904A", "#6F6F6F"]

F = "Segoe UI"
FS = "Segoe UI Semibold"
FONT = FONT_B = FONT_S = FONT_XS = FONT_H1 = FONT_H2 = FONT_BIG = FONT_CAP = None


def init_fonts():
    global F, FS, FONT, FONT_B, FONT_S, FONT_XS, FONT_H1, FONT_H2, FONT_BIG, FONT_CAP
    fams = set(tkfont.families())
    F = "Segoe UI" if "Segoe UI" in fams else "TkDefaultFont"
    FS = "Segoe UI Semibold" if "Segoe UI Semibold" in fams else F
    FONT = (F, 10)
    FONT_B = (FS, 10)
    FONT_S = (F, 9)
    FONT_XS = (F, 8)
    FONT_CAP = (FS, 8)
    FONT_H1 = (FS, 21)
    FONT_H2 = (FS, 13)
    FONT_BIG = (FS, 22)


def tint(hex_color: str, amount: float) -> str:
    """Farbe mit Weiss mischen (amount 0..1 = Anteil Weiss)."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (int(c + (255 - c) * amount) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


CELL_STYLE = {  # Zustand -> (Hintergrund, Schrift, Text)
    "erledigt": ("ok_bg", "ok", "✓  Erledigt"),
    "entfaellt": ("skip_bg", "skip", "–  Entfällt"),
    "ueberfaellig": ("bad_bg", "bad", None),
    "bald": ("soon_bg", "soon", "⏰  Offen"),
    "in_arbeit": ("warn_bg", "warn", "◐  In Arbeit"),
    "offen": ("card", "muted", "○  Offen"),
}
STATUS_FARBE = {"ok": ("ok", "ok_bg"), "bad": ("bad", "bad_bg"), "offen": ("muted", "skip_bg")}


# ---------------------------------------------------------------- Zeichen-Hilfen
def rounded_rect(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


class ScrollFrame(tk.Frame):
    """Vertikal scrollbarer Bereich; Inhalt kommt in .inner. Das Mausrad scrollt den Bereich unter dem Zeiger."""

    def __init__(self, parent, bg=None, scrollbar=True):
        bg = bg or parent.cget("bg")
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.pack(side="left", fill="both", expand=True)
        if scrollbar:
            self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                     style="Thin.Vertical.TScrollbar")
            self.canvas.configure(yscrollcommand=self._sb_set)
        else:
            self.vsb = None
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        for w in (self, self.canvas, self.inner):
            w._scrollframe = self

    def _sb_set(self, lo, hi):
        # Scrollbar nur zeigen, wenn es etwas zu scrollen gibt
        if float(lo) <= 0 and float(hi) >= 1:
            self.vsb.pack_forget()
        elif not self.vsb.winfo_ismapped():
            self.vsb.pack(side="right", fill="y", before=self.canvas)
        self.vsb.set(lo, hi)

    def can_scroll(self) -> bool:
        return self.inner.winfo_height() > self.canvas.winfo_height() + 1

    def scroll(self, units: int):
        self.canvas.yview_scroll(units, "units")


class RoundCard(tk.Canvas):
    """Weisse Karte mit runden Ecken und leichtem Schatten; Inhalt in .inner."""

    def __init__(self, parent, padx=None, pady=None, fill=None, fill_height=False, radius=None, border=True):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, height=px(20))
        self.padx = px(20) if padx is None else padx
        self.pady = px(16) if pady is None else pady
        self.r = px(14) if radius is None else radius
        self.fill = fill or C["card"]
        self.border = border
        self.fill_height = fill_height
        self.sh = px(3)
        self.inner = tk.Frame(self, bg=self.fill)
        self._win = self.create_window(self.padx, self.pady, window=self.inner, anchor="nw")
        if not fill_height:
            self.inner.bind("<Configure>", self._fit)
        self.bind("<Configure>", self._redraw)

    def _fit(self, _e=None):
        h = self.inner.winfo_reqheight() + 2 * self.pady + self.sh
        if int(float(self.cget("height"))) != h:
            self.configure(height=h)

    def _redraw(self, _e=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        self.delete("bg")
        rounded_rect(self, 0, self.sh, w, h, self.r, fill=C["shadow"], outline="", tags="bg")
        rounded_rect(self, 0, 0, w - 1, h - self.sh, self.r, fill=self.fill,
                     outline=C["border"] if self.border else self.fill, tags="bg")
        self.tag_lower("bg")
        self.itemconfigure(self._win, width=max(1, w - 2 * self.padx))
        if self.fill_height:
            self.itemconfigure(self._win, height=max(1, h - 2 * self.pady - self.sh))


class Bar(tk.Canvas):
    """Abgerundeter Fortschrittsbalken."""

    def __init__(self, parent, frac=0.0, width=None, height=None, color=None, track=None):
        self.h = height or px(8)
        super().__init__(parent, width=width or px(160), height=self.h, bg=parent.cget("bg"),
                         highlightthickness=0, bd=0)
        self.frac, self.color, self.track = frac, color or C["accent"], track or C["border"]
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def set(self, frac, color=None):
        self.frac = frac
        if color:
            self.color = color
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() if self.winfo_width() > 1 else int(self.cget("width"))
        h = self.h
        r = h / 2
        self.create_line(r, r, max(r, w - r), r, width=h, capstyle="round", fill=self.track)
        f = max(0.0, min(1.0, self.frac))
        if f > 0:
            self.create_line(r, r, max(r + 0.5, r + (w - h) * f), r, width=h, capstyle="round", fill=self.color)


class Donut(tk.Canvas):
    """Ringdiagramm mit Text in der Mitte."""

    def __init__(self, parent, frac, size=None, thick=None, color=None, text="", sub=""):
        self.size = size or px(120)
        self.thick = thick or px(12)
        super().__init__(parent, width=self.size, height=self.size, bg=parent.cget("bg"),
                         highlightthickness=0, bd=0)
        self.color = color or C["accent"]
        self.set(frac, text, sub)

    def set(self, frac, text="", sub="", color=None):
        if color:
            self.color = color
        self.delete("all")
        s, t = self.size, self.thick
        m = t / 2 + 1
        self.create_oval(m, m, s - m, s - m, outline=C["border"], width=t)
        f = max(0.0, min(1.0, frac))
        if f >= 0.999:
            self.create_oval(m, m, s - m, s - m, outline=self.color, width=t)
        elif f > 0:
            self.create_arc(m, m, s - m, s - m, start=90, extent=-360 * f, style="arc", outline=self.color,
                            width=t)
        self.create_text(s / 2, s / 2 - (px(7) if sub else 0), text=text, font=(FS, 17 if len(text) < 6 else 13),
                         fill=C["text"])
        if sub:
            self.create_text(s / 2, s / 2 + px(14), text=sub, font=FONT_XS, fill=C["muted"])


class Pill(tk.Canvas):
    """Kleines abgerundetes Label (Status, Woche …)."""

    def __init__(self, parent, text, fg, bg, font=None):
        self.font = font or FONT_CAP
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0)
        self.set(text, fg, bg)

    def set(self, text, fg, bg):
        f = tkfont.Font(font=self.font)
        w = f.measure(text) + px(18)
        h = f.metrics("linespace") + px(6)
        self.configure(width=w, height=h)
        self.delete("all")
        rounded_rect(self, 0, 0, w, h, h / 2, fill=bg, outline="")
        self.create_text(w / 2, h / 2, text=text, fill=fg, font=self.font)


class TaskGrid(tk.Canvas):
    """Wochenraster aller Übungen als EINE Zeichenfläche.

    Früher war jede Zelle ein eigenes Label (über 200 Fensterchen) – das machte Seitenwechsel und
    Maximieren langsam. Hier wird alles gezeichnet; Klicks und Tooltips laufen über Koordinaten.
    """

    def __init__(self, parent, s, cw, fach_ids, on_click):
        self.s, self.cw, self.on_click = s, cw, on_click
        self.typen = model.typen(s)
        self.fach_ids = fach_ids
        self.col0, self.col1, self.colL = px(48), px(72), px(118)
        self.h1, self.h2, self.rowh, self.gap = px(32), px(30), px(36), px(2)
        height = self.h1 + self.h2 + px(6) + s["wochen"] * self.rowh
        super().__init__(parent, bg=C["card"], highlightthickness=0, bd=0, height=height)
        self.cells, self.hdrs, self.weeks = {}, {}, {}
        self._width = 0
        self._tip = None
        self._tip_job = None
        self._hover = None
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._click)
        self.bind("<Button-3>", self._click)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))

    # --- Geometrie
    def _cell_w(self):
        n = max(1, len(self.typen))
        return max(px(84), (self._width - self.col0 - self.col1 - self.colL) / n)

    def _x(self, k):
        return self.col0 + self.col1 + k * self._cell_w()

    def _y(self, w):
        return self.h1 + self.h2 + px(6) + (w - 1) * self.rowh

    def _hit(self, x, y):
        """-> ("cell", k, w) | ("hdr", k) | None"""
        n = len(self.typen)
        x0 = self.col0 + self.col1
        if not n or x < x0 or x >= x0 + n * self._cell_w():
            return None
        k = int((x - x0) // self._cell_w())
        if self.h1 <= y < self.h1 + self.h2:
            return ("hdr", k)
        top = self.h1 + self.h2 + px(6)
        if y >= top:
            w = int((y - top) // self.rowh) + 1
            if 1 <= w <= self.s["wochen"]:
                return ("cell", k, w)
        return None

    # --- Zeichnen
    def _on_configure(self, e):
        if e.width != self._width:
            self._width = e.width
            self.redraw()

    def redraw(self):
        self.delete("all")
        self.cells, self.hdrs, self.weeks = {}, {}, {}
        now = dt.datetime.now()
        s, g = self.s, self.gap
        cwid = self._cell_w()
        self.create_text(px(6), self.h1 + self.h2 - px(4), text="WOCHE", anchor="sw", fill=C["faint"], font=FONT_CAP)
        self.create_text(self.col0 + px(4), self.h1 + self.h2 - px(4), text="THEMEN AB", anchor="sw",
                         fill=C["faint"], font=FONT_CAP)
        xl = self._x(len(self.typen)) + px(14)
        self.create_text(xl, self.h1 + self.h2 - px(4), text="WOCHE %", anchor="sw", fill=C["faint"], font=FONT_CAP)
        # Fach-Bänder über den Übungen desselben Fachs
        i = 0
        while i < len(self.typen):
            fid = self.typen[i]["fach_id"]
            j = i
            while j < len(self.typen) and self.typen[j]["fach_id"] == fid:
                j += 1
            fach = model.find_fach(s, fid)
            farbe = FACH_FARBEN[(self.fach_ids.index(fid) if fid in self.fach_ids else 0) % len(FACH_FARBEN)]
            x0, x1 = self._x(i) + g, self._x(j) - g
            self.create_rectangle(x0, 0, x1, self.h1 - g, fill=tint(farbe, 0.86), width=0)
            self.create_rectangle(x0, 0, x1, px(3), fill=farbe, width=0)
            self.create_text((x0 + x1) / 2, (self.h1 + px(2)) / 2,
                             text=self._fit_text(fach["name"] if fach else "?", FONT_B, x1 - x0 - px(10)),
                             fill=farbe, font=FONT_B)
            i = j
        for k, typ in enumerate(self.typen):
            x0 = self._x(k) + g
            r = self.create_rectangle(x0, self.h1 + g, x0 + cwid - 2 * g, self.h1 + self.h2 - g, width=0,
                                      fill=C["card"])
            t = self.create_text(x0 + cwid / 2 - g, self.h1 + self.h2 / 2, font=FONT_S, fill=C["muted"])
            self.hdrs[typ["id"]] = (r, t)
            self.update_hdr(typ, now)
        # Wochenzeilen
        for w in range(1, s["wochen"] + 1):
            y = self._y(w)
            is_now = w == self.cw
            if is_now:
                rounded_rect(self, 0, y + g, self._width - 1, y + self.rowh - g, px(8), fill=C["week_bg"], outline="")
            self.create_text(self.col0 / 2, y + self.rowh / 2, text=str(w), font=FONT_B,
                             fill=C["accent"] if is_now else C["text"])
            self.create_text(self.col0 + self.col1 / 2, y + self.rowh / 2, text=f"{model.week_start(s, w):%d.%m.}",
                             font=FONT_S, fill=C["muted"])
            for k, typ in enumerate(self.typen):
                x0 = self._x(k) + g
                rect = rounded_rect(self, x0, y + g, x0 + cwid - 2 * g, y + self.rowh - g, px(6), width=1)
                txt = self.create_text(x0 + cwid / 2 - g, y + self.rowh / 2, font=FONT_S)
                self.cells[(typ["id"], w)] = (rect, txt)
                self.update_cell(typ, w, now)
            bx = xl
            track = self.create_line(bx + px(3), y + self.rowh / 2, bx + px(48), y + self.rowh / 2,
                                     width=px(6), capstyle="round", fill=C["border"])
            bar = self.create_line(bx + px(3), y + self.rowh / 2, bx + px(3), y + self.rowh / 2,
                                   width=px(6), capstyle="round", fill=C["accent"], state="hidden")
            pct = self.create_text(bx + px(58), y + self.rowh / 2, anchor="w", font=FONT_S, fill=C["muted"])
            self.weeks[w] = (track, bar, pct, bx, y)
            self.update_week(w, now)

    @staticmethod
    def _fit_text(text, font, max_w):
        """Text mit «…» kürzen, damit er in max_w Pixel passt (statt umzubrechen)."""
        f = tkfont.Font(font=font)
        if f.measure(text) <= max_w:
            return text
        while len(text) > 1 and f.measure(text + "…") > max_w:
            text = text[:-1]
        return text.rstrip() + "…"

    def update_cell(self, typ, w, now):
        ids = self.cells.get((typ["id"], w))
        if not ids:
            return
        rect, txt = ids
        state = model.cell_state(self.s, typ, w, now)
        bg, fg, text = CELL_STYLE[state]
        if text is None:
            st = model.get_status(self.s, typ["id"], w)
            text = "!  In Arbeit" if st == "in_arbeit" else "!  Offen"
        self.itemconfigure(rect, fill=C[bg], outline=C["border"] if state == "offen" else C[bg])
        self.itemconfigure(txt, text=text, fill=C[fg], font=FONT_B if state == "ueberfaellig" else FONT_S)

    def update_hdr(self, typ, now):
        ids = self.hdrs.get(typ["id"])
        if not ids:
            return
        r, t = ids
        soon = any(model.cell_state(self.s, typ, w, now) == "bald" for w in range(1, self.s["wochen"] + 1))
        self.itemconfigure(r, fill=C["soon_bg"] if soon else C["card"])
        self.itemconfigure(t, text=("⏰ " if soon else "") + typ["name"], fill=C["soon"] if soon else C["muted"])

    def update_week(self, w, now):
        if w not in self.weeks:
            return
        track, bar, pct, bx, y = self.weeks[w]
        q = model.task_stats(self.s, now, weeks=[w])["quote"]
        x1 = bx + px(3) + (px(45)) * q
        self.coords(bar, bx + px(3), y + self.rowh / 2, max(bx + px(3.5), x1), y + self.rowh / 2)
        self.itemconfigure(bar, state="normal" if q > 0 else "hidden", fill=C["ok"] if q >= 1 else C["accent"])
        self.itemconfigure(pct, text=f"{q:.0%}")

    # --- Maus
    def _click(self, e):
        hit = self._hit(e.x, e.y)
        self._set_hover(None)
        if hit and hit[0] == "cell":
            k, w = hit[1], hit[2]
            x0 = self._x(k) + self.gap
            self.on_click(self.typen[k], w, self.winfo_rootx() + int(x0),
                          self.winfo_rooty() + int(self._y(w) + self.rowh - self.gap))

    def _motion(self, e):
        hit = self._hit(e.x, e.y)
        self.configure(cursor="hand2" if hit and hit[0] == "cell" else "")
        if hit != self._hover:
            self._set_hover(hit)

    def _set_hover(self, hit):
        self._hover = hit
        if self._tip_job:
            self.after_cancel(self._tip_job)
            self._tip_job = None
        if self._tip:
            self._tip.destroy()
            self._tip = None
        if hit:
            self._tip_job = self.after(450, self._show_tip)

    def _show_tip(self):
        self._tip_job = None
        hit = self._hover
        if not hit or not self.winfo_exists():
            return
        typ = self.typen[hit[1]]
        if hit[0] == "hdr":
            fach = model.find_fach(self.s, typ["fach_id"])
            text = (f"{fach['name'] if fach else ''} · {typ['name']}\n"
                    f"Abgabe: Woche n+{typ['offset']}, {typ['tag']} {typ['zeit']}")
        else:
            fach = model.find_fach(self.s, typ["fach_id"])
            text = (f"{fach['name'] if fach else ''} · {typ['name']} · Woche {hit[2]}\n"
                    f"Frist: {model.fmt_dt(model.deadline(self.s, typ, hit[2]))}")
        x, y = self.winfo_pointerxy()
        self._tip = tk.Toplevel(self)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x + px(12)}+{y + px(16)}")
        tk.Label(self._tip, text=text, bg="#1B2438", fg="white", font=FONT_S, padx=px(9), pady=px(5),
                 justify="left").pack()


class Tooltip:
    def __init__(self, widget, text_fn):
        self.widget, self.text_fn, self.tip, self._job = widget, text_fn, None, None
        widget._tips = getattr(widget, "_tips", []) + [self]
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<Button>", self.hide, add="+")

    def _schedule(self, _e=None):
        self._job = self.widget.after(450, self.show)

    def show(self):
        self._job = None
        if not self.widget.winfo_exists():
            return
        # nur zeigen, wenn die Maus noch über dem Element ist (nicht über einem offenen Menü)
        under = self.widget.winfo_containing(*self.widget.winfo_pointerxy())
        if under is not self.widget:
            return
        text = self.text_fn()
        if not text:
            return
        x = self.widget.winfo_rootx() + px(8)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + px(4)
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=text, bg="#1B2438", fg="white", font=FONT_S, padx=px(9), pady=px(5),
                 justify="left").pack()

    def hide(self, _e=None):
        if self._job:
            self.widget.after_cancel(self._job)
            self._job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def button(parent, text, cmd, kind="primary") -> tk.Label:
    """Flacher Button (Label-basiert, damit er überall gleich aussieht)."""
    bg_parent = parent.cget("bg")
    colors = {
        "primary": (C["accent"], "white", C["accent_dark"]),
        "ghost": (bg_parent, C["accent"], C["accent_light"]),
        "danger": (bg_parent, C["bad"], C["bad_bg"]),
        "soft": (C["accent_light"], C["accent"], tint(C["accent"], 0.75)),
    }[kind]
    b = tk.Label(parent, text=text, bg=colors[0], fg=colors[1], font=FONT_B, padx=px(14), pady=px(6),
                 cursor="hand2")
    b.bind("<Button-1>", lambda e: cmd())
    b.bind("<Enter>", lambda e: b.configure(bg=colors[2]))
    b.bind("<Leave>", lambda e: b.configure(bg=colors[0]))
    return b


class StatTile(RoundCard):
    def __init__(self, parent, title, value="", sub="", color=None, small=False, bar=None, icon=""):
        super().__init__(parent, padx=px(18), pady=px(14))
        i = self.inner
        top = tk.Frame(i, bg=C["card"])
        top.pack(fill="x")
        tk.Label(top, text=title.upper(), bg=C["card"], fg=C["muted"], font=FONT_CAP).pack(side="left")
        if icon:
            tk.Label(top, text=icon, bg=C["card"], fg=C["faint"], font=(F, 11)).pack(side="right")
        self.v = tk.Label(i, text=value, bg=C["card"], fg=color or C["text"],
                          font=(FS, 15) if small else FONT_BIG, anchor="w")
        self.v.pack(fill="x", pady=(px(6), px(2)) if small else (px(2), 0))
        self.s = tk.Label(i, text=sub, bg=C["card"], fg=C["muted"], font=FONT_S, anchor="w", justify="left")
        self.s.pack(fill="x")
        self.bar = None
        if bar is not None:
            self.bar = Bar(i, bar, height=px(6))
            self.bar.pack(fill="x", pady=(px(8), 0))

    def set(self, value, sub="", color=None, bar=None):
        self.v.configure(text=value, fg=color or C["text"])
        self.s.configure(text=sub)
        if self.bar is not None and bar is not None:
            self.bar.set(bar)


# ---------------------------------------------------------------- Formular-Dialog
class FormDialog(tk.Toplevel):
    """fields: (key, label, kind, extra) mit kind in text|int|float|float_opt|choice|combo|check|date|time."""

    def __init__(self, parent, title, fields, values=None):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=C["card"], padx=px(24), pady=px(20))
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.fields = fields
        self.vars = {}
        values = values or {}
        tk.Label(self, text=title, bg=C["card"], fg=C["text"], font=FONT_H2).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, px(12)))
        for i, (key, label, kind, extra) in enumerate(fields, start=1):
            tk.Label(self, text=label, bg=C["card"], fg=C["muted"], font=FONT).grid(
                row=i, column=0, sticky="w", pady=px(5), padx=(0, px(16)))
            v = values.get(key)
            if kind == "check":
                var = tk.BooleanVar(value=bool(v))
                w = tk.Checkbutton(self, variable=var, bg=C["card"], activebackground=C["card"], bd=0)
            else:
                if kind == "date" and isinstance(v, str) and v:
                    v = model.parse_date(v).strftime("%d.%m.%Y")
                elif kind in ("float", "float_opt") and v is not None:
                    v = f"{v:g}"
                var = tk.StringVar(value="" if v is None else str(v))
                if kind == "choice":
                    w = ttk.Combobox(self, textvariable=var, values=extra, state="readonly", width=34)
                elif kind == "combo":
                    w = ttk.Combobox(self, textvariable=var, values=extra, width=34)
                else:
                    w = ttk.Entry(self, textvariable=var, width=36)
            w.grid(row=i, column=1, sticky="we" if kind != "check" else "w", pady=px(5))
            if kind in ("date", "time", "float_opt") and extra:
                tk.Label(self, text=extra, bg=C["card"], fg=C["faint"], font=FONT_S).grid(
                    row=i, column=2, sticky="w", padx=(px(8), 0))
            self.vars[key] = var
            if i == 1:
                w.focus_set()
        bar = tk.Frame(self, bg=C["card"])
        bar.grid(row=len(fields) + 1, column=0, columnspan=3, sticky="e", pady=(px(18), 0))
        button(bar, "Abbrechen", self.destroy, "ghost").pack(side="right", padx=(px(8), 0))
        button(bar, "Speichern", self._ok).pack(side="right")
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.wait_window()

    def _ok(self):
        out = {}
        for key, label, kind, extra in self.fields:
            raw = self.vars[key].get()
            if kind == "check":
                out[key] = bool(raw)
                continue
            raw = raw.strip()
            try:
                if kind in ("text", "choice", "combo"):
                    if kind != "combo" and not raw and key == "name":
                        raise ValueError("darf nicht leer sein")
                    out[key] = raw
                elif kind == "int":
                    out[key] = int(raw)
                elif kind == "float":
                    out[key] = float(raw.replace(",", "."))
                elif kind == "float_opt":
                    out[key] = float(raw.replace(",", ".")) if raw else None
                elif kind == "date":
                    out[key] = dt.datetime.strptime(raw, "%d.%m.%Y").date().isoformat()
                elif kind == "time":
                    t = dt.datetime.strptime(raw, "%H:%M")
                    out[key] = f"{t:%H:%M}"
            except ValueError:
                messagebox.showerror("Ungültige Eingabe", f"«{label}» ist nicht gültig.", parent=self)
                return
        self.result = out
        self.destroy()


class ChoiceDialog(tk.Toplevel):
    """Text plus mehrere Knöpfe. buttons: [(Beschriftung, Rückgabewert, Art)]; result = gewählter Wert."""

    def __init__(self, parent, title, text, buttons):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=C["card"], padx=px(24), pady=px(20))
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        tk.Label(self, text=title, bg=C["card"], fg=C["text"], font=FONT_H2, anchor="w").pack(fill="x")
        tk.Label(self, text=text, bg=C["card"], fg=C["text"], font=FONT, justify="left", anchor="w",
                 wraplength=px(560)).pack(fill="x", pady=(px(10), px(18)))
        bar = tk.Frame(self, bg=C["card"])
        bar.pack(fill="x")
        for label, value, kind in reversed(buttons):
            button(bar, label, lambda v=value: self._pick(v), kind).pack(side="right", padx=(px(8), 0))
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.wait_window()

    def _pick(self, value):
        self.result = value
        self.destroy()


WOCHENTAGE_LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


# ---------------------------------------------------------------- Haupt-App
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        global S
        S = max(1.0, self.winfo_fpixels("1i") / 96)
        init_fonts()
        self.title(APP_NAME)
        self._logo_img = None
        self._set_icons()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(px(1400), int(sw * 0.92)), min(px(900), int(sh * 0.88))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 3)}")
        self.minsize(min(px(1080), w), min(px(660), h))
        self.configure(bg=C["bg"])
        self._styles()
        self.data = model.load()
        self.page = ("overview", None)
        self._tabs = {}          # gewählter Tab pro Semesterseite
        self.refs = {}           # Verweise der gerade sichtbaren Seite (für Teil-Updates)
        self.pages = {}          # Seiten-Cache: key -> {"frame", "refs", "stale"}
        self._shown = None       # gerade sichtbarer Seiten-Frame
        self._side_frame = None  # gerade sichtbarer Seitenleisten-Inhalt
        self._nav = {}           # Seitenleisten-Einträge für die Markierung
        self._busy = False
        self._pending = False
        self._last_input = dt.datetime.now()
        self._live_label = None
        self._vorlage_state = ""  # Zusatztext zur Vorlage in der Seitenleiste
        self._pub_job = None

        self.sidebar = tk.Frame(self, bg=C["side"], width=px(250))
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.content = tk.Frame(self, bg=C["bg"])
        self.content.pack(side="left", fill="both", expand=True)
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button>", self._activity, add="+")
        self.bind_all("<Key>", self._activity, add="+")

        # anonyme Nutzungszählung + Live-Anzeige (nur für den Ersteller)
        self.tcfg = telemetry.load_config()
        self.hb = telemetry.Heartbeat(self.tcfg)
        self.admin_token = telemetry.admin_token() if telemetry.TELEMETRY_URL else None
        self._live = None  # letzte Zahlen vom Server
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.render()
        self.after(300_000, self._tick)
        first = not self.data["semester"] and not self.data.get("willkommen_erledigt")
        if first:
            self.after(300, self._first_start)
        if telemetry.TELEMETRY_URL:
            if self.tcfg["erlaubt"] is None:
                self.after(2500 if first else 800, self._ask_telemetry)
            else:
                self.hb.start()
        if self.admin_token:
            self.after(500, self._poll_live)

        # Studiengang-Vorlage: abonnieren (alle) bzw. automatisch veröffentlichen (Ersteller)
        if telemetry.TELEMETRY_URL:
            if self.data.get("abo") and not self.admin_token:
                self.after(1500, self._sync_vorlage)
            if self.admin_token and self.data.get("vorlage_pub"):
                self.after(3000, self._auto_publish)

    # ------------------------------------------------------------ Grundlagen
    def _set_icons(self):
        """Logo für Fenster, Taskleiste (Alt+Tab) und Seitenleiste."""
        try:
            imgs = [tk.PhotoImage(file=str(ASSETS / f"polytracker-{s}.png")) for s in (256, 64, 32)]
            self.iconphoto(True, *imgs)
            self._icon_imgs = imgs  # Referenz halten, sonst räumt Python die Bilder weg
            ico = ASSETS / "polytracker.ico"
            if ico.exists():
                # .ico direkt am Fenster: daraus nimmt Windows das grosse Symbol für die Taskleiste
                self.iconbitmap(str(ico))
                self.iconbitmap(default=str(ico))
            # Seitenleiste: passende Grösse wählen (64 px bei hoher Skalierung, sonst 32 px)
            self._logo_img = imgs[1] if S >= 1.4 else imgs[2]
        except (tk.TclError, OSError):
            self._logo_img = None

    def _styles(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", font=FONT, background=C["bg"])
        st.configure("Treeview", rowheight=px(34), font=FONT, background=C["card"], fieldbackground=C["card"],
                     foreground=C["text"], bordercolor=C["card"], borderwidth=0, relief="flat")
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Treeview.Heading", font=FONT_CAP, background=C["card"], foreground=C["muted"],
                     relief="flat", borderwidth=0, padding=(px(6), px(8)))
        st.map("Treeview.Heading", background=[("active", C["card"])])
        st.map("Treeview", background=[("selected", C["accent_light"])], foreground=[("selected", C["text"])])
        st.configure("Thin.Vertical.TScrollbar", gripcount=0, background="#D3D9E5", troughcolor=C["bg"],
                     bordercolor=C["bg"], lightcolor="#D3D9E5", darkcolor="#D3D9E5", arrowsize=0,
                     width=px(8))
        st.layout("Thin.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        st.map("Thin.Vertical.TScrollbar", background=[("active", "#B9C1D1")])
        st.configure("TEntry", padding=px(5), fieldbackground="white", bordercolor=C["border"],
                     lightcolor=C["border"])
        st.configure("TCombobox", padding=px(5), bordercolor=C["border"], lightcolor=C["border"])

    def _on_wheel(self, e):
        """Scrollt den Bereich unter dem Mauszeiger (innerster scrollbarer zuerst)."""
        self._activity()
        w = self.winfo_containing(e.x_root, e.y_root)
        units = int(-e.delta / 120) * 3
        while w is not None:
            if isinstance(w, (ttk.Treeview, tk.Listbox, ttk.Combobox)):
                return
            sf = getattr(w, "_scrollframe", None)
            if sf is not None and sf.can_scroll():
                sf.scroll(units)
                return
            w = w.master

    def _activity(self, _e=None):
        self._last_input = dt.datetime.now()

    def save(self, rerender=True):
        model.save(self.data)
        if self.admin_token and self.data.get("vorlage_pub"):
            # Ersteller: Änderungen an Fächern/Übungen ein paar Sekunden später automatisch teilen
            if self._pub_job:
                self.after_cancel(self._pub_job)
            self._pub_job = self.after(4000, self._auto_publish)
        if rerender:
            self.render()

    def _tick(self):
        # Fristen/Farben hängen von der Uhrzeit ab: Seiten als veraltet markieren und die sichtbare
        # nur neu aufbauen, wenn seit einer Minute niemand etwas tut und kein Dialog offen ist
        idle = dt.datetime.now() - self._last_input > dt.timedelta(minutes=1)
        if idle and not any(isinstance(w, tk.Toplevel) for w in self.winfo_children()):
            self.render()
        else:
            self._mark_stale(keep=self.page)
        self.after(300_000, self._tick)

    def sem_by_id(self, sid):
        return next((s for s in self.data["semester"] if s["id"] == sid), None)

    def go(self, kind, sid=None):
        self.page = (kind, sid)
        self.render(full=False)

    # ------------------------------------------------------------ Seiten-Cache & ruhiger Wechsel
    def _mark_stale(self, keep=None, only=None):
        for key, entry in self.pages.items():
            if key == keep:
                continue
            if only is None or key in only:
                entry["stale"] = True

    def render(self, full=True):
        """Zeigt die aktuelle Seite. full=True: Daten haben sich geändert -> alles neu (unsichtbar) aufbauen."""
        if self._busy:
            self._pending = True
            return
        self._busy = True
        try:
            if full:
                # Seiten gelöschter Semester entsorgen, den Rest als veraltet markieren
                for key in [k for k in self.pages if k[0] == "semester" and not self.sem_by_id(k[1])]:
                    entry = self.pages.pop(key)
                    if entry["frame"] is not self._shown:
                        entry["frame"].destroy()
                self._mark_stale()
                self._rebuild_sidebar()
            self._show_page()
        finally:
            self._busy = False
        if self._pending:
            self._pending = False
            self.after_idle(lambda: self.render(full=False))

    def _build_page(self, key, frame):
        kind, sid = key
        if kind == "semester":
            self._render_semester(frame, self.sem_by_id(sid))
        elif kind == "archiv":
            self._render_archiv(frame)
        else:
            self._render_overview(frame)

    def _show_page(self):
        kind, sid = self.page
        if kind == "semester" and not self.sem_by_id(sid):
            self.page = ("overview", None)
        key = self.page
        entry = self.pages.get(key)
        if entry is None or entry["stale"]:
            # Scroll-Positionen der alten Version merken
            scroll = {}
            if entry:
                for name, sf in entry["refs"].get("scroll", {}).items():
                    try:
                        scroll[name] = sf.canvas.yview()[0]
                    except tk.TclError:
                        pass
            self.configure(cursor="watch")
            frame = tk.Frame(self.content, bg=C["bg"])
            self.refs = {"scroll": {}}
            self._build_page(key, frame)
            new = {"frame": frame, "refs": self.refs, "stale": False}
            self._swap(self.content, frame, "_shown", scroll={n: (self.refs["scroll"].get(n), p)
                                                               for n, p in scroll.items()})
            if entry and entry["frame"] is not frame:
                entry["frame"].destroy()
            self.pages[key] = new
            self.configure(cursor="")
            self._schedule_prebuild()
        else:
            self.refs = entry["refs"]
            self._swap(self.content, entry["frame"], "_shown")
        self._select_nav(key)

    # Nicht sichtbare Seiten/Tabs werden ausserhalb des sichtbaren Bereichs «geparkt»: Sie bleiben fertig
    # aufgebaut (schneller Wechsel), überlappen aber nie die sichtbare Seite. Übereinanderliegende
    # Fenster zeichnet Tk unter Windows nicht zuverlässig (Reste der anderen Seite schimmern durch).
    OFF = -30000

    def _swap(self, container, frame, attr, scroll=None):
        """Neue Seite geparkt fertig auslegen, dann mit eingefrorener Anzeige austauschen und einmal zeichnen."""
        old = getattr(self, attr)
        if old is frame:
            return
        if frame.winfo_manager() != "place":
            self._park(frame, container)
            self.update()  # Layout + Zeichnen der Karten/Balken passiert geparkt, also unsichtbar
        for sf, pos in (scroll or {}).values():
            if sf is not None and pos:
                sf.canvas.yview_moveto(pos)
        with self._frozen(container):
            if old is not None and old.winfo_exists():
                self._park(old, container)
            frame.place_configure(x=0, relwidth=1, relheight=1, width=0, height=0)
            self.update()  # Grösse anpassen + Karten neu zeichnen, solange die Anzeige eingefroren ist
        setattr(self, attr, frame)

    def _park(self, frame, container):
        """Frame unsichtbar parken – mit fester Grösse, damit er beim Vergrössern des Fensters nicht
        jedes Mal mit ausgelegt werden muss (das machte Maximieren langsam)."""
        w = max(container.winfo_width(), 1)
        h = max(container.winfo_height(), 1)
        frame.place(in_=container, x=self.OFF, y=0, relwidth=0, relheight=0, width=w, height=h)

    MAX_W = 1480  # maximale Inhaltsbreite (vor Skalierung); breiter wird zentriert

    def _center(self, page, root, pad=32):
        """Inhalt im Vollbild nicht endlos in die Breite ziehen, sondern zentrieren."""
        last = {"side": px(pad)}

        def fit(e):
            if e.widget is not page:
                return
            side = max(px(pad), (e.width - px(self.MAX_W)) // 2)
            if side != last["side"] and root.winfo_exists():
                last["side"] = side
                root.pack_configure(padx=side)
        page.bind("<Configure>", fit, add="+")

    def _frozen(self, widget):
        """Kontext: Anzeige eines Bereichs einfrieren und danach in einem Zug neu zeichnen (Windows)."""
        app = self

        class _Freeze:
            def __enter__(self_):
                app._set_redraw(widget, False)

            def __exit__(self_, *exc):
                app._set_redraw(widget, True)
                return False

        return _Freeze()

    @staticmethod
    def _set_redraw(widget, on):
        try:
            import ctypes
            hwnd = widget.winfo_id()
            ctypes.windll.user32.SendMessageW(hwnd, 0x000B, 1 if on else 0, 0)  # WM_SETREDRAW
            if on:
                RDW_INVALIDATE, RDW_ERASE, RDW_ALLCHILDREN, RDW_UPDATENOW = 0x1, 0x4, 0x80, 0x100
                ctypes.windll.user32.RedrawWindow(hwnd, None, None,
                                                  RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW)
        except Exception:  # noqa: BLE001  (nicht Windows)
            pass

    def _page_keys(self):
        keys = [("overview", None)] + [("semester", s["id"]) for s in model.active_semester(self.data)]
        keys += [("archiv", None)] + [("semester", s["id"]) for s in model.archived_semester(self.data)]
        return keys

    def _schedule_prebuild(self, delay=1500):
        job = getattr(self, "_prebuild_job", None)
        if job:
            self.after_cancel(job)
        self._prebuild_job = self.after(delay, self._prebuild)

    def _prebuild(self):
        """Im Leerlauf fehlende/veraltete Seiten verdeckt vorbereiten, damit Wechsel sofort gehen."""
        self._prebuild_job = None
        idle = dt.datetime.now() - self._last_input > dt.timedelta(seconds=1.5)
        if self._busy or not idle or any(isinstance(w, tk.Toplevel) for w in self.winfo_children()):
            self._schedule_prebuild(1000)
            return
        for key in self._page_keys():
            entry = self.pages.get(key)
            if key == self.page or (entry is not None and not entry["stale"]):
                continue
            self._busy = True
            cur_refs = self.refs
            try:
                frame = tk.Frame(self.content, bg=C["bg"])
                self.refs = {"scroll": {}}
                self._build_page(key, frame)
                new = {"frame": frame, "refs": self.refs, "stale": False}
                self._park(frame, self.content)
                self.update_idletasks()
                if entry:
                    entry["frame"].destroy()
                self.pages[key] = new
            finally:
                self.refs = cur_refs
                self._busy = False
            self._schedule_prebuild(300)  # nächste Seite etwas später
            return

    # ------------------------------------------------------------ Sidebar
    def _select_nav(self, key):
        for k, (ind, ws, l1) in self._nav.items():
            sel = k == key
            bg = C["side_sel"] if sel else C["side"]
            for w in ws:
                w.configure(bg=bg)
            ind.configure(bg=C["accent"] if sel else C["side"])
            l1.configure(fg="white" if sel else C["side_text"], font=FONT_B if sel else FONT)

    def _rebuild_sidebar(self):
        old = self._side_frame
        frame = tk.Frame(self.sidebar, bg=C["side"])
        self._nav = {}
        self._render_sidebar(frame)
        self._swap(self.sidebar, frame, "_side_frame")
        if old is not None and old.winfo_exists():
            old.destroy()

    def _render_sidebar(self, parent):
        self.side_parent = parent
        logo = tk.Frame(parent, bg=C["side"])
        logo.pack(fill="x", padx=px(22), pady=(px(26), px(22)))
        if self._logo_img is not None:
            tk.Label(logo, image=self._logo_img, bg=C["side"], bd=0).pack(side="left")
        box = tk.Frame(logo, bg=C["side"])
        box.pack(side="left", padx=(px(12), 0))
        tk.Label(box, text=APP_NAME, bg=C["side"], fg="white", font=(FS, 15), anchor="w").pack(fill="x")
        tk.Label(box, text="Studium im Griff · ETH", bg=C["side"], fg=C["side_muted"], font=FONT_XS,
                 anchor="w").pack(fill="x")

        def nav(text, kind, sid=None, sub=""):
            key = (kind, sid)
            row = tk.Frame(parent, bg=C["side"], cursor="hand2")
            row.pack(fill="x", padx=(0, px(12)), pady=1)
            ind = tk.Frame(row, bg=C["side"], width=px(4))
            ind.pack(side="left", fill="y")
            f = tk.Frame(row, bg=C["side"])
            f.pack(side="left", fill="x", expand=True, padx=(px(8), 0))
            l1 = tk.Label(f, text=text, bg=C["side"], fg=C["side_text"], font=FONT, anchor="w")
            l1.pack(fill="x", padx=px(12), pady=(px(7), 0 if sub else px(7)))
            widgets = [f, l1]
            if sub:
                l2 = tk.Label(f, text=sub, bg=C["side"], fg=C["side_muted"], font=FONT_XS, anchor="w")
                l2.pack(fill="x", padx=px(12), pady=(0, px(7)))
                widgets.append(l2)
            for w in widgets + [row, ind]:
                w.bind("<Button-1>", lambda e: self.go(kind, sid))

            def hover(on, ws=widgets):
                if self.page == key:  # die markierte Seite behält ihre Farbe
                    return
                for x in ws:
                    x.configure(bg=C["side_hover"] if on else C["side"])

            for w in widgets:
                w.bind("<Enter>", lambda e: hover(True))
                w.bind("<Leave>", lambda e: hover(False))
            self._nav[key] = (ind, widgets, l1)

        nav("⌂   Übersicht", "overview")
        tk.Label(parent, text="SEMESTER", bg=C["side"], fg=C["side_muted"], font=FONT_CAP,
                 anchor="w").pack(fill="x", padx=px(24), pady=(px(20), px(6)))
        summ = model.kp_summary(self.data)
        for s in model.active_semester(self.data):
            ps = summ["per_sem"][s["id"]]
            nav(s["name"], "semester", s["id"],
                f"{model.start_label(s)}  ·  {model.fmt_kp(ps['erworben'])}/{model.fmt_kp(ps['moeglich'])} KP")
        add = tk.Label(parent, text="＋  Semester hinzufügen", bg=C["side"], fg=C["side_muted"], font=FONT,
                       anchor="w", cursor="hand2")
        add.pack(fill="x", padx=px(24), pady=(px(10), 0))
        add.bind("<Button-1>", lambda e: self.add_semester())
        add.bind("<Enter>", lambda e: add.configure(fg="white"))
        add.bind("<Leave>", lambda e: add.configure(fg=C["side_muted"]))

        # Archiv-Ordner: immer sichtbar, darunter die abgeschlossenen Semester
        archiv = model.archived_semester(self.data)
        tk.Label(parent, text="ARCHIV", bg=C["side"], fg=C["side_muted"], font=FONT_CAP,
                 anchor="w").pack(fill="x", padx=px(24), pady=(px(20), px(6)))
        nav(f"{'▾' if archiv else '▸'}   🗀  Abgeschlossen ({len(archiv)})", "archiv")
        for s in archiv:
            ps = summ["per_sem"][s["id"]]
            schnitt = model.sem_schnitt(s)
            nav("      " + s["name"], "semester", s["id"],
                "      " + f"{model.fmt_kp(ps['erworben'])} KP" + (f"  ·  Ø {schnitt:.2f}" if schnitt else ""))

        bottom = tk.Frame(parent, bg=C["side"])
        bottom.pack(side="bottom", fill="x", padx=px(24), pady=px(18))
        items = []
        if telemetry.TELEMETRY_URL:
            if self.admin_token:
                pub = self.data.get("vorlage_pub")
                txt = (f"⇪  Vorlage geteilt · v{pub.get('version', '?')}{self._vorlage_state}" if pub
                       else "⇪  Als Vorlage teilen …")
                items.append((txt, self.manage_publish))
            elif self.data.get("abo"):
                abo = self.data["abo"]
                items.append((f"⟳  Vorlage · v{abo.get('version', '?')}{self._vorlage_state}", self.manage_abo))
            else:
                items.append(("⇣  Studiengang-Vorlage …", self.subscribe_dialog))
        items += [("⇪  Aus Excel importieren …", self.import_excel),
                  ("↺  Neu beginnen (ohne Daten) …", self.reset_data),
                  ("▤  Daten-Ordner öffnen", self.open_data_dir)]
        if telemetry.TELEMETRY_URL:
            on = self.tcfg.get("erlaubt") is True
            items.append((f"{'◉' if on else '○'}  Anonyme Zählung: {'an' if on else 'aus'}", self.toggle_telemetry))
        for text, cmd in items:
            l = tk.Label(bottom, text=text, bg=C["side"], fg=C["side_muted"], font=FONT_S, anchor="w",
                         cursor="hand2")
            l.pack(fill="x", pady=px(3))
            l.bind("<Button-1>", lambda e, c=cmd: c())
            l.bind("<Enter>", lambda e, w=l: w.configure(fg="white"))
            l.bind("<Leave>", lambda e, w=l: w.configure(fg=C["side_muted"]))

    # ------------------------------------------------------------ Übersicht
    def _totals(self, now):
        tot = {"total": 0, "erledigt": 0, "ueberfaellig": 0, "bald": 0}
        for s in model.active_semester(self.data):
            st = model.task_stats(s, now)
            for k in tot:
                tot[k] += st[k]
        return tot

    def _render_overview(self, parent):
        now = dt.datetime.now()
        root = tk.Frame(parent, bg=C["bg"])
        root.pack(fill="both", expand=True, padx=px(32), pady=(px(26), px(20)))
        self._center(parent, root)

        head = tk.Frame(root, bg=C["bg"])
        head.pack(fill="x")
        left = tk.Frame(head, bg=C["bg"])
        left.pack(side="left")
        today = dt.date.today()
        tk.Label(left, text=f"{WOCHENTAGE_LANG[today.weekday()]}, {today.day}. {MONATE[today.month - 1]} "
                            f"{today.year}", bg=C["bg"], fg=C["muted"], font=FONT).pack(anchor="w")
        tk.Label(left, text="Übersicht", bg=C["bg"], fg=C["text"], font=FONT_H1).pack(anchor="w")
        button(head, "✎  Studiengang", self.edit_studiengang, "ghost").pack(side="right", anchor="s")
        if self.admin_token:
            # Nur sichtbar mit admin.json (Ersteller)
            live = tk.Label(head, bg=C["ok_bg"], fg=C["ok"], font=FONT_B, padx=px(12), pady=px(6), cursor="hand2")
            live.pack(side="right", anchor="s", padx=(0, px(10)))
            live.bind("<Button-1>", lambda e: self._poll_live(once=True))
            Tooltip(live, lambda: "Nur du siehst diese Zahl (Admin-Schlüssel in admin.json).\n"
                                  "Klick = sofort aktualisieren")
            self._live_label = live
            self._show_live()

        # --- Kennzahlen
        summ = model.kp_summary(self.data)
        tot = self._totals(now)
        tiles = tk.Frame(root, bg=C["bg"])
        tiles.pack(fill="x", pady=(px(18), 0))
        tiles.columnconfigure(0, weight=2, uniform="t")
        for i in (1, 2, 3):
            tiles.columnconfigure(i, weight=1, uniform="t")

        hero = RoundCard(tiles, padx=px(22), pady=px(16))
        hero.grid(row=0, column=0, sticky="nsew", padx=(0, px(14)))
        ziel = float(self.data["ziel_kp"] or 1)
        Donut(hero.inner, summ["erworben"] / ziel, size=px(104), thick=px(11), color=C["ok"],
              text=f"{summ['erworben'] / ziel:.0%}", sub="erworben").pack(side="left")
        info = tk.Frame(hero.inner, bg=C["card"])
        info.pack(side="left", fill="both", expand=True, padx=(px(20), 0))
        tk.Label(info, text="ECTS-PUNKTE", bg=C["card"], fg=C["muted"], font=FONT_CAP).pack(anchor="w")
        row = tk.Frame(info, bg=C["card"])
        row.pack(anchor="w")
        tk.Label(row, text=model.fmt_kp(summ["erworben"]), bg=C["card"], fg=C["text"], font=FONT_BIG).pack(
            side="left")
        tk.Label(row, text=f" / {model.fmt_kp(ziel)} KP", bg=C["card"], fg=C["muted"], font=(FS, 13)).pack(
            side="left", anchor="s", pady=(0, px(5)))
        tk.Label(info, text=self.data["studiengang"], bg=C["card"], fg=C["muted"], font=FONT_S).pack(anchor="w")
        tk.Label(info, text=f"{model.fmt_kp(summ['moeglich'])} KP in deinen Semestern geplant", bg=C["card"],
                 fg=C["muted"], font=FONT_S).pack(anchor="w")

        schnitt = summ["schnitt"]
        StatTile(tiles, "Gesamtschnitt", model.fmt_note(schnitt) if schnitt else "–",
                 f"gewichtet über {model.fmt_kp(summ['benotete_kp'])} benotete KP" if schnitt
                 else "noch keine Noten eingetragen",
                 C["ok"] if schnitt and schnitt >= 4 else (C["bad"] if schnitt else C["text"]), icon="★").grid(
            row=0, column=1, sticky="nsew", padx=px(7))
        t_done = StatTile(tiles, "Aufgaben erledigt", "", "", bar=0, icon="✓")
        t_done.grid(row=0, column=2, sticky="nsew", padx=px(7))
        t_over = StatTile(tiles, "Überfällig", "", "", icon="!")
        t_over.grid(row=0, column=3, sticky="nsew", padx=(px(14), 0))
        self.refs["tiles"] = (t_done, t_over)
        self._update_overview_tiles(tot)

        # --- zwei Spalten mit je eigenem Scrollbereich
        body = tk.Frame(root, bg=C["bg"])
        body.pack(fill="both", expand=True, pady=(px(22), 0))
        body.columnconfigure(0, weight=3, uniform="b")
        body.columnconfigure(1, weight=2, uniform="b")
        body.rowconfigure(1, weight=1)

        tk.Label(body, text="Semester", bg=C["bg"], fg=C["text"], font=FONT_H2).grid(
            row=0, column=0, sticky="w", pady=(0, px(10)))
        sf_l = ScrollFrame(body)
        sf_l.grid(row=1, column=0, sticky="nsew", padx=(0, px(18)))
        self.refs["scroll"]["sem"] = sf_l
        self.refs["semcards"] = {}
        aktiv = model.active_semester(self.data)
        if not aktiv:
            tk.Label(sf_l.inner, text="Keine aktiven Semester. Links «Semester hinzufügen» oder aus Excel importieren.",
                     bg=C["bg"], fg=C["muted"], font=FONT).pack(anchor="w")
        for s in aktiv:
            self._semester_card(sf_l.inner, s, summ, now)
        archiv = model.archived_semester(self.data)
        if archiv:
            a = RoundCard(sf_l.inner, padx=px(20), pady=px(12), fill=C["skip_bg"])
            a.pack(fill="x", pady=(0, px(14)), padx=(0, px(4)))
            kp_a = sum(summ["per_sem"][s["id"]]["erworben"] for s in archiv)
            tk.Label(a.inner, text=f"🗀  Archiv: {len(archiv)} abgeschlossene"
                                   f" Semester  ·  {model.fmt_kp(kp_a)} KP", bg=C["skip_bg"], fg=C["text"],
                     font=FONT_B).pack(side="left")
            button(a.inner, "Ansehen  ›", lambda: self.go("archiv"), "ghost").pack(side="right")

        hdr = tk.Frame(body, bg=C["bg"])
        hdr.grid(row=0, column=1, sticky="we", pady=(0, px(10)))
        tk.Label(hdr, text="Abgaben", bg=C["bg"], fg=C["text"], font=FONT_H2).pack(side="left")
        panel = RoundCard(body, padx=px(6), pady=px(8), fill_height=True)
        panel.grid(row=1, column=1, sticky="nsew")
        sf_r = ScrollFrame(panel.inner)
        sf_r.pack(fill="both", expand=True)
        self.refs["scroll"]["tasks"] = sf_r
        self._fill_upcoming(sf_r.inner, now)

    def _update_overview_tiles(self, tot):
        t_done, t_over = self.refs["tiles"]
        q = tot["erledigt"] / tot["total"] if tot["total"] else 0
        t_done.set(f"{tot['erledigt']} / {tot['total']}", f"{q:.0%} aller Übungen", bar=q)
        t_over.set(str(tot["ueberfaellig"]),
                   f"{tot['bald']} in den nächsten 48 h fällig" if tot["bald"] else
                   ("Frist verpasst, nachholen" if tot["ueberfaellig"] else "alles im Griff"),
                   C["bad"] if tot["ueberfaellig"] else C["ok"])

    def _semester_card(self, parent, s, summ, now):
        c = RoundCard(parent)
        c.pack(fill="x", pady=(0, px(14)), padx=(0, px(4)))
        i = c.inner
        top = tk.Frame(i, bg=C["card"])
        top.pack(fill="x")
        title = tk.Label(top, text=s["name"], bg=C["card"], fg=C["text"], font=FONT_H2, cursor="hand2")
        title.pack(side="left")
        title.bind("<Button-1>", lambda e: self.go("semester", s["id"]))
        cw = model.current_week(s)
        active = 1 <= cw <= s["wochen"]
        Pill(top, model.start_label(s), C["accent"] if active else C["muted"],
             C["accent_light"] if active else C["skip_bg"]).pack(side="left", padx=(px(10), 0))
        button(top, "Öffnen  ›", lambda: self.go("semester", s["id"]), "ghost").pack(side="right")
        if model.noten_vollstaendig(s):
            button(top, "✓  Abschliessen", lambda: self.finish_semester(s), "soft").pack(side="right",
                                                                                     padx=(0, px(6)))

        ps = summ["per_sem"][s["id"]]
        st = model.task_stats(s, now)
        stats = tk.Frame(i, bg=C["card"])
        stats.pack(fill="x", pady=(px(12), px(12)))
        stats.columnconfigure(0, weight=1, uniform="s")
        stats.columnconfigure(1, weight=1, uniform="s")
        kpf = tk.Frame(stats, bg=C["card"])
        kpf.grid(row=0, column=0, sticky="we", padx=(0, px(16)))
        tk.Label(kpf, text=f"{model.fmt_kp(ps['erworben'])} / {model.fmt_kp(ps['moeglich'])} KP",
                 bg=C["card"], fg=C["text"], font=FONT_B).pack(anchor="w")
        Bar(kpf, ps["erworben"] / ps["moeglich"] if ps["moeglich"] else 0, height=px(6), color=C["ok"]).pack(
            fill="x", pady=(px(4), 0))
        if st["total"]:
            tf = tk.Frame(stats, bg=C["card"])
            tf.grid(row=0, column=1, sticky="we")
            lab = tk.Label(tf, bg=C["card"], font=FONT_B, anchor="w")
            lab.pack(fill="x")
            bar = Bar(tf, st["quote"], height=px(6))
            bar.pack(fill="x", pady=(px(4), 0))
            self.refs["semcards"][s["id"]] = (lab, bar)
            self._update_semcard(s, now)

        if not model.faecher(s):
            tk.Label(i, text="Noch keine Fächer.", bg=C["card"], fg=C["muted"], font=FONT_S).pack(anchor="w")
            return
        tbl = tk.Frame(i, bg=C["card"])
        tbl.pack(fill="x")
        tbl.columnconfigure(1, weight=1)
        for col, txt in ((1, "FACH"), (2, "KP"), (3, "NOTE"), (4, "STATUS")):
            tk.Label(tbl, text=txt, bg=C["card"], fg=C["faint"], font=FONT_CAP,
                     anchor="w" if col in (1, 4) else "e").grid(row=0, column=col, sticky="we",
                                                                 padx=(0, px(14)), pady=(0, px(4)))
        for r, f in enumerate(model.faecher(s), start=1):
            res = model.fach_result(f, summ["blocks"])
            dot = tk.Canvas(tbl, width=px(8), height=px(8), bg=C["card"], highlightthickness=0)
            dot.create_oval(0, 0, px(8), px(8), fill=FACH_FARBEN[(r - 1) % len(FACH_FARBEN)], outline="")
            dot.grid(row=r, column=0, padx=(0, px(10)))
            tk.Label(tbl, text=f["name"], bg=C["card"], fg=C["text"], font=FONT, anchor="w").grid(
                row=r, column=1, sticky="we", pady=px(3))
            tk.Label(tbl, text=model.fmt_kp(f["kp"]), bg=C["card"], fg=C["muted"], font=FONT, anchor="e").grid(
                row=r, column=2, sticky="e", padx=(0, px(14)))
            tk.Label(tbl, text=res["note"], bg=C["card"], fg=C["text"], font=FONT_B, anchor="e").grid(
                row=r, column=3, sticky="e", padx=(0, px(14)))
            fg, bg = STATUS_FARBE[res["farbe"]]
            Pill(tbl, res["status"], C[fg], C[bg]).grid(row=r, column=4, sticky="w")

    def _update_semcard(self, s, now):
        ref = self.refs.get("semcards", {}).get(s["id"])
        if not ref:
            return
        lab, bar = ref
        st = model.task_stats(s, now)
        txt = f"Aufgaben {st['erledigt']}/{st['total']}"
        if st["ueberfaellig"]:
            txt += f"  ·  {st['ueberfaellig']} überfällig"
        lab.configure(text=txt, fg=C["bad"] if st["ueberfaellig"] else C["text"])
        bar.set(st["quote"])

    def _fill_upcoming(self, parent, now):
        tasks = model.open_tasks(self.data, now, days_ahead=7)
        over = sorted([t for t in tasks if t["ueberfaellig"]], key=lambda t: t["frist"], reverse=True)
        soon = [t for t in tasks if not t["ueberfaellig"]]
        self.refs["sections"] = {}
        if not tasks:
            tk.Label(parent, text="Nichts offen in den nächsten 7 Tagen 🎉", bg=C["card"], fg=C["ok"],
                     font=FONT, pady=px(16)).pack(padx=px(14), anchor="w")
            return
        for key, title, items, color in (("soon", "Nächste 7 Tage", soon, C["accent"]),
                                         ("over", "Überfällig", over, C["bad"])):
            if not items:
                continue
            h = tk.Frame(parent, bg=C["card"])
            h.pack(fill="x", padx=px(14), pady=(px(10), px(4)))
            tk.Label(h, text=title.upper(), bg=C["card"], fg=color, font=FONT_CAP).pack(side="left")
            cnt = Pill(h, str(len(items)), color, tint(color, 0.88))
            cnt.pack(side="left", padx=(px(8), 0))
            self.refs["sections"][key] = [cnt, len(items), color, h]
            for t in items:
                self._task_row(parent, t, now, key)

    def _task_row(self, parent, t, now, section):
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", padx=px(8), pady=1)
        over = t["ueberfaellig"]
        bald = not over and t["frist"] <= now + dt.timedelta(hours=48)
        col = C["bad"] if over else (C["soon"] if bald else C["accent"])
        date = tk.Canvas(row, width=px(52), height=px(46), bg=C["card"], highlightthickness=0)
        rounded_rect(date, 0, 0, px(52), px(46), px(10), fill=tint(col, 0.9), outline="")
        date.create_text(px(26), px(15), text=model.TAGE[t["frist"].weekday()].upper(), fill=col, font=FONT_CAP)
        date.create_text(px(26), px(31), text=f"{t['frist']:%d.%m.}", fill=col, font=(FS, 10))
        date.pack(side="left", padx=(px(6), px(12)), pady=px(5))
        box = tk.Frame(row, bg=C["card"])
        box.pack(side="left", fill="x", expand=True)
        fach = t["fach"]["name"] if t["fach"] else "?"
        tk.Label(box, text=f"{fach} · {t['typ']['name']}", bg=C["card"], fg=C["text"], font=FONT_B,
                 anchor="w").pack(fill="x")
        sub = f"Woche {t['woche']}  ·  fällig {t['frist']:%H:%M}"
        if t["status"] == "in_arbeit":
            sub += "  ·  in Arbeit"
        tk.Label(box, text=sub, bg=C["card"], fg=C["muted"], font=FONT_XS, anchor="w").pack(fill="x")

        chk = tk.Canvas(row, width=px(28), height=px(28), bg=C["card"], highlightthickness=0, cursor="hand2")
        circ = chk.create_oval(px(2), px(2), px(26), px(26), outline=C["border"], width=px(2), fill=C["card"])
        mark = chk.create_text(px(14), px(14), text="✓", fill=C["faint"], font=(FS, 10))
        chk.pack(side="right", padx=(px(8), px(10)))
        chk.bind("<Enter>", lambda e: (chk.itemconfigure(circ, fill=C["ok_bg"], outline=C["ok"]),
                                       chk.itemconfigure(mark, fill=C["ok"])))
        chk.bind("<Leave>", lambda e: (chk.itemconfigure(circ, fill=C["card"], outline=C["border"]),
                                       chk.itemconfigure(mark, fill=C["faint"])))
        chk.bind("<Button-1>", lambda e: self._done_from_overview(t, row, section))
        Tooltip(chk, lambda: "Als erledigt markieren")

    def _done_from_overview(self, t, row, section):
        model.set_status(t["sem"], t["typ"]["id"], t["woche"], "erledigt")
        self.save(rerender=False)
        self._mark_stale(only=[("semester", t["sem"]["id"])])  # dort beim nächsten Besuch neu aufbauen
        self._schedule_prebuild()
        row.destroy()
        now = dt.datetime.now()
        sec = self.refs["sections"].get(section)
        if sec:
            sec[1] -= 1
            if sec[1] <= 0:
                sec[3].destroy()
            else:
                sec[0].set(str(sec[1]), sec[2], tint(sec[2], 0.88))
        self._update_overview_tiles(self._totals(now))
        self._update_semcard(t["sem"], now)

    # ------------------------------------------------------------ Semester-Seite
    def _render_semester(self, parent, s):
        root = tk.Frame(parent, bg=C["bg"])
        root.pack(fill="both", expand=True, padx=px(32), pady=(px(26), px(18)))
        self._center(parent, root)
        head = tk.Frame(root, bg=C["bg"])
        head.pack(fill="x")
        left = tk.Frame(head, bg=C["bg"])
        left.pack(side="left")
        start = model.parse_date(s["start"])
        pause = f"  ·  vorlesungsfrei nach Woche {s['pause_nach']}" if s.get("pause_nach") else ""
        tk.Label(left, text=f"Start {start:%d.%m.%Y}  ·  {s['wochen']} Wochen{pause}", bg=C["bg"], fg=C["muted"],
                 font=FONT).pack(anchor="w")
        trow = tk.Frame(left, bg=C["bg"])
        trow.pack(anchor="w")
        tk.Label(trow, text=s["name"], bg=C["bg"], fg=C["text"], font=FONT_H1).pack(side="left")
        cw = model.current_week(s)
        active = 1 <= cw <= s["wochen"]
        archived = model.is_archived(s)
        if archived:
            Pill(trow, "🗀 archiviert", C["muted"], C["skip_bg"], font=FONT_B).pack(
                side="left", padx=(px(12), 0), pady=(px(6), 0))
        else:
            Pill(trow, model.start_label(s), C["accent"] if active else C["muted"],
                 C["accent_light"] if active else C["skip_bg"], font=FONT_B).pack(side="left", padx=(px(12), 0),
                                                                                  pady=(px(6), 0))
        if s.get("vorlage"):
            pill = Pill(trow, "⟳ aus Vorlage", C["muted"], C["skip_bg"], font=FONT_S)
            pill.pack(side="left", padx=(px(8), 0), pady=(px(6), 0))
            Tooltip(pill, lambda: "Fächer, KP und Übungen werden automatisch aus der Vorlage aktualisiert.\n"
                                  "Noten und Aufgaben-Status bleiben privat. Vorlage-Einträge (◆) kannst du\n"
                                  "ausblenden, aber nicht löschen. Das Startdatum kannst du anpassen.")
        button(head, "Löschen", lambda: self.delete_semester(s), "danger").pack(side="right", anchor="s")
        button(head, "✎  Bearbeiten", lambda: self.edit_semester(s), "ghost").pack(side="right", anchor="s",
                                                                                   padx=px(4))
        if archived:
            button(head, "↺  Wieder aktivieren", lambda: self.reopen_semester(s), "soft").pack(
                side="right", anchor="s", padx=px(4))
        elif model.noten_vollstaendig(s):
            button(head, "✓  Semester abschliessen", lambda: self.finish_semester(s), "primary").pack(
                side="right", anchor="s", padx=px(4))
        else:
            # grau, solange Noten fehlen – Klick zeigt, welche
            n = len(model.fehlende_noten(s))
            if model.faecher(s):
                txt = f"✓  Abschliessen  ·  noch {n} {'Note fehlt' if n == 1 else 'Noten fehlen'}"
            else:
                txt = "✓  Abschliessen  ·  noch keine Fächer"
            b = tk.Label(head, text=txt, bg=C["skip_bg"], fg=C["faint"], font=FONT_B, padx=px(14), pady=px(6),
                         cursor="hand2")
            b.pack(side="right", anchor="s", padx=px(4))
            b.bind("<Button-1>", lambda e: self.finish_semester(s))
            Tooltip(b, lambda: "Fehlende Noten:\n• " + "\n• ".join(model.fehlende_noten(s))
                    if model.fehlende_noten(s) else "Noch keine Fächer erfasst")

        # Hinweis-Banner
        if archived:
            schnitt = model.sem_schnitt(s)
            kp = model.kp_summary(self.data)["per_sem"][s["id"]]["erworben"]
            am = s.get("abgeschlossen_am")
            txt = (f"Abgeschlossen{' am ' + model.parse_date(am).strftime('%d.%m.%Y') if am else ''}  ·  "
                   f"{model.fmt_kp(kp)} KP erworben" + (f"  ·  Semesterschnitt {schnitt:.2f}" if schnitt else "")
                   + "   –   Dieses Semester liegt im Archiv und erscheint nicht mehr bei den Abgaben.")
            self._banner(root, txt, C["muted"], C["skip_bg"])
        elif model.noten_vollstaendig(s):
            self._banner(root, "Alle Noten sind eingetragen. Du kannst das Semester jetzt abschliessen – es wandert "
                               "dann ins Archiv.", C["ok"], C["ok_bg"])

        # eigene Tab-Leiste
        tabbar = tk.Frame(root, bg=C["bg"])
        tabbar.pack(fill="x", pady=(px(16), 0))
        tk.Frame(root, bg=C["border"], height=1).pack(fill="x")
        body = tk.Frame(root, bg=C["bg"])
        body.pack(fill="both", expand=True, pady=(px(16), 0))
        # alle drei Tabs werden gleich (unsichtbar) aufgebaut und übereinander gelegt:
        # ein Tab-Wechsel holt dann nur noch den fertigen Tab nach vorne
        frames = [tk.Frame(body, bg=C["bg"]) for _ in range(3)]
        for fr, builder in zip(frames, (self._tab_aufgaben, self._tab_faecher, self._tab_fristen)):
            builder(fr, s)
            fr.place(x=self.OFF, y=0, relwidth=1, relheight=1)  # geparkt, siehe _swap
        tabs = []
        key = ("semester", s["id"])

        def show(idx):
            self._tabs[key] = idx
            for k, (lab, line) in enumerate(tabs):
                sel = k == idx
                lab.configure(fg=C["accent"] if sel else C["muted"], font=FONT_B if sel else FONT)
                line.configure(bg=C["accent"] if sel else C["bg"])
            with self._frozen(body):
                w, h = max(body.winfo_width(), 1), max(body.winfo_height(), 1)
                for k, fr in enumerate(frames):
                    if k == idx:
                        fr.place_configure(x=0, relwidth=1, relheight=1, width=0, height=0)
                    else:  # geparkt mit fester Grösse (siehe _park)
                        fr.place_configure(x=self.OFF, relwidth=0, relheight=0, width=w, height=h)
                body.update_idletasks()

        for k, name in enumerate(("Aufgaben", "Fächer & ECTS", "Übungen & Fristen")):
            t = tk.Frame(tabbar, bg=C["bg"], cursor="hand2")
            t.pack(side="left", padx=(0, px(26)))
            lab = tk.Label(t, text=name, bg=C["bg"], font=FONT, cursor="hand2")
            lab.pack(pady=(0, px(8)))
            line = tk.Frame(t, height=px(3), bg=C["bg"])
            line.pack(fill="x")
            for w in (t, lab):
                w.bind("<Button-1>", lambda e, k=k: show(k))
            tabs.append((lab, line))
        self.refs["show_tab"] = show
        show(self._tabs.get(key, 0))

    # --- Aufgaben-Raster
    def _tab_aufgaben(self, parent, s):
        now = dt.datetime.now()
        typen = model.typen(s)
        sf = ScrollFrame(parent)
        sf.pack(fill="both", expand=True)
        self.refs["scroll"]["grid"] = sf
        root = tk.Frame(sf.inner, bg=C["bg"])
        root.pack(fill="both", expand=True, padx=(0, px(6)), pady=(0, px(10)))
        if not typen:
            c = RoundCard(root)
            c.pack(fill="x")
            tk.Label(c.inner, text="Für dieses Semester sind noch keine Übungen erfasst.", bg=C["card"],
                     fg=C["text"], font=FONT_B).pack(anchor="w")
            tk.Label(c.inner, text="Lege zuerst Fächer an und füge dann im Tab «Übungen & Fristen» die "
                     "wöchentlichen Abgaben hinzu (z. B. Serie, Dienstag 14:00 der Folgewoche).",
                     bg=C["card"], fg=C["muted"], font=FONT_S).pack(anchor="w", pady=(px(4), px(12)))
            button(c.inner, "Zu «Übungen & Fristen»  ›", lambda r=self.refs: r["show_tab"](2), "soft").pack(anchor="w")
            return

        refs = {"cells": {}, "hdr": {}, "week": {}, "fach": {}}
        self.refs["grid"] = refs
        tiles = tk.Frame(root, bg=C["bg"])
        tiles.pack(fill="x", pady=(0, px(16)))
        for i in range(5):
            tiles.columnconfigure(i, weight=1, uniform="t")
        t_prog = StatTile(tiles, "Fortschritt", bar=0, icon="◔")
        t_prog.grid(row=0, column=0, sticky="nsew", padx=(0, px(7)))
        t_work = StatTile(tiles, "In Arbeit", icon="◐")
        t_work.grid(row=0, column=1, sticky="nsew", padx=px(7))
        t_over = StatTile(tiles, "Überfällig", icon="!")
        t_over.grid(row=0, column=2, sticky="nsew", padx=px(7))
        cw = model.current_week(s)
        StatTile(tiles, "Aktuelle Woche", model.week_label(s),
                 f"Themen ab {model.week_start(s, cw):%d.%m.%Y}" if 1 <= cw <= s["wochen"] else "", icon="◷"
                 ).grid(row=0, column=3, sticky="nsew", padx=px(7))
        t_next = StatTile(tiles, "Nächste Frist", small=True, icon="⏰")
        t_next.grid(row=0, column=4, sticky="nsew", padx=(px(7), 0))
        refs["tiles"] = (t_prog, t_work, t_over, t_next)

        card = RoundCard(root, padx=px(16), pady=px(16))
        card.pack(fill="x")
        fach_ids = [f["id"] for f in model.faecher(s)]
        grid = TaskGrid(card.inner, s, cw, fach_ids,
                        on_click=lambda typ, w, x, y: self._status_menu(s, typ, w, x, y))
        grid.pack(fill="x")
        refs["taskgrid"] = grid

        tk.Label(root, text="Fortschritt pro Fach", bg=C["bg"], fg=C["text"], font=FONT_H2).pack(
            anchor="w", pady=(px(22), px(10)))
        c2 = RoundCard(root)
        c2.pack(fill="x")
        g2 = c2.inner
        g2.columnconfigure(6, weight=1)
        for k, txt in ((1, "FACH"), (2, "KP"), (3, "ERLEDIGT"), (4, "OFFEN"), (5, "ÜBERFÄLLIG"), (6, "FORTSCHRITT")):
            tk.Label(g2, text=txt, bg=C["card"], fg=C["faint"], font=FONT_CAP, anchor="w").grid(
                row=0, column=k, sticky="we", padx=(0, px(18)), pady=(0, px(6)))
        fids = []
        for typ in typen:
            if typ["fach_id"] not in fids:
                fids.append(typ["fach_id"])
        for r, fid in enumerate(fids, start=1):
            fach = model.find_fach(s, fid)
            farbe = FACH_FARBEN[(fach_ids.index(fid) if fid in fach_ids else 0) % len(FACH_FARBEN)]
            dot = tk.Canvas(g2, width=px(8), height=px(8), bg=C["card"], highlightthickness=0)
            dot.create_oval(0, 0, px(8), px(8), fill=farbe, outline="")
            dot.grid(row=r, column=0, padx=(0, px(10)))
            tk.Label(g2, text=fach["name"] if fach else "?", bg=C["card"], fg=C["text"], font=FONT, anchor="w").grid(
                row=r, column=1, sticky="we", padx=(0, px(18)), pady=px(4))
            tk.Label(g2, text=model.fmt_kp(fach["kp"]) if fach else "–", bg=C["card"], fg=C["muted"], font=FONT,
                     anchor="w").grid(row=r, column=2, sticky="we", padx=(0, px(18)))
            labs = []
            for k in (3, 4, 5):
                l = tk.Label(g2, bg=C["card"], font=FONT, anchor="w")
                l.grid(row=r, column=k, sticky="we", padx=(0, px(18)))
                labs.append(l)
            bar = Bar(g2, 0, height=px(8), color=farbe)
            bar.grid(row=r, column=6, sticky="we", padx=(0, px(12)))
            pct = tk.Label(g2, bg=C["card"], fg=C["text"], font=FONT_B, width=5, anchor="e")
            pct.grid(row=r, column=7, sticky="e")
            refs["fach"][fid] = (*labs, bar, pct)
            self._update_fach(s, fid, now)

        legend = tk.Frame(root, bg=C["bg"])
        legend.pack(anchor="w", pady=(px(14), 0))
        for state, txt in (("erledigt", "Erledigt"), ("in_arbeit", "In Arbeit"), ("offen", "Offen"),
                           ("bald", "in 48 h fällig"), ("ueberfaellig", "Frist verpasst"), ("entfaellt", "Entfällt")):
            bg, fg, _ = CELL_STYLE[state]
            Pill(legend, txt, C[fg], C[bg] if state != "offen" else C["border"]).pack(side="left", padx=(0, px(6)))
        tk.Label(legend, text="   Klick auf ein Feld öffnet die Status-Auswahl.", bg=C["bg"], fg=C["muted"],
                 font=FONT_S).pack(side="left")
        self._update_grid_tiles(s, now)

    # Teil-Aktualisierungen (kein Neuaufbau der Seite)
    def _update_fach(self, s, fid, now):
        ref = self.refs["grid"]["fach"].get(fid)
        if not ref:
            return
        l_done, l_open, l_over, bar, pct = ref
        fs = model.task_stats(s, now, fach_id=fid)
        l_done.configure(text=str(fs["erledigt"]), fg=C["text"])
        l_open.configure(text=str(fs["offen"] + fs["in_arbeit"]), fg=C["text"])
        l_over.configure(text=str(fs["ueberfaellig"]), fg=C["bad"] if fs["ueberfaellig"] else C["text"])
        bar.set(fs["quote"])
        pct.configure(text=f"{fs['quote']:.0%}")

    def _update_grid_tiles(self, s, now):
        t_prog, t_work, t_over, t_next = self.refs["grid"]["tiles"]
        st = model.task_stats(s, now)
        t_prog.set(f"{st['quote']:.0%}", f"{st['erledigt']} von {st['total']} Aufgaben", bar=st["quote"])
        t_work.set(str(st["in_arbeit"]), "angefangen", C["warn"] if st["in_arbeit"] else C["text"])
        t_over.set(str(st["ueberfaellig"]), "Frist verpasst, nachholen" if st["ueberfaellig"] else "alles im Griff",
                   C["bad"] if st["ueberfaellig"] else C["ok"])
        t_next.set(model.fmt_dt(st["naechste"]) if st["naechste"] else "–", st["naechste_text"] or "nichts mehr offen")

    def _status_menu(self, s, typ, w, x, y):
        """Dropdown mit allen Status direkt unter dem angeklickten Feld (x, y = Bildschirmposition)."""
        m = tk.Menu(self, tearoff=0, font=FONT, bg=C["card"], fg=C["text"], activebackground=C["accent_light"],
                    activeforeground=C["text"], bd=0, relief="flat")
        m.add_command(label=f"Frist: {model.fmt_dt(model.deadline(s, typ, w))}", state="disabled")
        m.add_separator()
        cur = model.get_status(s, typ["id"], w)
        for key in model.STATUS:
            label = model.STATUS_LABEL[key] + ("   ✔" if key == cur else "")
            m.add_command(label=label, command=lambda k=key: self._set_cell(s, typ, w, k))
        m.tk_popup(x, y)

    def _set_cell(self, s, typ, w, status):
        model.set_status(s, typ["id"], w, status)
        self.save(rerender=False)
        self._mark_stale(only=[("overview", None), ("archiv", None)])  # Übersicht zählt die Aufgaben mit
        self._schedule_prebuild()
        now = dt.datetime.now()
        grid = self.refs["grid"]["taskgrid"]
        grid.update_cell(typ, w, now)
        grid.update_hdr(typ, now)
        grid.update_week(w, now)
        self._update_fach(s, typ["fach_id"], now)
        self._update_grid_tiles(s, now)

    # --- Fächer & ECTS
    def _tree(self, parent, cols, heads, widths, first=("Fach", 280), stretch_col=None):
        holder = RoundCard(parent, padx=px(8), pady=px(8), fill_height=True)
        frame = holder.inner
        tv = ttk.Treeview(frame, columns=cols, show="tree headings", selectmode="browse")
        tv.heading("#0", text=first[0].upper(), anchor="w")
        tv.column("#0", width=px(first[1]), anchor="w")
        for c_, h, wd in zip(cols, heads, widths):
            left = c_ in ("block", "status", "bem", "name", "regel", "bsp")
            tv.heading(c_, text=h.upper(), anchor="w" if left else "center")
            tv.column(c_, width=px(wd), anchor="w" if left else "center", stretch=c_ == stretch_col)
        tv.tag_configure("ok", foreground=C["ok"])
        tv.tag_configure("bad", foreground=C["bad"])
        tv.tag_configure("alt", background=C["row_alt"])
        sf_sb = ttk.Scrollbar(frame, orient="vertical", command=tv.yview, style="Thin.Vertical.TScrollbar")
        tv.configure(yscrollcommand=sf_sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sf_sb.pack(side="right", fill="y")
        return holder, tv

    def _toolbar(self, parent, title, sub, actions):
        bar = tk.Frame(parent, bg=C["bg"])
        bar.pack(fill="x", pady=(0, px(12)))
        box = tk.Frame(bar, bg=C["bg"])
        box.pack(side="left")
        tk.Label(box, text=title, bg=C["bg"], fg=C["text"], font=FONT_H2).pack(anchor="w")
        if sub:
            tk.Label(box, text=sub, bg=C["bg"], fg=C["muted"], font=FONT_S).pack(anchor="w")
        for text, cmd, kind in reversed(actions):
            button(bar, text, cmd, kind).pack(side="right", padx=(px(4), 0), anchor="s")

    def _tab_faecher(self, parent, s):
        summ = model.kp_summary(self.data)
        ps = summ["per_sem"][s["id"]]
        holder = {}

        def selected():
            sel = holder["tv"].selection()
            return model.find_fach(s, sel[0]) if sel else None

        actions = [("↑", lambda: self.move_fach(s, selected(), -1), "ghost"),
                   ("↓", lambda: self.move_fach(s, selected(), 1), "ghost"),
                   ("✎  Bearbeiten", lambda: self.edit_fach(s, selected()), "ghost")]
        if self._has_hideable(s):
            actions.append(("◌  Aus-/Einblenden", lambda: self.toggle_hidden(s, selected(), "ein Fach"), "ghost"))
        actions += [("Löschen", lambda: self.delete_fach(s, selected()), "danger"),
                    ("＋  Fach hinzufügen", lambda: self.edit_fach(s, None), "primary")]
        self._toolbar(parent, f"{model.fmt_kp(ps['erworben'])} von {model.fmt_kp(ps['moeglich'])} KP erworben",
                      "Doppelklick auf ein Fach zum Bearbeiten"
                      + ("  ·  ◆ = aus der Vorlage" if s.get("vorlage") else ""), actions)

        blocks = sorted({f.get("block") for f in model.faecher(s) if f.get("block")})
        if blocks:
            info = tk.Frame(parent, bg=C["bg"])
            info.pack(side="bottom", fill="x", pady=(px(12), 0))
            for b in blocks:
                bi = summ["blocks"][b]
                if bi["bestanden"]:
                    txt, fg, bg = f"✓ bestanden · Ø {bi['schnitt']:.2f}", C["ok"], C["ok_bg"]
                elif bi["vollstaendig"]:
                    txt, fg, bg = f"✕ nicht bestanden · Ø {bi['schnitt']:.2f}", C["bad"], C["bad_bg"]
                elif bi["schnitt"] is not None:
                    need = bi["noetig"]
                    extra = ("rechnerisch schon sicher" if need is not None and need <= 1 else
                             f"nötig in offenen Fächern: Ø {need:.2f}" if need is not None else "")
                    txt, fg, bg = f"bisher Ø {bi['schnitt']:.2f} · {extra}", C["accent"], C["accent_light"]
                else:
                    txt, fg, bg = "noch keine Noten", C["muted"], C["skip_bg"]
                row = tk.Frame(info, bg=C["bg"])
                row.pack(fill="x", pady=px(2))
                tk.Label(row, text=f"{b}  ({model.fmt_kp(bi['kp'])} KP)", bg=C["bg"], fg=C["text"],
                         font=FONT_B).pack(side="left")
                Pill(row, txt, fg, bg, font=FONT_S).pack(side="left", padx=(px(10), 0))
            tk.Label(info, text="Ein Block ist bestanden, wenn alle Fächer benotet sind und der KP-gewichtete Schnitt "
                     "≥ 4.0 ist – erst dann zählen die KP. Endnote = Prüfungsnote + Bonus, auf 0.25 gerundet.",
                     bg=C["bg"], fg=C["muted"], font=FONT_S).pack(anchor="w", pady=(px(6), 0))

        card, tv = self._tree(parent, ("kp", "pruef", "bonus", "end", "block", "status", "bem"),
                              ("KP", "Prüfung", "Bonus", "Endnote", "Prüfungsblock", "Status", "Bemerkung"),
                              (50, 170, 70, 80, 170, 160, 220), stretch_col="bem")
        card.pack(fill="both", expand=True)
        holder["tv"] = tv
        tv.tag_configure("hidden", foreground=C["faint"])
        for n, f in enumerate(s["faecher"]):
            res = model.fach_result(f, summ["blocks"])
            if f.get("benotet", True):
                pruef = model.fmt_note(f["pruefungsnote"]) if f.get("pruefungsnote") is not None else "–"
                if f.get("zp_anzahl"):
                    z = model.zp_schnitt(f)
                    zaehlt = z is not None and f.get("pruefungsnote") is not None and z > f["pruefungsnote"]
                    pruef += f"  ·  ZP Ø {model.fmt_note(round(z, 2))}{' ✓' if zaehlt else ''}" if z is not None \
                        else f"  ·  {f['zp_anzahl']} ZP"
                bonus = f"+{f['bonus']:.2f}".rstrip("0").rstrip(".") if f.get("bonus") else "–"
            else:
                pruef, bonus = "unbenotet", "–"
            status = res["status"]
            tags = [res["farbe"]] + (["alt"] if n % 2 else [])
            if f.get("ausgeblendet"):
                tags, status = ["hidden"] + (["alt"] if n % 2 else []), "ausgeblendet"
            tv.insert("", "end", iid=f["id"], text=self._tree_name(f), tags=tags,
                      values=(model.fmt_kp(f["kp"]), pruef, bonus, res["note"], f.get("block") or "einzeln",
                              status, f.get("bemerkung", "")))
        tv.bind("<Double-1>", lambda e: self.edit_fach(s, selected()) if tv.identify_row(e.y) else None)

    # --- Übungen & Fristen
    def _tab_fristen(self, parent, s):
        holder = {}

        def selected():
            sel = holder["tv"].selection()
            return next((t for t in s["aufgaben_typen"] if t["id"] == sel[0]), None) if sel else None

        actions = [("↑", lambda: self.move_typ(s, selected(), -1), "ghost"),
                   ("↓", lambda: self.move_typ(s, selected(), 1), "ghost"),
                   ("✎  Bearbeiten", lambda: self.edit_typ(s, selected()), "ghost")]
        if self._has_hideable(s):
            actions.append(("◌  Aus-/Einblenden", lambda: self.toggle_hidden(s, selected(), "eine Übung"), "ghost"))
        actions += [("Löschen", lambda: self.delete_typ(s, selected()), "danger"),
                    ("＋  Übung hinzufügen", lambda: self.edit_typ(s, None), "primary")]
        self._toolbar(parent, "Wöchentliche Übungen und Abgabefristen",
                      "«Woche n+1, Di 14:00» heisst: Abgabe am Dienstag der Folgewoche um 14:00. "
                      "Die vorlesungsfreie Woche wird übersprungen."
                      + ("  ·  ◆ = aus der Vorlage" if s.get("vorlage") else ""), actions)
        card, tv = self._tree(parent, ("name", "regel", "bsp"), ("Übung", "Abgabe", "Beispiel Woche 1"),
                              (190, 240, 260), first=("Fach", 260), stretch_col="bsp")
        card.pack(fill="both", expand=True)
        holder["tv"] = tv
        tv.tag_configure("hidden", foreground=C["faint"])
        hidden_f = {f["id"] for f in s["faecher"] if f.get("ausgeblendet")}
        for n, t in enumerate(s["aufgaben_typen"]):
            fach = model.find_fach(s, t["fach_id"])
            regel = (f"Woche n+{t['offset']}, {t['tag']} {t['zeit']}" if t["offset"]
                     else f"gleiche Woche, {t['tag']} {t['zeit']}")
            tags = ["alt"] if n % 2 else []
            bsp = model.fmt_dt(model.deadline(s, t, 1))
            if t.get("ausgeblendet") or t["fach_id"] in hidden_f:
                tags, bsp = tags + ["hidden"], "ausgeblendet"
            tv.insert("", "end", iid=t["id"], text=("  ◆ " if t.get("vorlage") else "  ") + (fach["name"] if fach else "?"),
                      tags=tags, values=(t["name"], regel, bsp))
        tv.bind("<Double-1>", lambda e: self.edit_typ(s, selected()) if tv.identify_row(e.y) else None)

    # ------------------------------------------------------------ Aktionen
    def _need(self, item, what):
        if item is None:
            messagebox.showinfo("Nichts ausgewählt", f"Bitte zuerst {what} in der Liste auswählen.", parent=self)
            return False
        return True

    @staticmethod
    def _tree_name(item):
        return ("  ◆ " if item.get("vorlage") else "  ") + item["name"]

    @staticmethod
    def _has_hideable(s):
        return any(x.get("vorlage") or x.get("ausgeblendet") for x in s["faecher"] + s["aufgaben_typen"])

    def toggle_hidden(self, s, item, what):
        if not self._need(item, what):
            return
        if not item.get("vorlage") and not item.get("ausgeblendet"):
            messagebox.showinfo("Eigener Eintrag", f"«{item['name']}» hast du selbst angelegt – den kannst du "
                                "einfach bearbeiten oder löschen. Ausblenden gibt es nur für Einträge aus der "
                                "Vorlage.", parent=self)
            return
        if item.get("ausgeblendet"):
            item.pop("ausgeblendet")
        else:
            item["ausgeblendet"] = True
        self.save()

    def _vorlage_only_hide(self, s, item, what):
        """Vorlage-Einträge kann man nicht löschen/ändern – stattdessen Ausblenden anbieten."""
        if item.get("ausgeblendet"):
            if messagebox.askyesno("Aus der Vorlage", f"«{item['name']}» kommt aus der Vorlage und ist "
                                   "ausgeblendet. Wieder einblenden?", parent=self):
                self.toggle_hidden(s, item, what)
            return
        if messagebox.askyesno(
                "Aus der Vorlage",
                f"«{item['name']}» kommt aus der Studiengang-Vorlage und wird automatisch aktuell gehalten – "
                "darum kann man es nicht löschen oder ändern.\n\nStattdessen ausblenden? Es zählt dann "
                "nirgends mehr mit (KP, Aufgaben) und lässt sich jederzeit wieder einblenden.", parent=self):
            self.toggle_hidden(s, item, what)

    def edit_studiengang(self):
        d = FormDialog(self, "Studiengang", [
            ("studiengang", "Studiengang", "text", None),
            ("ziel_kp", "KP für den Abschluss", "float", None),
        ], {"studiengang": self.data["studiengang"], "ziel_kp": self.data["ziel_kp"]})
        if d.result:
            self.data.update(d.result)
            self.save()

    def _semester_fields(self):
        return [
            ("name", "Name", "text", None),
            ("start", "Semesterstart (Montag Woche 1)", "date", "TT.MM.JJJJ"),
            ("pause_nach", "Vorlesungsfreie Woche nach Woche", "int", None),
            ("wochen", "Anzahl Semesterwochen", "int", None),
        ]

    def add_semester(self):
        n = len(self.data["semester"]) + 1
        last = self.data["semester"][-1] if self.data["semester"] else None
        start = model.parse_date(last["start"]) + dt.timedelta(weeks=26) if last else dt.date.today()
        start -= dt.timedelta(days=start.weekday())
        d = FormDialog(self, "Neues Semester", self._semester_fields(),
                       {"name": f"{n}. Semester", "start": start.isoformat(), "pause_nach": 0, "wochen": 14})
        if d.result:
            s = model.new_semester(d.result["name"], model.parse_date(d.result["start"]),
                                   d.result["pause_nach"], max(1, d.result["wochen"]))
            self.data["semester"].append(s)
            self.page = ("semester", s["id"])
            self._tabs[self.page] = 1  # neues Semester: gleich bei «Fächer & ECTS» starten
            self.save()

    def edit_semester(self, s):
        if s.get("vorlage"):
            # Name, Wochen und Pause kommen aus der Vorlage – nur das Startdatum ist persönlich
            fields = [("start", "Semesterstart (Montag Woche 1)", "date", "TT.MM.JJJJ")]
            if s.get("start_eigen"):
                fields.append(("zurueck", "Datum der Vorlage verwenden", "check", None))
            d = FormDialog(self, f"{s['name']} (Vorlage)", fields, {"start": s["start"]})
            if not d.result:
                return
            if d.result.get("zurueck") and s.get("vorlage_start"):
                s["start"] = s["vorlage_start"]
                s.pop("start_eigen", None)
            elif d.result["start"] != s["start"]:
                s["start"] = d.result["start"]
                s["start_eigen"] = s["start"] != s.get("vorlage_start")
            self.save()
            return
        d = FormDialog(self, "Semester bearbeiten", self._semester_fields(), s)
        if d.result:
            if d.result["wochen"] < 1:
                return
            s.update(d.result)
            self.save()

    def _banner(self, parent, text, fg, bg):
        b = RoundCard(parent, padx=px(16), pady=px(10), fill=bg, border=False)
        b.pack(fill="x", pady=(px(12), 0))
        tk.Label(b.inner, text=text, bg=bg, fg=fg, font=FONT_B, anchor="w", justify="left",
                 wraplength=px(1000)).pack(fill="x")

    def finish_semester(self, s):
        if not model.noten_vollstaendig(s):
            fehlt = model.fehlende_noten(s)
            if fehlt:
                msg = ("Ein Semester kann abgeschlossen werden, sobald jedes Fach eine Note hat "
                       "(unbenotete Fächer: «bestanden»).\n\nEs fehlen noch:\n• " + "\n• ".join(fehlt)
                       + "\n\nNoten trägst du im Tab «Fächer & ECTS» ein (Doppelklick auf ein Fach).")
            else:
                msg = "Dieses Semester hat noch keine Fächer."
            messagebox.showinfo("Noch nicht alle Noten", msg, parent=self)
            return
        schnitt = model.sem_schnitt(s)
        kp = model.kp_summary(self.data)["per_sem"][s["id"]]["erworben"]
        if not messagebox.askyesno(
                "Semester abschliessen",
                f"«{s['name']}» abschliessen?\n\n{model.fmt_kp(kp)} KP erworben"
                + (f", Semesterschnitt {schnitt:.2f}" if schnitt else "")
                + ".\n\nDas Semester wandert ins Archiv (Seitenleiste unten). Seine KP und Noten zählen weiter, "
                  "die Übungen erscheinen aber nicht mehr bei den Abgaben. Du kannst es jederzeit wieder "
                  "aktivieren.", parent=self):
            return
        s["abgeschlossen"] = True
        s["abgeschlossen_am"] = dt.date.today().isoformat()
        self.page = ("archiv", None)
        self.save()

    def reopen_semester(self, s):
        s["abgeschlossen"] = False
        s.pop("abgeschlossen_am", None)
        self.save()

    def _render_archiv(self, parent):
        root = tk.Frame(parent, bg=C["bg"])
        root.pack(fill="both", expand=True, padx=px(32), pady=(px(26), px(18)))
        self._center(parent, root)
        tk.Label(root, text="Abgeschlossene Semester", bg=C["bg"], fg=C["muted"], font=FONT).pack(anchor="w")
        tk.Label(root, text="Archiv", bg=C["bg"], fg=C["text"], font=FONT_H1).pack(anchor="w")
        sf = ScrollFrame(root)
        sf.pack(fill="both", expand=True, pady=(px(16), 0))
        self.refs["scroll"]["archiv"] = sf
        archiv = model.archived_semester(self.data)
        if not archiv:
            tk.Label(sf.inner, text="Noch keine abgeschlossenen Semester. Sobald bei einem Semester alle Noten "
                                    "eingetragen sind, erscheint dort der Knopf «Semester abschliessen».",
                     bg=C["bg"], fg=C["muted"], font=FONT).pack(anchor="w")
            return
        summ = model.kp_summary(self.data)
        for s in archiv:
            c = RoundCard(sf.inner)
            c.pack(fill="x", pady=(0, px(14)), padx=(0, px(4)))
            top = tk.Frame(c.inner, bg=C["card"])
            top.pack(fill="x")
            tk.Label(top, text=s["name"], bg=C["card"], fg=C["text"], font=FONT_H2).pack(side="left")
            am = s.get("abgeschlossen_am")
            if am:
                Pill(top, f"abgeschlossen {model.parse_date(am):%d.%m.%Y}", C["muted"], C["skip_bg"]).pack(
                    side="left", padx=(px(10), 0))
            button(top, "Öffnen  ›", lambda s=s: self.go("semester", s["id"]), "ghost").pack(side="right")
            button(top, "↺  Wieder aktivieren", lambda s=s: self.reopen_semester(s), "ghost").pack(side="right")
            ps = summ["per_sem"][s["id"]]
            schnitt = model.sem_schnitt(s)
            st = model.task_stats(s)
            info = f"Start {model.parse_date(s['start']):%d.%m.%Y}  ·  {model.fmt_kp(ps['erworben'])} / " \
                   f"{model.fmt_kp(ps['moeglich'])} KP" + (f"  ·  Ø {schnitt:.2f}" if schnitt else "")
            if st["total"]:
                info += f"  ·  Aufgaben {st['erledigt']}/{st['total']}"
            tk.Label(c.inner, text=info, bg=C["card"], fg=C["muted"], font=FONT).pack(anchor="w", pady=(px(6), px(8)))
            tbl = tk.Frame(c.inner, bg=C["card"])
            tbl.pack(fill="x")
            tbl.columnconfigure(0, weight=1)
            for r, f in enumerate(model.faecher(s)):
                res = model.fach_result(f, summ["blocks"])
                tk.Label(tbl, text=f["name"], bg=C["card"], fg=C["text"], font=FONT, anchor="w").grid(
                    row=r, column=0, sticky="we", pady=px(2))
                tk.Label(tbl, text=model.fmt_kp(f["kp"]) + " KP", bg=C["card"], fg=C["muted"], font=FONT).grid(
                    row=r, column=1, sticky="e", padx=(0, px(16)))
                tk.Label(tbl, text=res["note"], bg=C["card"], fg=C["text"], font=FONT_B, width=9, anchor="e").grid(
                    row=r, column=2, sticky="e", padx=(0, px(14)))
                fg, bg = STATUS_FARBE[res["farbe"]]
                Pill(tbl, res["status"], C[fg], C[bg]).grid(row=r, column=3, sticky="w")

    def delete_semester(self, s):
        extra = ("\n\nEs kommt aus der Vorlage und wird danach nicht mehr von dort geladen."
                 if s.get("vorlage") else "")
        if messagebox.askyesno("Semester löschen",
                               f"«{s['name']}» mit allen Fächern, Noten und Aufgaben wirklich löschen?{extra}",
                               icon="warning", parent=self):
            if s.get("vorlage") and self.data.get("abo") is not None:
                self.data["abo"].setdefault("entfernt", []).append(s["id"])
            self.data["semester"].remove(s)
            self.page = ("overview", None)
            self.save()

    def _blocks(self):
        return sorted({f.get("block") for _, f in model.all_faecher(self.data) if f.get("block")})

    @staticmethod
    def _zp_fields(f):
        """Eingabefelder für die Noten der Zwischenprüfungen (falls das Fach welche hat)."""
        n = int((f or {}).get("zp_anzahl") or 0)
        return [(f"zp{i}", f"Zwischenprüfung {i + 1}", "float_opt", "leer = noch keine") for i in range(n)]

    @staticmethod
    def _zp_values(f):
        noten = list((f or {}).get("zp_noten") or [])
        return {f"zp{i}": noten[i] for i in range(len(noten))}

    def _take_grades(self, r, n_zp):
        """Noten aus dem Dialog prüfen; ZP-Felder zu einer Liste zusammenfassen. None = ungültig."""
        zp = [r.pop(f"zp{i}", None) for i in range(n_zp)]
        for x in [r.get("pruefungsnote"), *zp]:
            if x is not None and not 1 <= x <= 6:
                messagebox.showerror("Ungültige Note", "Noten müssen zwischen 1 und 6 liegen.", parent=self)
                return None
        if n_zp:
            r["zp_noten"] = zp
        return r

    def edit_fach(self, s, f):
        if f is not None and f.get("vorlage"):
            # Name, KP, Block und Zwischenprüfungs-Regel kommen aus der Vorlage; Noten & Bemerkung sind privat
            fields = [("pruefungsnote", "Prüfungsnote", "float_opt", "leer = noch keine"),
                      *self._zp_fields(f),
                      ("bonus", "Bonus", "float_opt", "z. B. 0.25"),
                      ("bemerkung", "Bemerkung", "text", None)]
            if not f.get("benotet", True):
                fields = [("bestanden", "Bestanden", "check", None), fields[-1]]
            d = FormDialog(self, f"{f['name']} · {model.fmt_kp(f['kp'])} KP", fields, {**f, **self._zp_values(f)})
            if not d.result:
                return
            r = self._take_grades(d.result, int(f.get("zp_anzahl") or 0) if f.get("benotet", True) else 0)
            if r is None:
                return
            f.update(r)
            self.save()
            return
        fields = [
            ("name", "Fach", "text", None),
            ("kp", "KP (ECTS)", "float", None),
            ("benotet", "Benotet (Note 1–6)", "check", None),
            ("pruefungsnote", "Prüfungsnote", "float_opt", "leer = noch keine"),
            ("zp_anzahl", "Zwischenprüfungen (Anzahl)", "int", None),
            ("zp_gewicht", "Gewicht Zwischenprüfungen in %", "float", None),
            *self._zp_fields(f),
            ("bonus", "Bonus", "float_opt", "z. B. 0.25"),
            ("bestanden", "Bestanden (nur unbenotete)", "check", None),
            ("block", "Prüfungsblock", "combo", [""] + self._blocks()),
            ("bemerkung", "Bemerkung", "text", None),
        ]
        vals = {"zp_anzahl": 0, "zp_gewicht": 30, **(f or {"benotet": True, "kp": 4}), **self._zp_values(f)}
        d = FormDialog(self, "Fach bearbeiten" if f else "Neues Fach", fields, vals)
        if not d.result:
            return
        old_n = int((f or {}).get("zp_anzahl") or 0)
        r = self._take_grades(d.result, old_n)
        if r is None:
            return
        r["zp_anzahl"] = max(0, min(6, r["zp_anzahl"]))
        r["zp_gewicht"] = max(0.0, min(100.0, r["zp_gewicht"]))
        if f is None:
            f = model.new_fach(r["name"], r["kp"])
            s["faecher"].append(f)
        f.update(r)
        if f.get("zp_noten") is not None:
            f["zp_noten"] = (f["zp_noten"] + [None] * 6)[:f["zp_anzahl"]]
        self.save()
        if f["zp_anzahl"] > old_n:
            self.edit_fach(s, f)  # gleich nochmals öffnen, damit die neuen Notenfelder erscheinen

    def delete_fach(self, s, f):
        if not self._need(f, "ein Fach"):
            return
        if f.get("vorlage"):
            self._vorlage_only_hide(s, f, "ein Fach")
            return
        n = sum(1 for t in s["aufgaben_typen"] if t["fach_id"] == f["id"])
        extra = f"\nDazu gehören {n} Übungen im Aufgaben-Tracker, die auch gelöscht werden." if n else ""
        if messagebox.askyesno("Fach löschen", f"«{f['name']}» wirklich löschen?{extra}", icon="warning",
                               parent=self):
            s["faecher"].remove(f)
            for t in [t for t in s["aufgaben_typen"] if t["fach_id"] == f["id"]]:
                s["aufgaben_typen"].remove(t)
                s["status"].pop(t["id"], None)
            self.save()

    def move_fach(self, s, f, d):
        if not self._need(f, "ein Fach") or not self._own_order(s):
            return
        lst = s["faecher"]
        i = lst.index(f)
        j = i + d
        if 0 <= j < len(lst):
            lst[i], lst[j] = lst[j], lst[i]
            self.save()

    def _own_order(self, s):
        if s.get("vorlage"):
            messagebox.showinfo("Reihenfolge aus der Vorlage", "Die Reihenfolge in diesem Semester kommt aus der "
                                "Vorlage und wird automatisch aktuell gehalten.", parent=self)
            return False
        return True

    def edit_typ(self, s, t):
        if t is not None and t.get("vorlage"):
            self._vorlage_only_hide(s, t, "eine Übung")
            return
        if not model.faecher(s):
            messagebox.showinfo("Keine Fächer", "Lege zuerst im Tab «Fächer & ECTS» ein Fach an.", parent=self)
            return
        names = [f["name"] for f in model.faecher(s)]
        fields = [
            ("fach", "Fach", "choice", names),
            ("name", "Übung", "text", None),
            ("offset", "Abgabe in Woche n +", "int", None),
            ("tag", "Wochentag", "choice", model.TAGE),
            ("zeit", "Uhrzeit", "time", "HH:MM"),
        ]
        if t:
            fach = model.find_fach(s, t["fach_id"])
            vals = dict(t, fach=fach["name"] if fach else names[0])
        else:
            vals = {"fach": names[0], "name": "Serie", "offset": 1, "tag": "Fr", "zeit": "23:59"}
        d = FormDialog(self, "Übung bearbeiten" if t else "Neue Übung", fields, vals)
        if not d.result:
            return
        r = d.result
        fach = next(f for f in model.faecher(s) if f["name"] == r.pop("fach"))
        if t is None:
            t = model.new_aufgaben_typ(fach["id"], r["name"])
            # neben den anderen Übungen desselben Fachs einfügen
            idx = max((i for i, x in enumerate(s["aufgaben_typen"]) if x["fach_id"] == fach["id"]), default=None)
            if idx is None:
                s["aufgaben_typen"].append(t)
            else:
                s["aufgaben_typen"].insert(idx + 1, t)
        t.update(r, fach_id=fach["id"])
        self.save()

    def delete_typ(self, s, t):
        if not self._need(t, "eine Übung"):
            return
        if t.get("vorlage"):
            self._vorlage_only_hide(s, t, "eine Übung")
            return
        if messagebox.askyesno("Übung löschen", f"«{t['name']}» samt allen Status-Einträgen löschen?",
                               icon="warning", parent=self):
            s["aufgaben_typen"].remove(t)
            s["status"].pop(t["id"], None)
            self.save()

    def move_typ(self, s, t, d):
        if not self._need(t, "eine Übung") or not self._own_order(s):
            return
        lst = s["aufgaben_typen"]
        i = lst.index(t)
        j = i + d
        if 0 <= j < len(lst):
            lst[i], lst[j] = lst[j], lst[i]
            self.save()

    def open_data_dir(self):
        model.DATA_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(model.DATA_DIR)

    def import_excel(self, path=None):
        from . import excel_import
        path = path or filedialog.askopenfilename(parent=self, title="ETH_Tracker.xlsx wählen",
                                                  filetypes=[("Excel", "*.xlsx")])
        if not path:
            return
        if self.data["semester"] and not messagebox.askyesno(
                "Daten ersetzen?", "Der Import ersetzt alle Daten in der App durch die Daten aus dem Excel.\n"
                                   "Der bisherige Stand wird als daten.vor-import.json gesichert. Fortfahren?",
                icon="warning", parent=self):
            return
        try:
            new = excel_import.import_workbook(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Import fehlgeschlagen", f"Die Datei konnte nicht gelesen werden:\n{e}", parent=self)
            return
        if model.DATA_FILE.exists():
            model.DATA_FILE.replace(model.DATA_DIR / "daten.vor-import.json")
        self.data = new
        self.data["willkommen_erledigt"] = True
        self.page = ("overview", None)
        self.save()

    # ------------------------------------------------------------ Studiengang-Vorlage
    def _run_bg(self, fn, done):
        """fn() im Hintergrund ausführen, danach done(ergebnis, fehler) im Hauptthread."""
        import threading

        box = {}

        def work():
            try:
                box["ok"] = fn()
            except Exception as e:  # noqa: BLE001  (offline, Server weg, kaputte Daten …)
                box["err"] = e

        def check():
            if box:
                done(box.get("ok"), box.get("err"))
            else:
                self.after(150, check)

        threading.Thread(target=work, daemon=True).start()
        self.after(150, check)

    def _set_vorlage_state(self, txt):
        self._vorlage_state = txt
        self._rebuild_sidebar()
        self._select_nav(self.page)

    def _sync_vorlage(self, manual=False):
        """Holt die abonnierte Vorlage und führt Änderungen ein (beim Start und danach stündlich)."""
        if getattr(self, "_sync_job", None):
            self.after_cancel(self._sync_job)
        self._sync_job = self.after(vorlage.INTERVAL * 1000, self._sync_vorlage)
        abo = self.data.get("abo")
        if not abo:
            return

        def done(tpl, err):
            if self.data.get("abo") is not abo:  # inzwischen gekündigt
                return
            if err is not None:
                self._set_vorlage_state("  · offline")
                if manual:
                    messagebox.showwarning("Vorlage", "Die Vorlage konnte gerade nicht geladen werden "
                                           f"(kein Internet?).\n\n{err}", parent=self)
                return
            old = abo.get("version")
            changed = vorlage.apply(self.data, tpl)
            self._vorlage_state = ""
            if changed:
                self.save()
            else:
                model.save(self.data)
                self._rebuild_sidebar()
                self._select_nav(self.page)
            if manual:
                messagebox.showinfo("Vorlage", f"Auf Version {tpl['version']} aktualisiert." if changed or
                                    tpl["version"] != old else "Du hast schon den neuesten Stand.", parent=self)

        self._run_bg(lambda: vorlage.fetch(abo.get("id") or vorlage.VORLAGE_ID), done)

    def subscribe_dialog(self):
        self.configure(cursor="watch")

        def done(tpl, err):
            self.configure(cursor="")
            if err is not None:
                if getattr(err, "code", None) == 404:
                    msg = "Es wurde noch keine Vorlage veröffentlicht."
                else:
                    msg = f"Die Vorlage konnte nicht geladen werden (kein Internet?).\n\n{err}"
                messagebox.showwarning("Studiengang-Vorlage", msg, parent=self)
                return
            self._offer_subscribe(tpl)

        self._run_bg(vorlage.fetch, done)

    def _offer_subscribe(self, tpl):
        text = (f"«{tpl['name']}»  ·  Version {tpl['version']}\n\n"
                + "\n".join("•  " + line for line in vorlage.summary(tpl))
                + "\n\nFächer, KP und Übungen werden automatisch aktualisiert, wenn die Vorlage geändert wird. "
                  "Deine Noten und dein Aufgaben-Status bleiben privat auf deinem Laptop. Das Startdatum kannst "
                  "du pro Semester anpassen, falls du in einem anderen Jahr angefangen hast. Was du nicht "
                  "brauchst, kannst du ausblenden.")
        if self.data["semester"]:
            text += ("\n\nDu hast schon eigene Semester. Sollen sie ersetzt werden (Sicherung als "
                     "daten.vor-vorlage.json) oder bleiben?")
            buttons = [("Abbrechen", None, "ghost"), ("Behalten, Vorlage dazu", "add", "ghost"),
                       ("Ersetzen", "replace", "primary")]
        else:
            buttons = [("Abbrechen", None, "ghost"), ("Abonnieren", "add", "primary")]
        d = ChoiceDialog(self, "Studiengang-Vorlage", text, buttons)
        if not d.result:
            return
        if d.result == "replace" and model.DATA_FILE.exists():
            import shutil
            shutil.copy2(model.DATA_FILE, model.DATA_DIR / "daten.vor-vorlage.json")
        vorlage.subscribe(self.data, tpl, replace=d.result == "replace")
        self.data["willkommen_erledigt"] = True
        self.page = ("overview", None)
        self._vorlage_state = ""
        self.save()
        self._sync_job = self.after(vorlage.INTERVAL * 1000, self._sync_vorlage)

    def manage_abo(self):
        abo = self.data.get("abo") or {}
        upd = dt.datetime.fromtimestamp(abo["updated"]).strftime("%d.%m.%Y, %H:%M") if abo.get("updated") else "–"
        entfernt = abo.get("entfernt") or []
        text = (f"Du folgst der Vorlage «{abo.get('name', vorlage.VORLAGE_NAME)}».\n"
                f"Stand: Version {abo.get('version', '?')} vom {upd}.\n\n"
                "Polytracker schaut beim Start und danach stündlich nach Änderungen. Noten und Aufgaben-Status "
                "werden nie übertragen.")
        if entfernt:
            text += f"\n\n{len(entfernt)} Semester aus der Vorlage hast du gelöscht – sie werden nicht mehr geladen."
        buttons = [("Abo beenden", "stop", "danger"), ("Schliessen", None, "ghost")]
        if entfernt:
            buttons.append(("Gelöschte zurückholen", "restore", "ghost"))
        buttons.append(("Jetzt aktualisieren", "sync", "primary"))
        d = ChoiceDialog(self, "Studiengang-Vorlage", text, buttons)
        if d.result == "sync":
            self._sync_vorlage(manual=True)
        elif d.result == "restore":
            abo["entfernt"] = []
            self._sync_vorlage(manual=True)
        elif d.result == "stop" and messagebox.askyesno(
                "Abo beenden", "Alle Fächer, Übungen, Noten und Status bleiben bei dir – sie werden nur nicht "
                               "mehr automatisch aktualisiert und gelten danach als deine eigenen Einträge.\n\n"
                               "Abo beenden?", parent=self):
            vorlage.unsubscribe(self.data)
            self._vorlage_state = ""
            self.save()

    def manage_publish(self):
        """Nur für den Ersteller: Semester auswählen, die als Vorlage geteilt werden."""
        sems = self.data["semester"]
        if not sems:
            messagebox.showinfo("Als Vorlage teilen", "Lege zuerst Semester mit Fächern und Übungen an.", parent=self)
            return
        pub = self.data.get("vorlage_pub") or {}
        if not pub and not messagebox.askyesno(
                "Als Vorlage teilen",
                "Du kannst ausgewählte Semester als Vorlage teilen. Andere Polytracker-Nutzer können sie "
                "abonnieren und bekommen deine Änderungen an Fächern, KP und Übungen automatisch.\n\n"
                "Öffentlich abrufbar sind dann: Semester-Namen und Startdaten, Fächer mit KP und Prüfungsblock, "
                "Übungen mit Abgabe-Regel.\nNie geteilt: Noten, Bonus, Bemerkungen und dein Aufgaben-Status.\n\n"
                "Weiter?", parent=self):
            return
        chosen = set(pub.get("semester") or [s["id"] for s in sems[:4]])
        fields = [("name", "Name der Vorlage", "text", None)]
        fields += [(f"sem:{s['id']}", f"Teilen: {s['name']}", "check", None) for s in sems]
        vals = {"name": pub.get("name") or vorlage.VORLAGE_NAME}
        vals.update({f"sem:{s['id']}": s["id"] in chosen for s in sems})
        d = FormDialog(self, "Vorlage teilen", fields, vals)
        if not d.result:
            return
        ids = [s["id"] for s in sems if d.result[f"sem:{s['id']}"]]
        if not ids:
            if pub and messagebox.askyesno("Teilen beenden?", "Kein Semester ausgewählt. Automatisches Teilen "
                                           "beenden? Wer abonniert hat, behält den letzten Stand.", parent=self):
                self.data.pop("vorlage_pub", None)
                model.save(self.data)
                self._set_vorlage_state("")
            return
        self.data["vorlage_pub"] = {**pub, "name": d.result["name"], "semester": ids}
        model.save(self.data)
        self._auto_publish(manual=True)

    def _auto_publish(self, manual=False):
        """Ersteller: Vorlage hochladen, wenn sich Fächer/Übungen geändert haben (Noten/Status zählen nicht)."""
        self._pub_job = None
        pub = self.data.get("vorlage_pub")
        if not pub or not self.admin_token:
            return
        tpl = vorlage.build(self.data, pub["semester"], pub.get("name") or vorlage.VORLAGE_NAME)
        fp = vorlage.fingerprint(tpl)
        if fp == pub.get("fingerprint") and not manual:
            return
        self._set_vorlage_state("  · lädt hoch …")
        token = self.admin_token

        def done(res, err):
            if err is not None:
                self._set_vorlage_state("  · offline")
                self._pub_job = self.after(5 * 60 * 1000, self._auto_publish)  # später nochmals
                if manual:
                    messagebox.showwarning("Vorlage teilen", f"Hochladen hat nicht geklappt (kein Internet?). "
                                           f"Polytracker versucht es später automatisch nochmals.\n\n{err}",
                                           parent=self)
                return
            pub["fingerprint"] = fp
            pub["version"] = res.get("version")
            model.save(self.data)
            self._set_vorlage_state("")
            if manual:
                messagebox.showinfo("Vorlage teilen", f"Version {pub['version']} ist online.\n\nAb jetzt wird jede "
                                    "Änderung an Fächern und Übungen dieser Semester automatisch geteilt. Wer "
                                    "abonniert hat, bekommt sie beim nächsten Start bzw. innerhalb einer Stunde.",
                                    parent=self)

        self._run_bg(lambda: vorlage.publish(token, tpl), done)

    # ------------------------------------------------------------ Nutzungszählung
    def _ask_telemetry(self):
        ok = messagebox.askyesno(
            "Anonyme Nutzungszählung",
            "Darf die App anonym mitzählen, dass sie gerade benutzt wird?\n\n"
            "Dabei wird alle 5 Minuten nur eine zufällige ID und die App-Version gesendet – "
            "keine Namen, Noten oder Aufgaben. Ohne Internet passiert nichts.\n\n"
            "Du kannst das jederzeit unten in der Seitenleiste ändern.", parent=self)
        self.tcfg["erlaubt"] = bool(ok)
        telemetry.save_config(self.tcfg)
        if ok:
            self.hb.start()
        self._rebuild_sidebar()
        self._select_nav(self.page)

    def toggle_telemetry(self):
        self.tcfg["erlaubt"] = not (self.tcfg.get("erlaubt") is True)
        telemetry.save_config(self.tcfg)
        if self.tcfg["erlaubt"]:
            self.hb.start()
        else:
            self.hb.stop(say_bye=True)
        self._rebuild_sidebar()
        self._select_nav(self.page)

    def _poll_live(self, once=False):
        import threading

        box = {}

        def work():  # läuft im Hintergrund, fasst Tk nicht an
            try:
                box["data"] = telemetry.fetch_stats(self.admin_token)
            except Exception as e:  # noqa: BLE001
                box["data"] = {"fehler": str(e)}

        def check():  # läuft im Hauptthread
            if "data" in box:
                self._live = box["data"]
                self._show_live()
            else:
                self.after(200, check)

        threading.Thread(target=work, daemon=True).start()
        self.after(200, check)
        if not once:
            self.after(60_000, self._poll_live)

    def _show_live(self):
        lab = self._live_label
        if lab is None or not lab.winfo_exists():
            return
        d = self._live
        if d is None:
            lab.configure(text="●  Live: lädt …", bg=C["skip_bg"], fg=C["muted"])
        elif "fehler" in d:
            lab.configure(text="●  Live: nicht erreichbar", bg=C["skip_bg"], fg=C["muted"])
        else:
            lab.configure(text=f"●  {d['online']} gerade offen  ·  {d['heute']} heute  ·  {d['total']} gesamt",
                          bg=C["ok_bg"], fg=C["ok"])

    def _on_close(self):
        self.hb.stop(say_bye=True)
        self.destroy()

    def reset_data(self):
        """Alle Daten leeren und von null beginnen (mit Sicherung des alten Stands)."""
        if not messagebox.askyesno(
                "Neu beginnen",
                "Alle Semester, Fächer, Noten und Aufgaben werden aus der App entfernt, damit du von null "
                "beginnen kannst.\n\nDer bisherige Stand wird vorher als «daten.vor-neustart.json» im "
                "Daten-Ordner gesichert. Fortfahren?", icon="warning", parent=self):
            return
        if model.DATA_FILE.exists():
            model.DATA_FILE.replace(model.DATA_DIR / "daten.vor-neustart.json")
        self.data = model.empty_data()
        self.data["willkommen_erledigt"] = True
        self.page = ("overview", None)
        self.save()
        self.edit_studiengang()
        messagebox.showinfo("Los geht's", "Lege jetzt links mit «＋ Semester hinzufügen» dein erstes Semester an. "
                                          "Danach fügst du im Tab «Fächer & ECTS» die Fächer und im Tab "
                                          "«Übungen & Fristen» die wöchentlichen Abgaben hinzu.", parent=self)

    def _first_start(self):
        self.data["willkommen_erledigt"] = True
        default = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop", "ETH_Tracker.xlsx")
        if not os.path.exists(default):
            default = os.path.join(os.path.expanduser("~"), "Desktop", "ETH_Tracker.xlsx")
        if os.path.exists(default) and messagebox.askyesno(
                "Willkommen", f"Soll ich deine bisherigen Daten aus\n{default}\nübernehmen?\n\n"
                              "«Nein» startet mit einer leeren App.", parent=self):
            self.import_excel(default)
        else:
            self.save()
            if telemetry.TELEMETRY_URL and not self.admin_token and messagebox.askyesno(
                    "Willkommen", "Studierst du BSc Maschinenbau an der ETH?\n\nDann kannst du die fertige Vorlage "
                                  "mit Fächern, KP und wöchentlichen Übungen abonnieren.\n\n«Nein» startet mit einer "
                                  "leeren App.", parent=self):
                self.subscribe_dialog()


def _set_relaunch(win):
    """Sagt Windows, wie Polytracker neu gestartet wird.

    Ohne das merkt sich ein Taskleisten-Pin nur "pythonw.exe" (ohne Skript):
    das Logo fehlt und der Pin öffnet nichts. Mit diesen Fenster-Eigenschaften
    pinnt Windows den richtigen Befehl samt Logo.
    """
    import ctypes
    import sys
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort),
                    ("d3", ctypes.c_ushort), ("d4", ctypes.c_ubyte * 8)]

        def __init__(self, s):
            super().__init__()
            ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(self))

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                    ("r3", ctypes.c_ushort), ("val", ctypes.c_void_p), ("pad", ctypes.c_void_p)]

    fmt = GUID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")  # System.AppUserModel.*
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe" and (exe.parent / "pythonw.exe").exists():
        exe = exe.parent / "pythonw.exe"  # ohne schwarzes Konsolenfenster
    script = ASSETS.parent / "Polytracker.pyw"
    werte = [  # Reihenfolge: Neustart-Infos zuerst, die ID zuletzt
        (2, f'"{exe}" "{script}"'),            # RelaunchCommand
        (4, APP_NAME),                         # RelaunchDisplayNameResource
        (3, str(ASSETS / "polytracker.ico")),  # RelaunchIconResource
        (5, APP_ID),                           # ID
    ]

    hwnd = int(win.wm_frame(), 16)
    store = ctypes.c_void_p()
    iid = GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")  # IPropertyStore
    ctypes.oledll.shell32.SHGetPropertyStoreForWindow(
        wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(store))
    vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    set_value = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
                                   ctypes.POINTER(PROPVARIANT))(vtbl[6])
    commit = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p)(vtbl[7])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    try:
        for pid, text in werte:
            buf = ctypes.create_unicode_buffer(text)
            pv = PROPVARIANT(vt=31, val=ctypes.cast(buf, ctypes.c_void_p).value)  # VT_LPWSTR
            set_value(store, ctypes.byref(PROPERTYKEY(fmt, pid)), ctypes.byref(pv))
        commit(store)
    finally:
        release(store)


def main():
    try:  # scharfe Darstellung auf hochauflösenden Bildschirmen
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    try:  # Taskleiste zeigt das Polytracker-Logo statt des Python-Symbols
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:  # noqa: BLE001
        pass
    try:
        app = App()
    except Exception as e:  # noqa: BLE001
        # Ohne Konsole (pythonw) wäre ein Absturz sonst unsichtbar
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(f"{APP_NAME} konnte nicht starten",
                             f"Fehler beim Starten:\n{e}\n\nDeine Daten: {model.DATA_FILE}\n"
                             f"Eine Sicherung liegt im selben Ordner (daten.backup.json).")
        root.destroy()
        return
    try:  # Anheften an die Taskleiste: richtigen Startbefehl und Logo hinterlegen
        app.update_idletasks()
        _set_relaunch(app)
    except Exception:  # noqa: BLE001
        pass
    app.mainloop()
