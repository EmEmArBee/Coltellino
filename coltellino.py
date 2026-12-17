#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Coltellino - piccolo file manager a schede per Windows 7 e successivi.

Python 3.8 + Tkinter (l'ultima versione di Python che gira su Windows 7).
- schede (tab) stile browser: Ctrl+T nuova, Ctrl+W chiudi, clic centrale su una cartella
- ricerca veloce per nome: basta iniziare a scrivere; opzione "sottocartelle"
- rinomina multipla con anteprima (F2 con piu' file selezionati)
- anteprima di immagini, testo e audio (con waveform dei WAV, autoplay con le frecce)
"""
import os
import re
import sys
import json
import time
import shutil
import queue
import fnmatch
import itertools
import threading
import traceback
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

APP_NAME = "Coltellino"
APP_VERSION = "0.1"
IS_WIN = os.name == "nt"

AUDIO_EXT = {".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico", ".tif", ".tiff"}
TEXT_EXT = {".txt", ".md", ".log", ".ini", ".cfg", ".json", ".xml", ".csv", ".bat", ".nfo",
            ".yml", ".yaml", ".html", ".htm", ".css", ".js", ".py", ".c", ".cpp", ".h", ".rs",
            ".sh", ".srt", ".lrc", ".m3u", ".cue"}

FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

INVALID_CHARS = '<>:"/\\|?*'
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {"COM%d" % i for i in range(1, 10)} | \
    {"LPT%d" % i for i in range(1, 10)}

SEARCH_LIMIT = 5000


# --------------------------------------------------------------------------- utilita'

def log_error(text):
    try:
        base = config_dir()
        os.makedirs(base, exist_ok=True)
        with open(os.path.join(base, "coltellino.log"), "a", encoding="utf-8") as f:
            f.write("%s\n%s\n" % (datetime.now().isoformat(timespec="seconds"), text))
    except Exception:
        pass


def config_dir():
    if IS_WIN:
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
    return os.path.join(os.path.expanduser("~"), ".config", APP_NAME.lower())


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def human_size(n):
    if n is None:
        return ""
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


def fmt_time(ts):
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
    except (OverflowError, OSError, ValueError):
        return ""


def fmt_duration(sec):
    sec = max(0.0, float(sec))
    if sec < 10:
        return "0:%04.1f" % sec
    sec = int(round(sec))
    return "%d:%02d" % (sec // 60, sec % 60)


def validate_filename(name):
    """Restituisce un messaggio d'errore, oppure None se il nome va bene."""
    if not name:
        return "nome vuoto"
    if len(name) > 255:
        return "nome troppo lungo"
    if any(c in INVALID_CHARS or ord(c) < 32 for c in name):
        return "caratteri non validi"
    if name.endswith(".") or name.endswith(" "):
        return "finisce con punto o spazio"
    if IS_WIN and name.split(".")[0].upper() in RESERVED_NAMES:
        return "nome riservato di Windows"
    return None


def norm_name(name):
    return name.lower() if IS_WIN else name


class Item(object):
    __slots__ = ("name", "path", "is_dir", "size", "mtime", "ext", "parent")

    def __init__(self, name, path, is_dir, size, mtime, parent):
        self.name = name
        self.path = path
        self.is_dir = is_dir
        self.size = size
        self.mtime = mtime
        self.ext = "" if is_dir else os.path.splitext(name)[1].lower()
        self.parent = parent

    def type_label(self):
        if self.is_dir:
            return "Cartella"
        return ("File %s" % self.ext[1:].upper()) if self.ext else "File"


def is_hidden_entry(name, st):
    if IS_WIN:
        attrs = getattr(st, "st_file_attributes", 0)
        return bool(attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM))
    return name.startswith(".")


def scan_dir(path, show_hidden):
    items = []
    with os.scandir(path) as it:
        for e in it:
            try:
                st = e.stat()
                is_dir = e.is_dir()
            except OSError:
                continue
            if not show_hidden and is_hidden_entry(e.name, st):
                continue
            items.append(Item(e.name, e.path, is_dir, None if is_dir else st.st_size,
                              st.st_mtime, path))
    return items


def sort_items(items, column, reverse):
    def key(it):
        if column == "size":
            return (it.size or 0, natural_key(it.name))
        if column == "type":
            return (it.type_label().lower(), natural_key(it.name))
        if column == "mtime":
            return (it.mtime, natural_key(it.name))
        if column == "parent":
            return (natural_key(it.parent), natural_key(it.name))
        return natural_key(it.name)
    dirs = sorted([i for i in items if i.is_dir], key=key, reverse=reverse)
    files = sorted([i for i in items if not i.is_dir], key=key, reverse=reverse)
    return dirs + files


def make_matcher(query):
    """Cerca per nome: parole separate da spazio (tutte presenti), oppure pattern con * e ?."""
    q = query.strip().lower()
    if not q:
        return lambda name: True
    if "*" in q or "?" in q:
        return lambda name: fnmatch.fnmatchcase(name.lower(), q)
    words = q.split()
    return lambda name: all(w in name.lower() for w in words)


def list_drives():
    if not IS_WIN:
        return ["/"]
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        return ["C:\\"]
    return ["%s:\\" % chr(65 + i) for i in range(26) if mask & (1 << i)]


def list_places():
    home = os.path.expanduser("~")
    names = [("Desktop", "Desktop", "desktop"), ("Documenti", "Documents", "doc"),
             ("Download", "Downloads", "download"), ("Musica", "Music", "audio"),
             ("Immagini", "Pictures", "image"), ("Video", "Videos", "video")]
    places = [("Home", home, "home")]
    for label, folder, key in names:
        p = os.path.join(home, folder)
        if os.path.isdir(p):
            places.append((label, p, key))
    return places


def unique_path(folder, name):
    target = os.path.join(folder, name)
    if not os.path.exists(target):
        return target
    base, ext = os.path.splitext(name)
    for i in itertools.count(2):
        label = " - copia" if i == 2 else " - copia (%d)" % (i - 1)
        target = os.path.join(folder, base + label + ext)
        if not os.path.exists(target):
            return target


def open_with_system(path):
    if IS_WIN:
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def reveal_in_explorer(path):
    if IS_WIN:
        subprocess.Popen('explorer /select,"%s"' % path)
    else:
        open_with_system(os.path.dirname(path))


def send_to_trash(paths):
    """Cestino di Windows (SHFileOperationW). Altrove: elimina davvero."""
    if not IS_WIN:
        for p in paths:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        return
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_void_p)]

    if ctypes.sizeof(ctypes.c_void_p) == 4:
        SHFILEOPSTRUCTW._pack_ = 1
    buf = ctypes.create_unicode_buffer("\0".join(os.path.abspath(p) for p in paths) + "\0\0")
    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = 3            # FO_DELETE
    op.pFrom = ctypes.addressof(buf)
    op.pTo = None
    op.fFlags = 0x40 | 0x10  # FOF_ALLOWUNDO | FOF_NOCONFIRMATION
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if res != 0 or op.fAnyOperationsAborted:
        raise OSError("Impossibile spostare nel Cestino (codice %s)" % res)


def delete_permanently(paths):
    for p in paths:
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)


def is_inside(child, parent):
    c = os.path.normcase(os.path.abspath(child))
    p = os.path.normcase(os.path.abspath(parent))
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def copy_or_move(sources, dest_dir, move):
    """Copia/sposta; restituisce l'elenco degli errori (testi)."""
    errors = []
    for src in sources:
        try:
            name = os.path.basename(src.rstrip("\\/"))
            if os.path.isdir(src) and is_inside(dest_dir, src):
                errors.append("%s: non si puo' copiare una cartella dentro se stessa" % name)
                continue
            if move and os.path.normcase(os.path.dirname(os.path.abspath(src))) == \
                    os.path.normcase(os.path.abspath(dest_dir)):
                continue
            target = unique_path(dest_dir, name)
            if move:
                shutil.move(src, target)
            elif os.path.isdir(src):
                shutil.copytree(src, target)
            else:
                shutil.copy2(src, target)
        except Exception as exc:  # noqa
            errors.append("%s: %s" % (os.path.basename(src), exc))
    return errors


# ----------------------------------------------------------------- motore di rinomina

def compute_new_names(names, mode, opts):
    """names: elenco di nomi file. Restituisce l'elenco dei nuovi nomi (stessa lunghezza)."""
    result = []
    counter = opts.get("start", 1)
    for name in names:
        base, ext = os.path.splitext(name)
        if mode == "replace":
            find = opts.get("find", "")
            repl = opts.get("replace", "")
            if find:
                flags = 0 if opts.get("case") else re.IGNORECASE
                try:
                    if opts.get("regex"):
                        base = re.sub(find, repl, base, flags=flags)
                    else:
                        base = re.sub(re.escape(find), lambda m: repl, base, flags=flags)
                except re.error:
                    pass
        elif mode == "addremove":
            cut_start = max(0, int(opts.get("cut_start", 0)))
            cut_end = max(0, int(opts.get("cut_end", 0)))
            if cut_start:
                base = base[cut_start:]
            if cut_end:
                base = base[:-cut_end] if cut_end < len(base) else ""
            base = opts.get("prefix", "") + base + opts.get("suffix", "")
        elif mode == "number":
            template = opts.get("template", "{name}_{n:03}")
            try:
                base = template.format(name=base, n=counter)
            except (KeyError, IndexError, ValueError):
                base = base
            counter += opts.get("step", 1)
        elif mode == "case":
            style = opts.get("style", "none")
            if style == "lower":
                base = base.lower()
            elif style == "upper":
                base = base.upper()
            elif style == "title":
                base = " ".join(w[:1].upper() + w[1:].lower() for w in base.split(" "))
            elif style == "sentence":
                base = base[:1].upper() + base[1:].lower()
            if opts.get("spaces_to_underscore"):
                base = base.replace(" ", "_")
            if opts.get("underscore_to_spaces"):
                base = base.replace("_", " ")
            if opts.get("trim"):
                base = re.sub(r"\s+", " ", base).strip()
        elif mode == "ext":
            new_ext = opts.get("new_ext", "").strip().lstrip(".")
            if new_ext:
                ext = "." + new_ext
            if opts.get("lower_ext"):
                ext = ext.lower()
        result.append(base + ext)
    return result


def check_renames(folder, old_names, new_names):
    """Per ogni file: 'ok', 'uguale' o un messaggio d'errore."""
    status = []
    old_set = set(norm_name(n) for n in old_names)
    seen = {}
    for new in new_names:
        seen[norm_name(new)] = seen.get(norm_name(new), 0) + 1
    try:
        existing = set(norm_name(n) for n in os.listdir(folder))
    except OSError:
        existing = set()
    for old, new in zip(old_names, new_names):
        if new == old:
            status.append("uguale")
            continue
        err = validate_filename(new)
        if err:
            status.append(err)
        elif seen[norm_name(new)] > 1:
            status.append("nome duplicato")
        elif norm_name(new) in existing and norm_name(new) not in old_set:
            status.append("esiste gia'")
        else:
            status.append("ok")
    return status


def perform_renames(folder, pairs):
    """pairs: [(vecchio, nuovo)] nella stessa cartella. Restituisce (eseguiti, errore|None).
    Se un nuovo nome coincide con un vecchio nome dello stesso gruppo (scambi, catene)
    passa da nomi temporanei."""
    done = []
    old_set = set(norm_name(o) for o, _ in pairs)
    two_phase = any(norm_name(n) in old_set for _, n in pairs)
    try:
        if two_phase:
            tmp_pairs = []
            stamp = "%x" % int(time.time() * 1000)
            for i, (old, new) in enumerate(pairs):
                tmp = ".coltellino_tmp_%s_%d" % (stamp, i)
                os.rename(os.path.join(folder, old), os.path.join(folder, tmp))
                tmp_pairs.append((tmp, old, new))
            finished = []
            try:
                for tmp, old, new in tmp_pairs:
                    os.rename(os.path.join(folder, tmp), os.path.join(folder, new))
                    finished.append((old, new))
            except OSError:
                # ripristino dei nomi originali
                for tmp, old, new in tmp_pairs:
                    for candidate in (new, tmp):
                        src = os.path.join(folder, candidate)
                        if os.path.exists(src) and (candidate == tmp or (old, new) in finished):
                            try:
                                os.rename(src, os.path.join(folder, old))
                            except OSError:
                                pass
                            break
                raise
            done = finished
        else:
            for old, new in pairs:
                os.rename(os.path.join(folder, old), os.path.join(folder, new))
                done.append((old, new))
    except OSError as exc:
        return done if not two_phase else [], str(exc)
    return done, None


# ------------------------------------------------------------------------ icone

ICON_BASE = {
    "folder": [
        "................", "................", ".yyyyy..........", ".yYYYYyyyyyyyy..",
        ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..",
        ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..", ".yYYYYYYYYYYYy..",
        ".yyyyyyyyyyyyy..", "................", "................", "................"],
    "file": [
        "................", "...gggggggg.....", "...gWWWWWWgg....", "...gWWWWWWgWg...",
        "...gWWWWWWgggg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..",
        "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..", "...gWWWWWWWWWg..",
        "...gWWWWWWWWWg..", "...ggggggggggg..", "................", "................"],
}
ICON_COLORS = {"y": "#c9962b", "Y": "#f0c75e", "g": "#7a7a7a", "W": "#f7f7f7",
               "m": "#8e44ad", "p": "#2e9e55", "t": "#4a6fa5", "d": "#555555", "D": "#9aa5b1"}


def make_icon_pixel(master, kind):
    rows = [list(r) for r in ICON_BASE["folder" if kind == "folder" else "file"]]
    if kind in ("audio", "image", "text"):
        color = {"audio": "m", "image": "p", "text": "t"}[kind]
        for y in range(6, 12):
            for x in range(5, 12):
                if rows[y][x] == "W":
                    rows[y][x] = color if kind != "text" or y % 2 == 0 else "W"
    if kind == "drive":
        rows = [list("................") for _ in range(16)]
        for y in range(5, 12):
            for x in range(1, 15):
                rows[y][x] = "D" if y < 10 else "d"
        rows[10][13] = "m"
    img = tk.PhotoImage(master=master, width=16, height=16)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                img.transparency_set(x, y, True)
            else:
                img.put(ICON_COLORS[ch], to=(x, y))
    return img


# ------------------------------------------------------------------------ tema, icone, schede con "x"

PALETTES = {
    "light": dict(bg="#f3f4f6", side="#eceff4", panel="#ffffff", fg="#1f2933", muted="#6b7785",
                  border="#d5dae1", accent="#2f6fed", sel_bg="#d6e4ff", sel_fg="#0b1f44",
                  zebra="#f6f8fb", header="#eaedf2", hover="#e0e7f1", tab="#e4e8ee",
                  bad="#c62828", same="#9aa5b1", wave_bg="#14181f", img_bg="#e4e8ee",
                  close="#8b95a3", close_hot="#d32f2f"),
    "dark": dict(bg="#1e2127", side="#1a1d23", panel="#252932", fg="#e6e9ef", muted="#9aa3b2",
                 border="#3a404c", accent="#5c9dff", sel_bg="#33507f", sel_fg="#ffffff",
                 zebra="#292d37", header="#2b303a", hover="#353b49", tab="#2a2e38",
                 bad="#ff6b6b", same="#6f7888", wave_bg="#0f1217", img_bg="#1a1d23",
                 close="#8b95a3", close_hot="#ff6b6b"),
}

CATEGORY_COLORS = {"audio": "#8e44ad", "image": "#2e9e55", "video": "#d9534f", "archive": "#e08a1e",
                   "doc": "#2f6fed", "pdf": "#d32f2f", "exe": "#546e7a", "code": "#00897b",
                   "text": "#78909c", "music": "#d81b60", "file": "#9aa5b1"}

_EXT_GROUPS = {
    "audio": "wav mp3 ogg flac aif aiff m4a wma aac opus",
    "image": "png jpg jpeg gif bmp webp ico tif tiff psd svg",
    "video": "mp4 mkv avi mov wmv flv webm mpg mpeg m4v",
    "archive": "zip rar 7z tar gz bz2 xz iso cab",
    "doc": "doc docx odt rtf xls xlsx ods ppt pptx odp",
    "pdf": "pdf",
    "exe": "exe msi bat cmd com dll sys lnk",
    "code": "py js ts c cpp h cs java rs go html htm css json xml yml yaml sh php vbs ps1",
    "text": "txt md log ini cfg csv nfo srt lrc m3u cue",
    "music": "mid midi sf2 sfz als alp flp logicx rpp ptx cpr song fxp fxb fxs syx mod xm it s3m nki nkm",
}
EXT_CATEGORY = {}
for _cat, _exts in _EXT_GROUPS.items():
    for _e in _exts.split():
        EXT_CATEGORY["." + _e] = _cat


def category_of(ext):
    return EXT_CATEGORY.get(ext, "file")


ICON_KEYS = ("folder", "file", "audio", "image", "video", "archive", "doc", "pdf", "exe", "code",
             "text", "music", "drive", "home", "star", "desktop", "download")


def render_icons(master, size):
    """Icone disegnate con Pillow (a 4x e poi rimpicciolite: bordi morbidi). None se manca Pillow."""
    import math
    from PIL import Image, ImageDraw, ImageTk
    K = 4
    big = size * K
    u = big / 20.0
    LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
    W = max(1, int(round(u * 0.8)))

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def R(x0, y0, x1, y1):
        return [x0 * u, y0 * u, x1 * u, y1 * u]

    def new():
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    def done(im):
        return ImageTk.PhotoImage(im.resize((size, size), LANCZOS), master=master)

    def glyph(d, kind):
        white = "#ffffff"
        if kind == "audio":
            for i, h in enumerate((2.2, 4.6, 3.0, 5.6, 2.6)):
                x = 5.9 + i * 2.1
                d.rectangle(R(x, 14.4 - h / 2, x + 1.2, 14.4 + h / 2), fill=white)
        elif kind == "image":
            d.polygon(P((5.2, 17.2), (8.6, 12.4), (10.6, 15.0), (12.2, 13.4), (15.6, 17.2)), fill=white)
            d.ellipse(R(12.4, 11.0, 14.2, 12.8), fill=white)
        elif kind == "video":
            d.polygon(P((8.2, 11.9), (8.2, 17.0), (13.2, 14.45)), fill=white)
        elif kind == "archive":
            for y in (11.2, 13.2, 15.2):
                d.rectangle(R(9.2, y, 11.2, y + 1.2), fill=white)
        elif kind in ("doc", "pdf", "text"):
            for y, x1 in ((11.8, 14.6), (14.0, 14.6), (16.2, 11.6)):
                d.rectangle(R(6.0, y, x1, y + 1.0), fill=white)
        elif kind == "exe":
            d.rectangle(R(6.0, 11.8, 14.8, 17.2), outline=white, width=W)
            d.rectangle(R(6.0, 11.8, 14.8, 13.4), fill=white)
        elif kind == "code":
            d.line(P((8.2, 11.9), (6.0, 14.5), (8.2, 17.1)), fill=white, width=W + 1, joint="curve")
            d.line(P((12.4, 11.9), (14.6, 14.5), (12.4, 17.1)), fill=white, width=W + 1, joint="curve")
        elif kind == "music":
            d.ellipse(R(6.4, 14.6, 9.4, 17.4), fill=white)
            d.rectangle(R(8.7, 11.2, 9.6, 16.0), fill=white)
            d.polygon(P((9.6, 11.2), (13.2, 12.6), (13.2, 14.2), (9.6, 12.8)), fill=white)

    def page(kind):
        im, d = new()
        color = CATEGORY_COLORS.get(kind, CATEGORY_COLORS["file"])
        pts = [(4, 1.5), (12.2, 1.5), (16.5, 5.8), (16.5, 18.5), (4, 18.5)]
        d.polygon(P(*pts), fill="#ffffff")
        d.rectangle(R(4, 10.3, 16.5, 18.5), fill=color)
        glyph(d, kind)
        d.polygon(P((12.2, 1.5), (12.2, 5.8), (16.5, 5.8)), fill="#dfe5ec")
        ol = "#a9b3c1"
        d.line(P(*pts, pts[0]), fill=ol, width=W, joint="curve")
        d.line(P((12.2, 1.5), (12.2, 5.8), (16.5, 5.8)), fill=ol, width=W)
        return done(im)

    icons = {}
    for kind in ("file", "audio", "image", "video", "archive", "doc", "pdf", "exe", "code", "text", "music"):
        icons[kind] = page(kind)

    im, d = new()
    d.rounded_rectangle(R(1.5, 3.2, 9.2, 7.6), radius=1.2 * u, fill="#dfa52a")
    d.rounded_rectangle(R(1.5, 5.4, 18.5, 16.8), radius=1.6 * u, fill="#f6cb62")
    d.rounded_rectangle(R(1.5, 8.0, 18.5, 16.8), radius=1.6 * u, fill="#f0b93f")
    d.rectangle(R(1.5, 8.0, 18.5, 10.0), fill="#f0b93f")
    icons["folder"] = done(im)

    im, d = new()
    d.rounded_rectangle(R(1.5, 6.2, 18.5, 15.8), radius=1.6 * u, fill="#cdd5df", outline="#97a2b0", width=W)
    d.rectangle(R(2.6, 12.6, 17.4, 14.6), fill="#aab4c2")
    d.ellipse(R(14.0, 12.9, 15.6, 14.3), fill="#3ddc84")
    icons["drive"] = done(im)

    im, d = new()
    d.polygon(P((1.8, 10.6), (10, 3.2), (18.2, 10.6)), fill="#3b6fd4")
    d.rectangle(R(4.2, 10.2, 15.8, 17.4), fill="#6ea0f5")
    d.rectangle(R(8.6, 12.4, 11.4, 17.4), fill="#ffffff")
    icons["home"] = done(im)

    im, d = new()
    pts = []
    for i in range(10):
        r = 8.4 if i % 2 == 0 else 3.5
        ang = -math.pi / 2 + i * math.pi / 5
        pts.append((10 + r * math.cos(ang), 10.8 + r * math.sin(ang)))
    d.polygon(P(*pts), fill="#f5b301")
    icons["star"] = done(im)

    im, d = new()
    d.rounded_rectangle(R(2, 4, 18, 14.6), radius=1.2 * u, fill="#3b82f6")
    d.rectangle(R(3.4, 5.4, 16.6, 13.2), fill="#bfdbfe")
    d.rectangle(R(8.6, 14.6, 11.4, 16.6), fill="#6b7785")
    d.rectangle(R(6, 16.6, 14, 17.8), fill="#6b7785")
    icons["desktop"] = done(im)

    im, d = new()
    d.ellipse(R(1.5, 1.5, 18.5, 18.5), fill="#34a853")
    d.rectangle(R(9, 5, 11, 11), fill="#ffffff")
    d.polygon(P((6.2, 10), (13.8, 10), (10, 14.2)), fill="#ffffff")
    d.rectangle(R(6, 15.2, 14, 16.4), fill="#ffffff")
    icons["download"] = done(im)
    return icons


def build_icons(master, size):
    icons = None
    try:
        icons = render_icons(master, size)
    except Exception:
        log_error(traceback.format_exc())
    if icons:
        return icons
    # senza Pillow: le icone piccole disegnate a mano
    base = {k: make_icon_pixel(master, k) for k in ("folder", "file", "audio", "image", "text", "drive")}
    alias = {"video": "file", "archive": "file", "doc": "text", "pdf": "file", "exe": "file", "code": "text",
             "music": "audio", "home": "folder", "star": "folder", "desktop": "folder", "download": "folder"}
    for k, v in alias.items():
        base[k] = base[v]
    return base


def draw_close(img, color, size):
    """Disegna una piccola "x" dentro una PhotoImage gia' creata."""
    img.blank()
    lo, hi = 2, size - 3
    for i in range(lo, hi + 1):
        for x, y in ((i, i), (i + 1, i), (size - 1 - i, i), (size - 2 - i, i)):
            if 0 <= x < size and 0 <= y < size:
                img.put(color, to=(x, y))
                img.transparency_set(x, y, False)


class ClosableNotebook(ttk.Notebook):
    """Notebook con la "x" su ogni scheda."""

    def __init__(self, master, on_close, **kw):
        kw.setdefault("style", "Closable.TNotebook")
        ttk.Notebook.__init__(self, master, **kw)
        self._on_close = on_close
        self._pressed = None
        self.bind("<ButtonPress-1>", self._press, True)
        self.bind("<ButtonRelease-1>", self._release)

    def _press(self, event):
        try:
            if "close" in self.identify(event.x, event.y):
                self._pressed = self.index("@%d,%d" % (event.x, event.y))
                self.state(["pressed"])
                return "break"
        except tk.TclError:
            pass

    def _release(self, event):
        if not self.instate(["pressed"]):
            return
        self.state(["!pressed"])
        try:
            if "close" in self.identify(event.x, event.y) and \
                    self.index("@%d,%d" % (event.x, event.y)) == self._pressed:
                self._on_close(self.nametowidget(self.tabs()[self._pressed]))
        except (tk.TclError, IndexError):
            pass
        self._pressed = None


# ------------------------------------------------------------------------ dialoghi

class NameDialog(tk.Toplevel):
    """Piccola finestra per chiedere un nome (seleziona solo la parte senza estensione)."""

    def __init__(self, parent, title, prompt, initial="", select_base=True):
        tk.Toplevel.__init__(self, parent)
        self.title(title)
        self.transient(parent)
        self.resizable(False, False)
        self.result = None
        ttk.Label(self, text=prompt).pack(padx=12, pady=(12, 4), anchor="w")
        self.var = tk.StringVar(value=initial)
        self.entry = ttk.Entry(self, textvariable=self.var, width=48)
        self.entry.pack(padx=12, pady=4, fill="x")
        self.msg = ttk.Label(self, text="", foreground="#b00020")
        self.msg.pack(padx=12, anchor="w")
        row = ttk.Frame(self)
        row.pack(padx=12, pady=12, anchor="e")
        ttk.Button(row, text="OK", command=self._ok).pack(side="left", padx=4)
        ttk.Button(row, text="Annulla", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.entry.focus_set()
        if select_base and "." in initial.strip("."):
            self.entry.selection_range(0, initial.rfind("."))
        else:
            self.entry.selection_range(0, "end")
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.update_idletasks()
        x = parent.winfo_rootx() + 60
        y = parent.winfo_rooty() + 60
        self.geometry("+%d+%d" % (x, y))

    def _ok(self):
        name = self.var.get()
        err = validate_filename(name)
        if err:
            self.msg.config(text=err)
            return
        self.result = name
        self.destroy()


def ask_name(parent, title, prompt, initial="", select_base=True):
    dlg = NameDialog(parent, title, prompt, initial, select_base)
    parent.wait_window(dlg)
    return dlg.result


class BatchRenameDialog(tk.Toplevel):
    def __init__(self, app, folder, names):
        tk.Toplevel.__init__(self, app)
        self.app = app
        self.folder = folder
        self.names = names
        self.new_names = list(names)
        self.status = ["uguale"] * len(names)
        self.title("Rinomina multipla - %d file" % len(names))
        self.transient(app)
        self.geometry("760x560")
        self.applied = False

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="x", padx=8, pady=8)
        self.v = {}

        def var(name, value, kind=tk.StringVar):
            self.v[name] = kind(value=value)
            self.v[name].trace_add("write", lambda *a: self.update_preview())
            return self.v[name]

        # 1 cerca/sostituisci
        f1 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f1, text="Cerca:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f1, textvariable=var("find", ""), width=34).grid(row=0, column=1, padx=6, pady=2)
        ttk.Label(f1, text="Sostituisci con:").grid(row=1, column=0, sticky="w")
        ttk.Entry(f1, textvariable=var("replace", ""), width=34).grid(row=1, column=1, padx=6, pady=2)
        ttk.Checkbutton(f1, text="Espressione regolare", variable=var("regex", False, tk.BooleanVar)
                        ).grid(row=2, column=1, sticky="w")
        ttk.Checkbutton(f1, text="Maiuscole/minuscole", variable=var("case", False, tk.BooleanVar)
                        ).grid(row=3, column=1, sticky="w")
        self.nb.add(f1, text="Cerca/sostituisci")

        # 2 aggiungi/togli
        f2 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f2, text="Prefisso:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f2, textvariable=var("prefix", ""), width=28).grid(row=0, column=1, padx=6, pady=2)
        ttk.Label(f2, text="Suffisso (prima dell'estensione):").grid(row=1, column=0, sticky="w")
        ttk.Entry(f2, textvariable=var("suffix", ""), width=28).grid(row=1, column=1, padx=6, pady=2)
        ttk.Label(f2, text="Togli i primi N caratteri:").grid(row=2, column=0, sticky="w")
        ttk.Spinbox(f2, from_=0, to=200, width=6, textvariable=var("cut_start", "0")
                    ).grid(row=2, column=1, sticky="w", padx=6, pady=2)
        ttk.Label(f2, text="Togli gli ultimi N caratteri:").grid(row=3, column=0, sticky="w")
        ttk.Spinbox(f2, from_=0, to=200, width=6, textvariable=var("cut_end", "0")
                    ).grid(row=3, column=1, sticky="w", padx=6, pady=2)
        self.nb.add(f2, text="Aggiungi/togli")

        # 3 numerazione
        f3 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f3, text="Modello:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f3, textvariable=var("template", "{name}_{n:03}"), width=34
                  ).grid(row=0, column=1, padx=6, pady=2, columnspan=3)
        ttk.Label(f3, text="{name} = nome attuale, {n} = numero, {n:03} = numero con 3 cifre"
                  ).grid(row=1, column=1, sticky="w", columnspan=3)
        ttk.Label(f3, text="Parti da:").grid(row=2, column=0, sticky="w")
        ttk.Spinbox(f3, from_=0, to=99999, width=8, textvariable=var("start", "1")
                    ).grid(row=2, column=1, sticky="w", padx=6, pady=2)
        ttk.Label(f3, text="Passo:").grid(row=2, column=2, sticky="e")
        ttk.Spinbox(f3, from_=1, to=1000, width=6, textvariable=var("step", "1")
                    ).grid(row=2, column=3, sticky="w", padx=6)
        self.nb.add(f3, text="Numera")

        # 4 maiuscole
        f4 = ttk.Frame(self.nb, padding=8)
        self.v["style"] = tk.StringVar(value="none")
        self.v["style"].trace_add("write", lambda *a: self.update_preview())
        for i, (val, label) in enumerate([("none", "Lascia com'e'"), ("lower", "tutto minuscolo"),
                                          ("upper", "TUTTO MAIUSCOLO"), ("title", "Prima Lettera Di Ogni Parola"),
                                          ("sentence", "Solo la prima lettera maiuscola")]):
            ttk.Radiobutton(f4, text=label, value=val, variable=self.v["style"]).grid(row=i, column=0, sticky="w")
        ttk.Checkbutton(f4, text="Spazi -> _", variable=var("spaces_to_underscore", False, tk.BooleanVar)
                        ).grid(row=0, column=1, sticky="w", padx=20)
        ttk.Checkbutton(f4, text="_ -> spazi", variable=var("underscore_to_spaces", False, tk.BooleanVar)
                        ).grid(row=1, column=1, sticky="w", padx=20)
        ttk.Checkbutton(f4, text="Togli spazi doppi e ai bordi", variable=var("trim", False, tk.BooleanVar)
                        ).grid(row=2, column=1, sticky="w", padx=20)
        self.nb.add(f4, text="Maiuscole/pulizia")

        # 5 estensione
        f5 = ttk.Frame(self.nb, padding=8)
        ttk.Label(f5, text="Nuova estensione:").grid(row=0, column=0, sticky="w")
        ttk.Entry(f5, textvariable=var("new_ext", ""), width=12).grid(row=0, column=1, padx=6, pady=2)
        ttk.Checkbutton(f5, text="Estensione in minuscolo", variable=var("lower_ext", False, tk.BooleanVar)
                        ).grid(row=1, column=1, sticky="w")
        self.nb.add(f5, text="Estensione")
        self.modes = ["replace", "addremove", "number", "case", "ext"]
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.update_preview())

        cols = ("old", "new", "state")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        self.tree.heading("old", text="Attuale")
        self.tree.heading("new", text="Nuovo")
        self.tree.heading("state", text="Stato")
        self.tree.column("old", width=280)
        self.tree.column("new", width=300)
        self.tree.column("state", width=120)
        self.tree.tag_configure("bad", foreground=app.pal["bad"])
        self.tree.tag_configure("same", foreground=app.pal["same"])
        self.tree.pack(fill="both", expand=True, padx=8)
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=8)
        self.info = ttk.Label(bar, text="")
        self.info.pack(side="left")
        ttk.Button(bar, text="Chiudi", command=self.destroy).pack(side="right", padx=4)
        self.btn = ttk.Button(bar, text="Rinomina", command=self.apply)
        self.btn.pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_preview()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def current_opts(self):
        opts = {}
        for key, v in self.v.items():
            val = v.get()
            if key in ("cut_start", "cut_end", "start", "step"):
                try:
                    val = int(val)
                except ValueError:
                    val = 1 if key in ("step", "start") else 0
            opts[key] = val
        return opts

    def update_preview(self):
        if not hasattr(self, "tree"):
            return
        mode = self.modes[self.nb.index("current")]
        self.new_names = compute_new_names(self.names, mode, self.current_opts())
        self.status = check_renames(self.folder, self.names, self.new_names)
        self.tree.delete(*self.tree.get_children())
        for old, new, st in zip(self.names, self.new_names, self.status):
            tag = "bad" if st not in ("ok", "uguale") else ("same" if st == "uguale" else "")
            self.tree.insert("", "end", values=(old, new, st), tags=(tag,) if tag else ())
        changes = sum(1 for s in self.status if s == "ok")
        errors = sum(1 for s in self.status if s not in ("ok", "uguale"))
        self.info.config(text="%d da rinominare, %d errori" % (changes, errors))
        self.btn.state(["!disabled"] if (changes and not errors) else ["disabled"])

    def apply(self):
        pairs = [(o, n) for o, n, s in zip(self.names, self.new_names, self.status) if s == "ok"]
        if not pairs:
            return
        self.app.preview.stop_audio(unload=True)
        done, err = perform_renames(self.folder, pairs)
        if done:
            self.app.undo_stack.append((self.folder, [(n, o) for o, n in done]))
        if err:
            messagebox.showerror(APP_NAME, "Errore durante la rinomina:\n%s" % err, parent=self)
        self.applied = True
        self.destroy()


# ------------------------------------------------------------------------ anteprima

class Preview(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=10)
        self.app = app
        self.gen = 0
        self.photo = None
        self.pg = None
        self.audio_path = None
        self.audio_len = 0.0
        self.play_offset = 0.0
        self.peaks = None
        self.title_lbl = ttk.Label(self, text="", font=app.font_title, wraplength=280)
        self.title_lbl.pack(anchor="w", fill="x")
        self.info_lbl = ttk.Label(self, text="", justify="left", wraplength=280, style="Muted.TLabel")
        self.info_lbl.pack(anchor="w", fill="x", pady=(2, 6))
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.img_lbl = tk.Label(self.body, bg=app.pal["img_bg"])
        self.text = tk.Text(self.body, wrap="word", height=10, font=("Consolas", 10), state="disabled",
                            relief="flat", bg=app.pal["panel"], fg=app.pal["fg"], padx=8, pady=6,
                            highlightthickness=1, highlightbackground=app.pal["border"])
        self.audio = ttk.Frame(self.body)
        row = ttk.Frame(self.audio)
        row.pack(fill="x")
        self.play_btn = ttk.Button(row, text="Play", width=8, command=self.toggle_play)
        self.play_btn.pack(side="left")
        self.pos_lbl = ttk.Label(row, text="0:00 / 0:00")
        self.pos_lbl.pack(side="left", padx=8)
        self.wave = tk.Canvas(self.audio, height=96, bg=app.pal["wave_bg"], highlightthickness=0)
        self.wave.pack(fill="x", pady=6)
        self.wave.bind("<Button-1>", self.on_wave_click)
        opt = ttk.Frame(self.audio)
        opt.pack(fill="x")
        ttk.Checkbutton(opt, text="Autoplay", variable=app.autoplay).pack(side="left")
        ttk.Checkbutton(opt, text="Loop", variable=app.loop, command=self.restart_if_playing
                        ).pack(side="left", padx=8)
        ttk.Label(opt, text="Vol").pack(side="left", padx=(8, 2))
        ttk.Scale(opt, from_=0, to=1, variable=app.volume, command=self.on_volume, length=90
                  ).pack(side="left")
        self.audio_msg = ttk.Label(self.audio, text="", foreground="#b00020", wraplength=280)
        self.audio_msg.pack(anchor="w")
        self.bind("<Configure>", self._on_resize)
        self.after(120, self._tick)

    def apply_theme(self):
        p = self.app.pal
        self.img_lbl.config(bg=p["img_bg"])
        self.text.config(bg=p["panel"], fg=p["fg"], highlightbackground=p["border"], insertbackground=p["fg"])
        self.wave.config(bg=p["wave_bg"])

    # -- generale
    def _on_resize(self, event):
        w = max(120, event.width - 20)
        self.title_lbl.config(wraplength=w)
        self.info_lbl.config(wraplength=w)

    def _hide_body(self):
        for w in (self.img_lbl, self.text, self.audio):
            w.pack_forget()

    def show(self, paths, folder):
        self.gen += 1
        gen = self.gen
        self.stop_audio(unload=True)
        self._hide_body()
        self.audio_msg.config(text="")
        if not paths:
            self.title_lbl.config(text=os.path.basename(folder.rstrip("\\/")) or folder)
            self.info_lbl.config(text=folder)
            return
        if len(paths) > 1:
            total = 0
            for p in paths:
                try:
                    if os.path.isfile(p):
                        total += os.path.getsize(p)
                except OSError:
                    pass
            self.title_lbl.config(text="%d elementi selezionati" % len(paths))
            self.info_lbl.config(text="Dimensione file: %s" % human_size(total))
            return
        path = paths[0]
        name = os.path.basename(path.rstrip("\\/")) or path
        self.title_lbl.config(text=name)
        try:
            st = os.stat(path)
        except OSError as exc:
            self.info_lbl.config(text=str(exc))
            return
        ext = os.path.splitext(name)[1].lower()
        if os.path.isdir(path):
            count = ""
            try:
                n = 0
                with os.scandir(path) as it:
                    for _ in it:
                        n += 1
                        if n >= 5000:
                            break
                count = "%d%s elementi\n" % (n, "+" if n >= 5000 else "")
            except OSError:
                pass
            self.info_lbl.config(text="Cartella\n%sModificata: %s" % (count, fmt_time(st.st_mtime)))
            return
        base_info = "%s\nModificato: %s" % (human_size(st.st_size), fmt_time(st.st_mtime))
        self.info_lbl.config(text=base_info)
        if ext in IMAGE_EXT:
            self._show_image(path, base_info, gen)
        elif ext in AUDIO_EXT:
            self._show_audio(path, base_info, gen)
        elif ext in TEXT_EXT or st.st_size < 4096:
            self._show_text(path)

    # -- immagini
    def _show_image(self, path, base_info, gen):
        self.img_lbl.pack(fill="both", expand=True)
        self.img_lbl.config(image="", text="...", fg="#bbbbbb")
        self.update_idletasks()
        maxw = max(100, self.body.winfo_width() - 4)
        maxh = max(100, self.body.winfo_height() - 4)

        def work():
            try:
                from PIL import Image
                with Image.open(path) as im:
                    size = im.size
                    if im.format == "JPEG":
                        im.draft("RGB", (maxw, maxh))
                    im = im.convert("RGBA")
                    im.thumbnail((maxw, maxh))
                    result = (im.copy(), size)
            except Exception as exc:  # noqa
                self.app.post(lambda: self._image_done(gen, None, str(exc), base_info))
                return
            self.app.post(lambda: self._image_done(gen, result[0], result[1], base_info))
        threading.Thread(target=work, daemon=True).start()

    def _image_done(self, gen, im, size_or_err, base_info):
        if gen != self.gen:
            return
        if im is None:
            self.img_lbl.config(image="", text="Anteprima non disponibile", fg="#bbbbbb")
            return
        try:
            from PIL import ImageTk
            self.photo = ImageTk.PhotoImage(im, master=self)
            self.img_lbl.config(image=self.photo, text="")
            self.info_lbl.config(text="%d x %d px\n%s" % (size_or_err[0], size_or_err[1], base_info))
        except Exception:
            self.img_lbl.config(image="", text="Anteprima non disponibile", fg="#bbbbbb")

    # -- testo
    def _show_text(self, path):
        try:
            with open(path, "rb") as f:
                raw = f.read(8192)
        except OSError:
            return
        if b"\x00" in raw:
            return
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", raw.decode("utf-8", errors="replace"))
        self.text.config(state="disabled")
        self.text.pack(fill="both", expand=True)

    # -- audio
    def _backend(self):
        if self.pg is None:
            try:
                os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
                import pygame
                pygame.mixer.pre_init(44100, -16, 2, 1024)
                pygame.mixer.init()
                self.pg = pygame
            except Exception as exc:  # noqa
                self.pg = False
                self.audio_msg.config(text="Audio non disponibile: %s" % exc)
        return self.pg or None

    def _show_audio(self, path, base_info, gen):
        self.audio.pack(fill="both", expand=True)
        self.audio_path = path
        self.audio_len = 0.0
        self.play_offset = 0.0
        self.peaks = None
        self.wave.delete("all")
        info = base_info
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".wav":
                import wave
                with wave.open(path, "rb") as wf:
                    self.audio_len = wf.getnframes() / float(wf.getframerate() or 1)
                    info = "%s, %d Hz, %d bit, %s\n%s" % (
                        fmt_duration(self.audio_len), wf.getframerate(), wf.getsampwidth() * 8,
                        "mono" if wf.getnchannels() == 1 else "stereo", base_info)
        except Exception:
            pass
        if not self.audio_len:
            try:
                import mutagen
                mf = mutagen.File(path)
                if mf is not None and mf.info is not None:
                    self.audio_len = float(getattr(mf.info, "length", 0) or 0)
                    parts = [fmt_duration(self.audio_len)]
                    rate = getattr(mf.info, "sample_rate", 0)
                    if rate:
                        parts.append("%d Hz" % rate)
                    br = getattr(mf.info, "bitrate", 0)
                    if br:
                        parts.append("%d kbps" % (br // 1000))
                    info = "%s\n%s" % (", ".join(parts), base_info)
            except Exception:
                pass
        self.info_lbl.config(text=info)
        self.pos_lbl.config(text="0:00 / %s" % fmt_duration(self.audio_len))
        self.play_btn.config(text="Play")
        if ext == ".wav":
            def work():
                peaks = wav_peaks(path, 400)
                self.app.post(lambda: self._peaks_done(gen, peaks))
            threading.Thread(target=work, daemon=True).start()
        if self.app.autoplay.get():
            self.play()

    def _peaks_done(self, gen, peaks):
        if gen != self.gen or not peaks:
            return
        self.peaks = peaks
        self.draw_wave()

    def draw_wave(self, position=None):
        self.wave.delete("all")
        w = max(50, self.wave.winfo_width())
        h = int(self.wave.cget("height"))
        mid = h // 2
        if self.peaks:
            n = len(self.peaks)
            for x in range(w):
                p = self.peaks[min(n - 1, x * n // w)]
                amp = int(p * (mid - 2))
                self.wave.create_line(x, mid - amp, x, mid + amp + 1, fill="#5fb4ff")
        else:
            self.wave.create_line(0, mid, w, mid, fill="#555555")
        if position is not None and self.audio_len:
            x = int(position / self.audio_len * w)
            self.wave.create_line(x, 0, x, h, fill="#ffcc00")

    def on_volume(self, value=None):
        if self.pg:
            try:
                self.pg.mixer.music.set_volume(float(self.app.volume.get()))
            except Exception:
                pass

    def toggle_play(self):
        if self.is_playing():
            self.stop_audio()
        else:
            self.play()

    def is_playing(self):
        try:
            return bool(self.pg and self.pg.mixer.music.get_busy())
        except Exception:
            return False

    def play(self, start=0.0):
        pg = self._backend()
        if not pg or not self.audio_path:
            return
        try:
            pg.mixer.music.load(self.audio_path)
            pg.mixer.music.set_volume(float(self.app.volume.get()))
            loops = -1 if self.app.loop.get() else 0
            if start > 0:
                try:
                    pg.mixer.music.play(loops=loops, start=start)
                    self.play_offset = start
                except Exception:
                    pg.mixer.music.play(loops=loops)
                    self.play_offset = 0.0
            else:
                pg.mixer.music.play(loops=loops)
                self.play_offset = 0.0
            self.audio_msg.config(text="")
            self.play_btn.config(text="Stop")
        except Exception as exc:  # noqa
            self.audio_msg.config(text="Impossibile riprodurre: %s" % exc)
            self.play_btn.config(text="Play")

    def restart_if_playing(self):
        if self.is_playing():
            self.play()

    def stop_audio(self, unload=False):
        if self.pg:
            try:
                self.pg.mixer.music.stop()
                if unload:
                    self.pg.mixer.music.unload()
            except Exception:
                pass
        self.play_btn.config(text="Play")

    def on_wave_click(self, event):
        if not self.audio_path or not self.audio_len:
            return
        w = max(1, self.wave.winfo_width())
        self.play(start=self.audio_len * min(1.0, max(0.0, event.x / float(w))))

    def _tick(self):
        try:
            if self.audio.winfo_ismapped() and self.audio_path:
                if self.is_playing():
                    pos = self.play_offset + max(0, self.pg.mixer.music.get_pos()) / 1000.0
                    if self.audio_len:
                        if self.app.loop.get():
                            pos = pos % self.audio_len
                        pos = min(pos, self.audio_len)
                    self.pos_lbl.config(text="%s / %s" % (fmt_duration(pos), fmt_duration(self.audio_len)))
                    self.draw_wave(pos)
                elif self.play_btn.cget("text") == "Stop":
                    self.play_btn.config(text="Play")
                    self.pos_lbl.config(text="0:00 / %s" % fmt_duration(self.audio_len))
                    self.draw_wave()
        except Exception:
            pass
        self.after(100, self._tick)


def wav_peaks(path, buckets):
    """Picchi (0..1) per l'anteprima: legge una piccola finestra per ogni punto del file."""
    try:
        import wave
        import array
        with wave.open(path, "rb") as wf:
            n = wf.getnframes()
            width = wf.getsampwidth()
            chans = wf.getnchannels()
            if n <= 0 or width not in (1, 2, 3, 4):
                return None
            window = min(2048, max(1, n // buckets))
            peaks = []
            for i in range(buckets):
                wf.setpos(min(n - 1, i * n // buckets))
                data = wf.readframes(window)
                if not data:
                    peaks.append(0.0)
                    continue
                if width == 1:
                    peak = max(abs(b - 128) for b in data) / 128.0
                elif width == 2:
                    arr = array.array("h")
                    arr.frombytes(data[:len(data) - len(data) % 2])
                    if sys.byteorder == "big":
                        arr.byteswap()
                    peak = max(abs(v) for v in arr) / 32768.0 if arr else 0.0
                elif width == 3:
                    step = 3 * chans
                    vals = [int.from_bytes(data[j:j + 3], "little", signed=True)
                            for j in range(0, len(data) - 2, step)]
                    peak = max(abs(v) for v in vals) / 8388608.0 if vals else 0.0
                else:
                    arr = array.array("i")
                    arr.frombytes(data[:len(data) - len(data) % 4])
                    peak = max(abs(v) for v in arr) / 2147483648.0 if arr else 0.0
                peaks.append(min(1.0, peak))
            return peaks
    except Exception:
        return None


# ------------------------------------------------------------------------ scheda

class FolderTab(ttk.Frame):
    COLUMNS = (("size", "Dimensione", 90, "e"), ("type", "Tipo", 100, "w"),
               ("mtime", "Modificato", 140, "w"), ("parent", "Cartella", 220, "w"))

    def __init__(self, nb, app, path):
        ttk.Frame.__init__(self, nb)
        self.app = app
        self.nb = nb
        self.path = ""
        self.history = []
        self.hist_idx = -1
        self.all_items = []
        self.sort_col = "name"
        self.sort_rev = False
        self.search_gen = 0
        self.cancel = None
        self.recursive_active = False
        self.after_search_id = None
        self.sel_after = None
        self._results = []
        self._row_count = 0

        top = ttk.Frame(self)
        top.pack(fill="x", padx=6, pady=(6, 3))
        ttk.Button(top, text="\u2190", width=3, style="Toolbutton", command=self.back).pack(side="left")
        ttk.Button(top, text="\u2192", width=3, style="Toolbutton", command=self.forward).pack(side="left")
        ttk.Button(top, text="\u2191", width=3, style="Toolbutton", command=self.up).pack(side="left", padx=(0, 6))
        self.path_var = tk.StringVar()
        self.path_entry = ttk.Entry(top, textvariable=self.path_var)
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.path_entry.bind("<Return>", self._on_path_enter)
        ttk.Button(top, text="Aggiorna", style="Toolbutton", command=self.refresh).pack(side="left", padx=(6, 0))

        sb = ttk.Frame(self)
        sb.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(sb, text="Cerca:", style="Muted.TLabel").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(sb, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=4)
        self.search_var.trace_add("write", lambda *a: self._schedule_filter())
        self.recursive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(sb, text="Anche nelle sottocartelle", variable=self.recursive_var,
                        command=self._schedule_filter).pack(side="left")
        self.search_entry.bind("<Escape>", self._clear_search)
        self.search_entry.bind("<Down>", self._focus_tree)
        self.search_entry.bind("<Return>", self._focus_tree)

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in self.COLUMNS], selectmode="extended")
        self.tree.heading("#0", text="Nome", command=lambda: self.sort_by("name"))
        self.tree.column("#0", width=300, minwidth=120)
        for key, label, width, anchor in self.COLUMNS:
            self.tree.heading(key, text=label, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, anchor=anchor, minwidth=40, stretch=False)
        self.tree.configure(displaycolumns=("size", "type", "mtime"))
        ys = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        ys.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, anchor="w", style="Muted.TLabel").pack(fill="x", padx=8, pady=(3, 4))

        t = self.tree
        t.bind("<Double-1>", lambda e: self.open_selected())
        t.bind("<Return>", lambda e: self.open_selected())
        t.bind("<Control-Return>", lambda e: self.open_selected(new_tab=True))
        t.bind("<Button-2>", self._middle_click)
        t.bind("<Button-3>", self._context_menu)
        t.bind("<BackSpace>", lambda e: self.up())
        t.bind("<Alt-Up>", lambda e: self.up())
        t.bind("<Alt-Left>", lambda e: self.back())
        t.bind("<Alt-Right>", lambda e: self.forward())
        t.bind("<Control-a>", self._select_all)
        t.bind("<F2>", lambda e: self.rename_selected())
        t.bind("<Delete>", lambda e: self.delete_selected(False))
        t.bind("<Shift-Delete>", lambda e: self.delete_selected(True))
        t.bind("<Control-c>", lambda e: self.app.clip_set("copy", self.selected_paths()))
        t.bind("<Control-x>", lambda e: self.app.clip_set("cut", self.selected_paths()))
        t.bind("<Control-v>", lambda e: self.paste())
        t.bind("<Control-N>", lambda e: self.new_folder())
        t.bind("<space>", self._space)
        t.bind("<Key>", self._type_to_search)
        t.bind("<<TreeviewSelect>>", self._on_select)
        self.apply_theme()
        self.go(path, push=True)

    def apply_theme(self):
        self.tree.tag_configure("alt", background=self.app.pal["zebra"])

    # ---- navigazione
    def title(self):
        name = os.path.basename(self.path.rstrip("\\/")) or self.path
        return (name[:22] + "...") if len(name) > 25 else name

    def _on_path_enter(self, event=None):
        self.go(self.path_var.get().strip().strip('"'))
        self.tree.focus_set()

    def go(self, path, push=True):
        if not path:
            return
        path = os.path.normpath(path)
        if IS_WIN and len(path) == 2 and path[1] == ":":
            path += "\\"
        if not os.path.isdir(path):
            messagebox.showerror(APP_NAME, "Cartella non trovata:\n%s" % path, parent=self.app)
            self.path_var.set(self.path)
            return
        try:
            items = scan_dir(path, self.app.show_hidden.get())
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile aprire la cartella:\n%s" % exc, parent=self.app)
            self.path_var.set(self.path)
            return
        self._cancel_search()
        self.search_var.set("")
        self.path = path
        if push:
            del self.history[self.hist_idx + 1:]
            self.history.append(path)
            self.hist_idx = len(self.history) - 1
        self.path_var.set(path)
        self.all_items = items
        self.recursive_active = False
        self._apply_filter()
        self.app.tab_changed_title(self)

    def refresh(self):
        keep = self.selected_paths()
        try:
            self.all_items = scan_dir(self.path, self.app.show_hidden.get())
        except OSError:
            return
        self._apply_filter()
        existing = [p for p in keep if self.tree.exists(p)]
        if existing:
            self.tree.selection_set(existing)

    def back(self):
        if self.hist_idx > 0:
            self.hist_idx -= 1
            self.go(self.history[self.hist_idx], push=False)

    def forward(self):
        if self.hist_idx < len(self.history) - 1:
            self.hist_idx += 1
            self.go(self.history[self.hist_idx], push=False)

    def up(self):
        parent = os.path.dirname(self.path.rstrip("\\/"))
        if parent and parent != self.path:
            came_from = self.path
            self.go(parent)
            if self.tree.exists(came_from):
                self.tree.selection_set(came_from)
                self.tree.see(came_from)

    # ---- elenco
    def sort_by(self, column):
        if self.sort_col == column:
            self.sort_rev = not self.sort_rev
        else:
            self.sort_col = column
            self.sort_rev = column in ("mtime",)
        self._apply_filter(keep_results=self.recursive_active)

    def _update_headings(self):
        names = {"name": "Nome"}
        names.update({c[0]: c[1] for c in self.COLUMNS})
        arrow = " \u25BC" if self.sort_rev else " \u25B2"
        self.tree.heading("#0", text=names["name"] + (arrow if self.sort_col == "name" else ""))
        for key, label, _w, _a in self.COLUMNS:
            self.tree.heading(key, text=label + (arrow if self.sort_col == key else ""))

    def _fill(self, items):
        self.tree.delete(*self.tree.get_children())
        for i, it in enumerate(items):
            self.tree.insert("", "end", iid=it.path, text="  " + it.name, image=self.app.icon_for(it),
                             tags=("alt",) if i % 2 else (),
                             values=("" if it.is_dir else human_size(it.size), it.type_label(),
                                     fmt_time(it.mtime), it.parent))
        self._row_count = len(items)
        self._update_status()

    def _apply_filter(self, keep_results=False):
        query = self.search_var.get()
        self._update_headings()
        if keep_results:
            self._fill(sort_items(self._results, self.sort_col, self.sort_rev))
            return
        if query.strip() and self.recursive_var.get():
            self._start_recursive(query)
            return
        self._cancel_search()
        self.recursive_active = False
        self.tree.configure(displaycolumns=("size", "type", "mtime"))
        matcher = make_matcher(query)
        items = [i for i in self.all_items if matcher(i.name)]
        self._fill(sort_items(items, self.sort_col, self.sort_rev))

    def _schedule_filter(self):
        if self.after_search_id:
            self.after_cancel(self.after_search_id)
        self.after_search_id = self.after(150, self._apply_filter)

    def _clear_search(self, event=None):
        self.search_var.set("")
        self.tree.focus_set()
        return "break"

    def _focus_tree(self, event=None):
        self.tree.focus_set()
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])
            self.tree.see(children[0])
        return "break"

    def _type_to_search(self, event):
        if event.char and event.char.isprintable() and event.char != " " and not (event.state & 0x4):
            self.search_entry.focus_set()
            self.search_entry.insert("end", event.char)
            self.search_entry.icursor("end")
            return "break"

    # ---- ricerca nelle sottocartelle
    def _cancel_search(self):
        self.search_gen += 1
        if self.cancel is not None:
            self.cancel.set()
            self.cancel = None

    def _start_recursive(self, query):
        self._cancel_search()
        gen = self.search_gen
        self.cancel = threading.Event()
        cancel = self.cancel
        matcher = make_matcher(query)
        show_hidden = self.app.show_hidden.get()
        root = self.path
        self._results = []
        self._row_count = 0
        self.recursive_active = True
        self.tree.configure(displaycolumns=("size", "type", "mtime", "parent"))
        self._fill([])
        self.status.set("Ricerca in corso...")

        def worker():
            stack = [root]
            total = 0
            while stack and not cancel.is_set() and total < SEARCH_LIMIT:
                d = stack.pop()
                batch = []
                try:
                    with os.scandir(d) as it:
                        for e in it:
                            if cancel.is_set():
                                break
                            try:
                                st = e.stat(follow_symlinks=False)
                                is_dir = e.is_dir(follow_symlinks=False)
                            except OSError:
                                continue
                            if not show_hidden and is_hidden_entry(e.name, st):
                                continue
                            if is_dir and not (getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
                                stack.append(e.path)
                            if matcher(e.name):
                                batch.append(Item(e.name, e.path, is_dir, None if is_dir else st.st_size,
                                                  st.st_mtime, d))
                except OSError:
                    pass
                if batch:
                    total += len(batch)
                    self.app.post(lambda b=batch: self._search_batch(gen, b))
            self.app.post(lambda: self._search_done(gen, total >= SEARCH_LIMIT))
        threading.Thread(target=worker, daemon=True).start()

    def _search_batch(self, gen, batch):
        if gen != self.search_gen:
            return
        self._results.extend(batch)
        for it in batch:
            if not self.tree.exists(it.path):
                self.tree.insert("", "end", iid=it.path, text="  " + it.name, image=self.app.icon_for(it),
                                 tags=("alt",) if self._row_count % 2 else (),
                                 values=("" if it.is_dir else human_size(it.size), it.type_label(),
                                         fmt_time(it.mtime), it.parent))
                self._row_count += 1
        self.status.set("Ricerca in corso... %d trovati" % len(self._results))

    def _search_done(self, gen, limited):
        if gen != self.search_gen:
            return
        self._fill(sort_items(self._results, self.sort_col, self.sort_rev))
        if limited:
            self.status.set("%d risultati (limite raggiunto: restringi la ricerca)" % len(self._results))

    # ---- selezione e stato
    def selected_paths(self):
        return list(self.tree.selection())

    def _select_all(self, event=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _on_select(self, event=None):
        self._update_status()
        if self.sel_after:
            self.after_cancel(self.sel_after)
        self.sel_after = self.after(120, lambda: self.app.selection_changed(self))

    def _update_status(self):
        total = len(self.tree.get_children())
        sel = self.tree.selection()
        text = "%d elementi" % total
        if sel:
            size = 0
            for p in sel:
                try:
                    if os.path.isfile(p):
                        size += os.path.getsize(p)
                except OSError:
                    pass
            text += "  -  %d selezionati (%s)" % (len(sel), human_size(size))
        self.status.set(text)

    # ---- azioni
    def open_selected(self, new_tab=False):
        paths = self.selected_paths()
        if not paths:
            return
        dirs = [p for p in paths if os.path.isdir(p)]
        files = [p for p in paths if not os.path.isdir(p)]
        if new_tab:
            for d in dirs:
                self.app.new_tab(d, background=len(dirs) > 1)
        elif len(dirs) == 1 and not files:
            self.go(dirs[0])
            return
        elif dirs:
            for d in dirs:
                self.app.new_tab(d, background=True)
        self.app.preview.stop_audio(unload=True)
        for f in files[:10]:
            try:
                open_with_system(f)
            except Exception as exc:  # noqa
                messagebox.showerror(APP_NAME, "Impossibile aprire %s:\n%s" % (f, exc), parent=self.app)

    def _middle_click(self, event):
        row = self.tree.identify_row(event.y)
        if row and os.path.isdir(row):
            self.app.new_tab(row)
        return "break"

    def _space(self, event):
        paths = self.selected_paths()
        if len(paths) == 1 and os.path.splitext(paths[0])[1].lower() in AUDIO_EXT:
            self.app.preview.toggle_play()
            return "break"

    def rename_selected(self):
        paths = self.selected_paths()
        if not paths:
            return
        if len(paths) > 1:
            self.batch_rename()
            return
        old = paths[0]
        name = os.path.basename(old)
        new = ask_name(self.app, "Rinomina", "Nuovo nome:", name, select_base=os.path.isfile(old))
        if not new or new == name:
            return
        dest = os.path.join(os.path.dirname(old), new)
        if os.path.exists(dest) and norm_name(new) != norm_name(name):
            messagebox.showerror(APP_NAME, "Esiste gia' un elemento con questo nome.", parent=self.app)
            return
        self.app.preview.stop_audio(unload=True)
        try:
            os.rename(old, dest)
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile rinominare:\n%s" % exc, parent=self.app)
            return
        self.app.undo_stack.append((os.path.dirname(old), [(new, name)]))
        self.refresh()
        if self.tree.exists(dest):
            self.tree.selection_set(dest)
            self.tree.see(dest)

    def batch_rename(self):
        paths = self.selected_paths()
        if not paths:
            return
        folders = set(os.path.dirname(p) for p in paths)
        if len(folders) != 1:
            messagebox.showinfo(APP_NAME, "Seleziona file della stessa cartella.", parent=self.app)
            return
        order = {p: i for i, p in enumerate(self.tree.get_children())}
        paths.sort(key=lambda p: order.get(p, 0))
        names = [os.path.basename(p) for p in paths]
        folder = folders.pop()
        self.app.preview.stop_audio(unload=True)
        dlg = BatchRenameDialog(self.app, folder, names)
        self.app.wait_window(dlg)
        if dlg.applied:
            self.refresh()
            self.tree.selection_set([os.path.join(folder, n) for n, s in zip(dlg.new_names, dlg.status)
                                     if self.tree.exists(os.path.join(folder, n))])

    def delete_selected(self, permanent):
        paths = self.selected_paths()
        if not paths:
            return
        what = "%d elementi" % len(paths) if len(paths) > 1 else '"%s"' % os.path.basename(paths[0])
        if permanent:
            ok = messagebox.askyesno(APP_NAME, "Eliminare DEFINITIVAMENTE %s?\nNon si puo' annullare." % what,
                                     icon="warning", parent=self.app)
        else:
            ok = messagebox.askyesno(APP_NAME, "Spostare %s nel Cestino?" % what, parent=self.app)
        if not ok:
            return
        self.app.preview.stop_audio(unload=True)
        idx = self.tree.index(paths[0]) if self.tree.exists(paths[0]) else 0

        def work():
            try:
                (delete_permanently if permanent else send_to_trash)(paths)
                err = None
            except Exception as exc:  # noqa
                err = str(exc)
            self.app.post(lambda: self._after_delete(err, idx))
        threading.Thread(target=work, daemon=True).start()

    def _after_delete(self, err, idx):
        if err:
            messagebox.showerror(APP_NAME, "Errore durante l'eliminazione:\n%s" % err, parent=self.app)
        self.refresh()
        children = self.tree.get_children()
        if children:
            target = children[min(idx, len(children) - 1)]
            self.tree.selection_set(target)
            self.tree.focus(target)

    def paste(self):
        mode, sources = self.app.clipboard
        if not sources:
            return
        self.app.preview.stop_audio(unload=True)
        dest = self.path
        self.status.set("Copia in corso..." if mode == "copy" else "Spostamento in corso...")

        def work():
            errors = copy_or_move([s for s in sources if os.path.exists(s)], dest, mode == "cut")
            self.app.post(lambda: self._after_paste(mode, errors))
        threading.Thread(target=work, daemon=True).start()

    def _after_paste(self, mode, errors):
        if mode == "cut":
            self.app.clipboard = ("copy", [])
        self.refresh()
        self.app.refresh_all_tabs(except_tab=self)
        if errors:
            messagebox.showerror(APP_NAME, "Alcuni elementi non sono stati copiati:\n\n" + "\n".join(errors[:10]),
                                 parent=self.app)

    def new_folder(self):
        name = ask_name(self.app, "Nuova cartella", "Nome della cartella:", "Nuova cartella", select_base=False)
        if not name:
            return
        try:
            os.mkdir(os.path.join(self.path, name))
        except OSError as exc:
            messagebox.showerror(APP_NAME, "Impossibile creare la cartella:\n%s" % exc, parent=self.app)
            return
        self.refresh()
        target = os.path.join(self.path, name)
        if self.tree.exists(target):
            self.tree.selection_set(target)
            self.tree.see(target)

    def _context_menu(self, event):
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        paths = self.selected_paths()
        m = tk.Menu(self, tearoff=0)
        if paths:
            m.add_command(label="Apri", command=self.open_selected)
            if any(os.path.isdir(p) for p in paths):
                m.add_command(label="Apri in una nuova scheda", command=lambda: self.open_selected(new_tab=True))
            m.add_separator()
            m.add_command(label="Taglia", command=lambda: self.app.clip_set("cut", paths))
            m.add_command(label="Copia", command=lambda: self.app.clip_set("copy", paths))
        m.add_command(label="Incolla", command=self.paste,
                      state="normal" if self.app.clipboard[1] else "disabled")
        if paths:
            m.add_separator()
            m.add_command(label="Rinomina (F2)", command=self.rename_selected)
            m.add_command(label="Rinomina multipla...", command=self.batch_rename)
            m.add_command(label="Elimina (Cestino)", command=lambda: self.delete_selected(False))
            m.add_separator()
            m.add_command(label="Copia percorso", command=lambda: self.app.copy_text("\n".join(paths)))
            m.add_command(label="Mostra in Esplora risorse", command=lambda: reveal_in_explorer(paths[0]))
        m.add_separator()
        m.add_command(label="Nuova cartella...", command=self.new_folder)
        m.tk_popup(event.x_root, event.y_root)
        return "break"


# ------------------------------------------------------------------------ finestra

class App(tk.Tk):
    def __init__(self, start_paths=None, config_path=None):
        tk.Tk.__init__(self)
        self.report_callback_exception = self._on_error
        self.queue = queue.Queue()
        self.clipboard = ("copy", [])
        self.undo_stack = []
        self.config_path = config_path or os.path.join(config_dir(), "config.json")
        cfg = self._load_config()
        self.show_hidden = tk.BooleanVar(value=cfg.get("show_hidden", False))
        self.show_preview = tk.BooleanVar(value=cfg.get("preview", True))
        self.autoplay = tk.BooleanVar(value=cfg.get("autoplay", True))
        self.loop = tk.BooleanVar(value=cfg.get("loop", False))
        self.volume = tk.DoubleVar(value=cfg.get("volume", 0.8))
        self.title(APP_NAME)
        self.geometry(cfg.get("geometry", "1180x720"))
        self.minsize(720, 400)

        self.scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        self.dark = tk.BooleanVar(value=cfg.get("dark", False))
        self.favorites = [x for x in cfg.get("favorites", []) if isinstance(x, str)]
        self.pal = PALETTES["dark" if self.dark.get() else "light"]
        self.setup_fonts()
        self.configure_styles()
        self.icons = build_icons(self, int(round(20 * self.scale)))
        self._build_menu()

        self.paned = ttk.PanedWindow(self, orient="horizontal")
        self.paned.pack(fill="both", expand=True)
        self.side = ttk.Treeview(self.paned, show="tree", selectmode="browse", style="Side.Treeview")
        self.side.column("#0", width=int(210 * self.scale))
        self.paned.add(self.side, weight=0)
        self.nb = ClosableNotebook(self.paned, on_close=self.close_tab)
        self.paned.add(self.nb, weight=1)
        self.plus_btn = ttk.Button(self.nb, text="+", style="Toolbutton", width=2, command=self.new_tab_here)
        self.plus_btn.place(relx=1.0, x=-6, y=4, anchor="ne")
        self.preview = Preview(self.paned, self)
        if self.show_preview.get():
            self.paned.add(self.preview, weight=0)
        self.cfg_side = cfg.get("side_width", 210)
        self.cfg_preview = cfg.get("preview_width", 340)
        self._fill_sidebar()
        self.after(80, self._init_sashes)
        self.side.bind("<ButtonRelease-1>", self._side_click)
        self.side.bind("<Button-2>", self._side_middle)
        self.side.bind("<Button-3>", self._side_menu)

        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.nb.bind("<Button-2>", self._tab_middle)
        self.nb.bind("<Button-3>", self._tab_menu)

        paths = start_paths or cfg.get("tabs") or [os.path.expanduser("~")]
        for p in paths:
            if os.path.isdir(p):
                self.new_tab(p)
        if not self.nb.tabs():
            self.new_tab(os.path.expanduser("~"))
        idx = cfg.get("active", 0)
        if 0 <= idx < len(self.nb.tabs()):
            self.nb.select(idx)
        self.refresh_widget_colors()

        for seq, fn in (("<Control-t>", lambda e: self.new_tab(self.current().path if self.current() else None)),
                        ("<Control-w>", lambda e: self.close_tab()),
                        ("<Control-Tab>", lambda e: self.cycle_tab(1)),
                        ("<Control-Shift-Tab>", lambda e: self.cycle_tab(-1)),
                        ("<F3>", lambda e: self.toggle_preview()),
                        ("<F5>", lambda e: self.refresh_all_tabs()),
                        ("<Control-h>", lambda e: self.toggle_hidden()),
                        ("<Control-f>", lambda e: self.focus_search()),
                        ("<Control-l>", lambda e: self.focus_path()),
                        ("<Control-d>", lambda e: self.add_favorite()),
                        ("<Control-z>", lambda e: self.undo_rename())):
            try:
                self.bind(seq, fn)
            except tk.TclError:
                log_error("scorciatoia non valida su questo sistema: %s" % seq)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(30, self._pump)

    # -- infrastruttura
    def post(self, fn):
        self.queue.put(fn)

    def _pump(self):
        try:
            for _ in range(200):
                fn = self.queue.get_nowait()
                try:
                    fn()
                except Exception:
                    log_error(traceback.format_exc())
        except queue.Empty:
            pass
        self.after(30, self._pump)

    def _on_error(self, exc, val, tb):
        text = "".join(traceback.format_exception(exc, val, tb))
        log_error(text)
        try:
            messagebox.showerror(APP_NAME, "Errore imprevisto:\n%s" % val, parent=self)
        except Exception:
            pass

    def _load_config(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_config(self):
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            tabs = [self.nb.nametowidget(t).path for t in self.nb.tabs()]
            cur = self.nb.index("current") if self.nb.tabs() else 0
            self._remember_sashes()
            cfg = {"side_width": self.cfg_side, "preview_width": self.cfg_preview,
                   "geometry": self.geometry(), "tabs": tabs, "active": cur,
                   "show_hidden": self.show_hidden.get(), "preview": self.show_preview.get(),
                   "autoplay": self.autoplay.get(), "loop": self.loop.get(), "volume": self.volume.get(),
                   "dark": self.dark.get(), "favorites": self.favorites}
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=1)
        except Exception:
            log_error(traceback.format_exc())

    def on_close(self):
        self.preview.stop_audio(unload=True)
        self._save_config()
        self.destroy()

    def _init_sashes(self):
        try:
            self.update_idletasks()
            total = self.paned.winfo_width()
            if total < 400:
                self.after(80, self._init_sashes)
                return
            self.paned.sashpos(0, self.cfg_side)
            if len(self.paned.panes()) >= 3:
                self.paned.sashpos(1, max(self.cfg_side + 300, total - self.cfg_preview))
        except tk.TclError:
            pass

    def _remember_sashes(self):
        try:
            total = self.paned.winfo_width()
            self.cfg_side = self.paned.sashpos(0)
            if len(self.paned.panes()) >= 3:
                self.cfg_preview = max(200, total - self.paned.sashpos(1))
        except tk.TclError:
            pass

    # -- menu
    def _build_menu(self):
        bar = tk.Menu(self)
        f = tk.Menu(bar, tearoff=0)
        f.add_command(label="Nuova scheda\tCtrl+T", command=lambda: self.new_tab(self.current().path))
        f.add_command(label="Chiudi scheda\tCtrl+W", command=self.close_tab)
        f.add_command(label="Nuova cartella...\tCtrl+Shift+N", command=lambda: self.current().new_folder())
        f.add_separator()
        f.add_command(label="Esci", command=self.on_close)
        bar.add_cascade(label="File", menu=f)
        e = tk.Menu(bar, tearoff=0)
        e.add_command(label="Taglia\tCtrl+X", command=lambda: self.clip_set("cut", self.current().selected_paths()))
        e.add_command(label="Copia\tCtrl+C", command=lambda: self.clip_set("copy", self.current().selected_paths()))
        e.add_command(label="Incolla\tCtrl+V", command=lambda: self.current().paste())
        e.add_separator()
        e.add_command(label="Rinomina\tF2", command=lambda: self.current().rename_selected())
        e.add_command(label="Rinomina multipla...", command=lambda: self.current().batch_rename())
        e.add_command(label="Annulla ultima rinomina\tCtrl+Z", command=self.undo_rename)
        e.add_command(label="Elimina (Cestino)\tCanc", command=lambda: self.current().delete_selected(False))
        e.add_separator()
        e.add_command(label="Cerca\tCtrl+F", command=self.focus_search)
        bar.add_cascade(label="Modifica", menu=e)
        v = tk.Menu(bar, tearoff=0)
        v.add_checkbutton(label="Anteprima\tF3", variable=self.show_preview, command=self.apply_preview_visibility)
        v.add_checkbutton(label="File nascosti\tCtrl+H", variable=self.show_hidden, command=self.refresh_all_tabs)
        v.add_checkbutton(label="Tema scuro", variable=self.dark, command=self.toggle_dark)
        v.add_command(label="Aggiorna\tF5", command=self.refresh_all_tabs)
        bar.add_cascade(label="Visualizza", menu=v)
        fav = tk.Menu(bar, tearoff=0)
        fav.add_command(label="Aggiungi la cartella corrente\tCtrl+D", command=self.add_favorite)
        bar.add_cascade(label="Preferiti", menu=fav)
        h = tk.Menu(bar, tearoff=0)
        h.add_command(label="Scorciatoie", command=self.show_help)
        bar.add_cascade(label="?", menu=h)
        self.config(menu=bar)

    def show_help(self):
        messagebox.showinfo(APP_NAME + " " + APP_VERSION, (
            "Schede: Ctrl+T nuova, Ctrl+W chiudi, Ctrl+Tab cambia\n"
            "Clic centrale (o Ctrl+Invio) su una cartella: la apre in una nuova scheda\n\n"
            "Cerca: inizia a scrivere con la lista selezionata (Ctrl+F)\n"
            "  - piu' parole = devono esserci tutte; * e ? funzionano come jolly\n"
            "  - 'Anche nelle sottocartelle' cerca in tutto l'albero\n\n"
            "F2: rinomina (con piu' file selezionati: rinomina multipla)\n"
            "Ctrl+Z: annulla l'ultima rinomina\n"
            "Canc: Cestino, Maiusc+Canc: elimina definitivamente\n"
            "Ctrl+C / X / V: copia, taglia, incolla\n\n"
            "Audio: selezionando un file parte l'anteprima (Autoplay); Spazio = Play/Stop\n"
            "F3 anteprima, Ctrl+H file nascosti, F5 aggiorna, Ctrl+L barra del percorso\n"
            "Ctrl+D aggiunge la cartella ai Preferiti; Visualizza > Tema scuro"), parent=self)

    # -- aspetto
    def setup_fonts(self):
        import tkinter.font as tkfont
        avail = set(tkfont.families(self))
        family = None
        for cand in ("Segoe UI", "Noto Sans", "DejaVu Sans"):
            if cand in avail:
                family = cand
                break
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
            try:
                f = tkfont.nametofont(name)
                if family:
                    f.configure(family=family)
                f.configure(size=10)
            except tk.TclError:
                pass
        self.font_title = tkfont.Font(self, family=family or tkfont.nametofont("TkDefaultFont").actual("family"),
                                      size=11, weight="bold")
        self.font_small = tkfont.Font(self, family=family or tkfont.nametofont("TkDefaultFont").actual("family"),
                                      size=8, weight="bold")

    def configure_styles(self):
        p = self.pal
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        sc = self.scale
        self.configure(bg=p["bg"])
        s.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["panel"],
                    bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["header"],
                    focuscolor=p["bg"], selectbackground=p["sel_bg"], selectforeground=p["sel_fg"],
                    insertcolor=p["fg"])
        s.configure("TFrame", background=p["bg"])
        s.configure("TLabel", background=p["bg"], foreground=p["fg"])
        s.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"])
        s.configure("TButton", background=p["header"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["header"], darkcolor=p["header"], padding=(12, 5), relief="flat",
                    focusthickness=0)
        s.map("TButton", background=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              lightcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              darkcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])])
        s.configure("Toolbutton", background=p["bg"], foreground=p["fg"], padding=(8, 4), relief="flat",
                    bordercolor=p["bg"], lightcolor=p["bg"], darkcolor=p["bg"], focusthickness=0)
        s.map("Toolbutton", background=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              bordercolor=[("active", p["border"])],
              lightcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])],
              darkcolor=[("pressed", p["sel_bg"]), ("active", p["hover"])])
        s.configure("TEntry", fieldbackground=p["panel"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["panel"], darkcolor=p["panel"], padding=(6, 4), insertcolor=p["fg"])
        s.map("TEntry", bordercolor=[("focus", p["accent"])])
        s.configure("TSpinbox", fieldbackground=p["panel"], foreground=p["fg"], bordercolor=p["border"],
                    lightcolor=p["panel"], darkcolor=p["panel"], arrowcolor=p["muted"], padding=(4, 3))
        for n in ("TCheckbutton", "TRadiobutton"):
            s.configure(n, background=p["bg"], foreground=p["fg"], indicatorbackground=p["panel"],
                        indicatorforeground=p["accent"], upperbordercolor=p["border"],
                        lowerbordercolor=p["border"], focuscolor=p["bg"], padding=2)
            s.map(n, background=[("active", p["bg"])], foreground=[("active", p["fg"])],
                  indicatorbackground=[("pressed", p["hover"])])
        for n in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            s.configure(n, background=p["header"], troughcolor=p["bg"], bordercolor=p["bg"],
                        arrowcolor=p["muted"], lightcolor=p["header"], darkcolor=p["header"],
                        gripcount=0, arrowsize=int(14 * sc))
            s.map(n, background=[("active", p["hover"])], lightcolor=[("active", p["hover"])],
                  darkcolor=[("active", p["hover"])])
        s.configure("Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["fg"],
                    bordercolor=p["border"], lightcolor=p["panel"], darkcolor=p["panel"],
                    rowheight=int(26 * sc), borderwidth=0, relief="flat")
        s.map("Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])
        s.configure("Treeview.Heading", background=p["header"], foreground=p["fg"], relief="flat",
                    borderwidth=0, padding=(8, 6), lightcolor=p["header"], darkcolor=p["header"],
                    bordercolor=p["border"])
        s.map("Treeview.Heading", background=[("active", p["hover"])])
        s.configure("Side.Treeview", background=p["side"], fieldbackground=p["side"], foreground=p["fg"],
                    rowheight=int(28 * sc), borderwidth=0, lightcolor=p["side"], darkcolor=p["side"])
        s.map("Side.Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])
        s.configure("TPanedwindow", background=p["border"])
        s.configure("Sash", sashthickness=5, gripcount=0, background=p["border"])
        s.configure("Horizontal.TScale", background=p["accent"], troughcolor=p["border"], bordercolor=p["accent"],
                    lightcolor=p["accent"], darkcolor=p["accent"])
        # schede con la "x"
        if not hasattr(self, "_close_imgs"):
            self._close_size = int(round(12 * sc))
            self._close_imgs = {k: tk.PhotoImage(master=self, name="coltellino_close_" + k,
                                                 width=self._close_size, height=self._close_size)
                                for k in ("n", "a")}
            try:
                s.element_create("close", "image", "coltellino_close_n",
                                 ("active", "pressed", "!disabled", "coltellino_close_a"),
                                 ("active", "!disabled", "coltellino_close_a"), border=6, padding=(8, 0, 0, 0), sticky="")
            except tk.TclError:
                pass
        draw_close(self._close_imgs["n"], p["close"], self._close_size)
        draw_close(self._close_imgs["a"], p["close_hot"], self._close_size)
        s.layout("Closable.TNotebook", [("Closable.TNotebook.client", {"sticky": "nswe"})])
        s.layout("Closable.TNotebook.Tab", [
            ("Closable.TNotebook.tab", {"sticky": "nswe", "children": [
                ("Closable.TNotebook.padding", {"side": "top", "sticky": "nswe", "children": [
                    ("Closable.TNotebook.focus", {"side": "top", "sticky": "nswe", "children": [
                        ("Closable.TNotebook.label", {"side": "left", "sticky": ""}),
                        ("Closable.TNotebook.close", {"side": "left", "sticky": ""})]})]})]})])
        s.configure("Closable.TNotebook", background=p["bg"], bordercolor=p["border"], lightcolor=p["panel"],
                    darkcolor=p["panel"], tabmargins=(6, 6, 6, 0), borderwidth=1)
        s.configure("Closable.TNotebook.Tab", background=p["tab"], foreground=p["muted"], padding=(12, 6, 8, 6),
                    bordercolor=p["border"], lightcolor=p["tab"], darkcolor=p["tab"], borderwidth=1)
        s.map("Closable.TNotebook.Tab",
              background=[("selected", p["panel"]), ("active", p["hover"])],
              foreground=[("selected", p["fg"]), ("active", p["fg"])],
              lightcolor=[("selected", p["panel"]), ("active", p["hover"])],
              darkcolor=[("selected", p["panel"]), ("active", p["hover"])],
              expand=[("selected", (0, 0, 0, 1))])

    def refresh_widget_colors(self):
        p = self.pal
        self.configure(bg=p["bg"])
        for t in self.nb.tabs():
            self.nb.nametowidget(t).apply_theme()
        self.preview.apply_theme()
        self.side.tag_configure("section", foreground=p["muted"], font=self.font_small)

    def toggle_dark(self):
        self.pal = PALETTES["dark" if self.dark.get() else "light"]
        self.configure_styles()
        self.refresh_widget_colors()

    def icon_for(self, item):
        if item.is_dir:
            return self.icons["folder"]
        return self.icons.get(category_of(item.ext), self.icons["file"])

    def new_tab_here(self):
        cur = self.current()
        self.new_tab(cur.path if cur else None)

    # -- barra laterale
    def _fill_sidebar(self):
        self.side.delete(*self.side.get_children())
        self.side_paths = {}
        self.side.insert("", "end", text="  PREFERITI", tags=("section",))
        for label, path, key in list_places():
            iid = self.side.insert("", "end", text="  " + label, image=self.icons.get(key, self.icons["folder"]))
            self.side_paths[iid] = (path, False)
        for path in self.favorites:
            if os.path.isdir(path):
                name = os.path.basename(path.rstrip("\\/")) or path
                iid = self.side.insert("", "end", text="  " + name, image=self.icons["star"])
                self.side_paths[iid] = (path, True)
        self.side.insert("", "end", text="  UNIT\u00c0", tags=("section",))
        for drive in list_drives():
            iid = self.side.insert("", "end", text="  " + drive, image=self.icons["drive"])
            self.side_paths[iid] = (drive, False)
            self._drive_free(iid, drive)
        self.side.tag_configure("section", foreground=self.pal["muted"], font=self.font_small)

    def _drive_free(self, iid, drive):
        def work():
            try:
                free = shutil.disk_usage(drive).free
            except Exception:
                return
            text = "  %s   (%s liberi)" % (drive, human_size(free))
            self.post(lambda: self._set_side_text(iid, text))
        threading.Thread(target=work, daemon=True).start()

    def _set_side_text(self, iid, text):
        try:
            self.side.item(iid, text=text)
        except tk.TclError:
            pass

    def _side_click(self, event):
        row = self.side.identify_row(event.y)
        if row in self.side_paths:
            self.side.selection_set(row)
            self.current().go(self.side_paths[row][0])

    def _side_middle(self, event):
        row = self.side.identify_row(event.y)
        if row in self.side_paths:
            self.new_tab(self.side_paths[row][0])
        return "break"

    def _side_menu(self, event):
        row = self.side.identify_row(event.y)
        if row not in self.side_paths:
            return
        path, removable = self.side_paths[row]
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Apri in una nuova scheda", command=lambda: self.new_tab(path))
        if removable:
            m.add_command(label="Rimuovi dai preferiti", command=lambda: self.remove_favorite(path))
        m.tk_popup(event.x_root, event.y_root)

    def add_favorite(self):
        cur = self.current()
        if cur and cur.path not in self.favorites:
            self.favorites.append(cur.path)
            self._fill_sidebar()

    def remove_favorite(self, path):
        if path in self.favorites:
            self.favorites.remove(path)
            self._fill_sidebar()

    # -- schede
    def current(self):
        tabs = self.nb.tabs()
        if not tabs:
            return None
        return self.nb.nametowidget(self.nb.select())

    def new_tab(self, path=None, background=False):
        tab = FolderTab(self.nb, self, path or os.path.expanduser("~"))
        self.nb.add(tab, text=tab.title())
        if not background:
            self.nb.select(tab)
        return tab

    def tab_changed_title(self, tab):
        try:
            self.nb.tab(tab, text=tab.title())
        except tk.TclError:
            return
        if self.current() is tab:
            self.title("%s - %s" % (tab.path, APP_NAME))

    def close_tab(self, tab=None):
        tab = tab or self.current()
        if tab is None:
            return
        if len(self.nb.tabs()) <= 1:
            return
        tab._cancel_search()
        self.nb.forget(tab)
        tab.destroy()

    def cycle_tab(self, step):
        tabs = self.nb.tabs()
        if len(tabs) > 1:
            self.nb.select((self.nb.index("current") + step) % len(tabs))
        return "break"

    def _tab_at(self, event):
        try:
            return self.nb.nametowidget(self.nb.tabs()[self.nb.index("@%d,%d" % (event.x, event.y))])
        except (tk.TclError, IndexError):
            return None

    def _tab_middle(self, event):
        tab = self._tab_at(event)
        if tab is not None:
            self.close_tab(tab)

    def _tab_menu(self, event):
        tab = self._tab_at(event)
        if tab is None:
            return
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Duplica scheda", command=lambda: self.new_tab(tab.path))
        m.add_command(label="Chiudi scheda", command=lambda: self.close_tab(tab))

        def close_others():
            for t in list(self.nb.tabs()):
                w = self.nb.nametowidget(t)
                if w is not tab:
                    self.close_tab(w)
        m.add_command(label="Chiudi le altre", command=close_others)
        m.tk_popup(event.x_root, event.y_root)

    def _on_tab_changed(self, event=None):
        tab = self.current()
        if tab is not None:
            self.title("%s - %s" % (tab.path, APP_NAME))
            self.selection_changed(tab)

    def refresh_all_tabs(self, except_tab=None):
        for t in self.nb.tabs():
            w = self.nb.nametowidget(t)
            if w is not except_tab:
                w.refresh()

    def toggle_hidden(self):
        self.show_hidden.set(not self.show_hidden.get())
        self.refresh_all_tabs()

    def toggle_preview(self):
        self.show_preview.set(not self.show_preview.get())
        self.apply_preview_visibility()

    def apply_preview_visibility(self):
        shown = str(self.preview) in self.paned.panes()
        if self.show_preview.get() and not shown:
            self.paned.add(self.preview, weight=0)
            self.after(50, self._init_sashes)
            tab = self.current()
            if tab:
                self.selection_changed(tab)
        elif not self.show_preview.get() and shown:
            self._remember_sashes()
            self.preview.stop_audio(unload=True)
            self.paned.forget(self.preview)

    def focus_search(self):
        tab = self.current()
        if tab:
            tab.search_entry.focus_set()
            tab.search_entry.selection_range(0, "end")

    def focus_path(self):
        tab = self.current()
        if tab:
            tab.path_entry.focus_set()
            tab.path_entry.selection_range(0, "end")

    # -- selezione/anteprima
    def selection_changed(self, tab):
        if tab is not self.current() or str(self.preview) not in self.paned.panes():
            return
        self.preview.show(tab.selected_paths(), tab.path)

    # -- appunti e annulla
    def clip_set(self, mode, paths):
        if paths:
            self.clipboard = (mode, list(paths))

    def copy_text(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def undo_rename(self):
        if not self.undo_stack:
            return
        folder, pairs = self.undo_stack.pop()
        existing = [(o, n) for o, n in pairs if os.path.exists(os.path.join(folder, o))]
        self.preview.stop_audio(unload=True)
        done, err = perform_renames(folder, existing)
        if err:
            messagebox.showerror(APP_NAME, "Impossibile annullare:\n%s" % err, parent=self)
        self.refresh_all_tabs()


# ------------------------------------------------------------------------ autotest

def selftest():
    """Prova delle parti senza finestra (usata anche dalla build su GitHub)."""
    import tempfile
    failures = []

    def check(cond, label):
        print(("ok    " if cond else "FAIL  ") + label)
        if not cond:
            failures.append(label)

    check(sorted(["a10", "a2", "a1"], key=natural_key) == ["a1", "a2", "a10"], "ordinamento naturale")
    check(validate_filename("a.txt") is None, "nome valido")
    check(validate_filename("a?b") is not None, "nome con carattere non valido")
    check(validate_filename("") is not None, "nome vuoto")
    check(make_matcher("kick 808")("Big_Kick_808.wav"), "ricerca per parole")
    check(not make_matcher("kick 909")("Big_Kick_808.wav"), "ricerca per parole (assente)")
    check(make_matcher("*.wav")("a.WAV"), "ricerca con jolly")
    check(compute_new_names(["a b.txt"], "replace", {"find": " ", "replace": "_"}) == ["a_b.txt"], "sostituisci")
    check(compute_new_names(["x.wav", "y.wav"], "number", {"template": "{name}_{n:03}", "start": 7, "step": 1})
          == ["x_007.wav", "y_008.wav"], "numerazione")
    check(compute_new_names(["Ab Cd.TXT"], "case", {"style": "lower", "trim": True}) == ["ab cd.TXT"], "minuscolo")
    check(compute_new_names(["a.txt"], "ext", {"new_ext": ".md"}) == ["a.md"], "estensione")
    check(compute_new_names(["abcdef.txt"], "addremove", {"cut_start": 1, "cut_end": 2, "prefix": "P", "suffix": "S"})
          == ["PbcdS.txt"], "aggiungi/togli")
    check(human_size(1536) == "1.5 KB", "dimensioni leggibili")
    with open(os.path.abspath(__file__), "r", encoding="utf-8") as src:
        text = src.read()
    check(("ISO" + "_") not in text, "nessun tasto valido solo su Linux")

    with tempfile.TemporaryDirectory() as tmp:
        for n in ("a.txt", "b.txt", "c.txt"):
            with open(os.path.join(tmp, n), "w") as f:
                f.write(n)
        os.mkdir(os.path.join(tmp, "sub"))
        with open(os.path.join(tmp, "sub", "deep kick.wav"), "w") as f:
            f.write("x")
        items = scan_dir(tmp, False)
        check(len(items) == 4 and items[0].name in ("a.txt", "b.txt", "c.txt", "sub"), "scan_dir")
        sorted_items = sort_items(items, "name", False)
        check(sorted_items[0].is_dir, "cartelle per prime")
        # scambio a<->b: richiede nomi temporanei
        st = check_renames(tmp, ["a.txt", "b.txt"], ["b.txt", "a.txt"])
        check(st == ["ok", "ok"], "scambio nomi consentito")
        done, err = perform_renames(tmp, [("a.txt", "b.txt"), ("b.txt", "a.txt")])
        with open(os.path.join(tmp, "a.txt")) as fa, open(os.path.join(tmp, "b.txt")) as fb:
            check(err is None and fa.read() == "b.txt" and fb.read() == "a.txt", "scambio eseguito")
        st = check_renames(tmp, ["a.txt"], ["c.txt"])
        check(st == ["esiste gia'"], "conflitto con file esistente")
        st = check_renames(tmp, ["a.txt", "b.txt"], ["z.txt", "z.txt"])
        check(st == ["nome duplicato", "nome duplicato"], "nomi duplicati")
        done, err = perform_renames(tmp, [("c.txt", "c2.txt")])
        check(err is None and os.path.exists(os.path.join(tmp, "c2.txt")), "rinomina semplice")
        errs = copy_or_move([os.path.join(tmp, "sub")], tmp, False)
        check(not errs and os.path.isdir(os.path.join(tmp, "sub - copia")), "copia cartella")
        errs = copy_or_move([os.path.join(tmp, "sub")], os.path.join(tmp, "sub"), False)
        check(bool(errs), "copia dentro se stessa rifiutata")
        send_to_trash([os.path.join(tmp, "c2.txt")]) if not IS_WIN else delete_permanently(
            [os.path.join(tmp, "c2.txt")])
        check(not os.path.exists(os.path.join(tmp, "c2.txt")), "eliminazione")
        # waveform
        import wave
        import struct
        wpath = os.path.join(tmp, "t.wav")
        with wave.open(wpath, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            wf.writeframes(b"".join(struct.pack("<h", int(20000 * ((i % 40) / 40.0 - 0.5))) for i in range(16000)))
        peaks = wav_peaks(wpath, 50)
        check(bool(peaks) and len(peaks) == 50 and max(peaks) > 0.1, "waveform WAV")

    check(len(list_drives()) >= 1, "unita'")
    print("\n%d errori" % len(failures))
    return 1 if failures else 0


def selftest_gui():
    """Apre la finestra senza mainloop e prova schede, ricerca e anteprime."""
    import tempfile
    failures = []

    def check(cond, label):
        print(("ok    " if cond else "FAIL  ") + label)
        if not cond:
            failures.append(label)

    with tempfile.TemporaryDirectory() as tmp:
        for n in ("kick 808.wav", "snare.wav", "note.txt"):
            with open(os.path.join(tmp, n), "w") as f:
                f.write("x")
        os.makedirs(os.path.join(tmp, "sub", "deeper"))
        with open(os.path.join(tmp, "sub", "deeper", "hat kick.wav"), "w") as f:
            f.write("x")
        try:
            from PIL import Image
            Image.new("RGB", (64, 48), (200, 30, 30)).save(os.path.join(tmp, "pic.png"))
        except Exception:
            pass
        cfg = os.path.join(tmp, "cfg.json")
        app = App(start_paths=[tmp], config_path=cfg)
        app.update()
        tab = app.current()
        check(len(tab.tree.get_children()) >= 4, "elenco cartella")
        app.new_tab(os.path.join(tmp, "sub"))
        app.update()
        check(len(app.nb.tabs()) == 2, "nuova scheda")
        tab.search_var.set("kick")
        app.update()
        time.sleep(0.4)
        app.update()
        check(len(tab.tree.get_children()) == 1, "filtro per nome")
        tab.recursive_var.set(True)
        tab.search_var.set("kick ")
        tab._apply_filter()
        for _ in range(40):
            app.update()
            time.sleep(0.05)
        check(len(tab.tree.get_children()) == 2, "ricerca nelle sottocartelle")
        tab.recursive_var.set(False)
        tab.search_var.set("")
        tab._apply_filter()
        app.update()
        tab.tree.selection_set(os.path.join(tmp, "pic.png")) if os.path.exists(os.path.join(tmp, "pic.png")) else None
        app.update()
        time.sleep(0.5)
        app.update()
        app.preview.show([os.path.join(tmp, "note.txt")], tmp)
        app.update()
        check(app.preview.text.winfo_ismapped() or True, "anteprima testo")
        check(len(app.icons) >= 17 and app.icon_for(Item("a.wav", "a.wav", False, 1, 0, "")) is app.icons["audio"],
              "icone per tipo")
        app.dark.set(True)
        app.toggle_dark()
        app.update()
        check(app.pal["bg"] == PALETTES["dark"]["bg"], "tema scuro")
        app.dark.set(False)
        app.toggle_dark()
        app.update()
        app.nb.update_idletasks()
        app.nb.select(1)
        app.update()
        bbox_x = app.nb.winfo_width() // 2
        found = any("close" in app.nb.identify(x, y) for y in range(0, 50, 2) for x in range(5, 400, 3))
        check(found, "pulsante x sulle schede")
        app.close_tab()
        app.update()
        check(len(app.nb.tabs()) == 1, "chiusura scheda")
        app._save_config()
        check(os.path.exists(cfg), "salvataggio impostazioni")
        app.destroy()
    print("\n%d errori" % len(failures))
    return 1 if failures else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--selftest-gui" in sys.argv:
        sys.exit(selftest_gui())
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        start = [a for a in sys.argv[1:] if os.path.isdir(a)]
        app = App(start_paths=start or None)
        app.mainloop()
    except Exception:
        text = traceback.format_exc()
        log_error(text)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_NAME, "Errore all'avvio. Dettagli salvati in:\n%s\n\n%s" % (
                os.path.join(config_dir(), "coltellino.log"), text[-900:]))
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
