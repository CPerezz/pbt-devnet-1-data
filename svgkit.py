"""Hand-rolled SVG charts (940×372, client logos) in two themes:

- "report" (default): the vault's black style, system font;
- "crt" (SVGKIT_THEME=crt): the articles site's green-on-black terminal theme, monospace.

Every chart: Canvas(title, sub) → draw with scales → .save(name) writes <OUT>/<name>.svg and a 2× PNG.
OUT defaults to charts/ next to this file; SVGKIT_OUT overrides it.
"""
import json
import math
import os
import subprocess
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("SVGKIT_OUT") or os.path.join(HERE, "charts")
THEME = os.environ.get("SVGKIT_THEME", "report")
if THEME == "crt":
    FONT = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"
    BG, TXT, SUB, GRID, AXIS, DIM = "#000000", "#e2e6e2", "#aab0aa", "#182818", "#5c645c", "#0f1f0f"
    RED, YEL, MAG, GRN, GRAY, LAV, BLUE = "#ff9a9f", "#e8a83a", "#f08cc4", "#33ff33", "#8a948a", "#b491f0", "#6fb2e8"
    NODE = {"geth-1": "#6fb2e8", "geth-2": "#3f8ed0", "geth-3": "#b6dbf5", "nethermind-1": "#7fd98f", "nethermind-2": "#28d128",
            "besu-1": "#e8a83a", "besu-2": "#f6d49a", "erigon-1": "#b491f0", "erigon-2": "#d8c8f8"}
    CLIENT_COLOR = {"geth": "#6fb2e8", "nethermind": "#7fd98f", "besu": "#e8a83a", "erigon": "#b491f0"}
    # construction in blue/purple, verification in greens, replay hatched
    PHASE = {"U0": AXIS, "U1": "#f6d49a", "U2": "#6fb2e8", "U3": "#b491f0", "U4": "#28d128", "U5": "#33ff33", "U6": "#5c8c5c", "U7": "#aab0aa"}
    _HATCH = (("hR", "#2a1214", "#ff9a9f"), ("hM", "#2a2210", "#e8a83a"), ("hG", "#0a120a", "#5c645c"))
else:
    FONT = "-apple-system, system-ui, Segoe UI, Helvetica, Arial, sans-serif"
    BG, TXT, SUB, GRID, AXIS, DIM = "#0b0b0b", "#f0f0f0", "#9a9a9a", "#1f1f1f", "#3a3f47", "#262a30"
    RED, YEL, MAG, GRN, GRAY, LAV, BLUE = "#f85149", "#e3b341", "#db61a2", "#3fb950", "#8b949e", "#a5a2ff", "#58a6ff"
    NODE = {"geth-1": "#58a6ff", "geth-2": "#1f6feb", "geth-3": "#c2e0ff", "nethermind-1": "#39c5bb", "nethermind-2": "#b4f0e8",
            "besu-1": "#f0883e", "besu-2": "#ffd8b5", "erigon-1": "#bc8cff", "erigon-2": "#e8d5ff"}
    CLIENT_COLOR = {"geth": "#58a6ff", "nethermind": "#39c5bb", "besu": "#f0883e", "erigon": "#bc8cff"}
    # Universal phases (plan §3.1). Verification phases are green, construction warm, replay light.
    PHASE = {"U0": AXIS, "U1": YEL, "U2": "#f2cc60", "U3": LAV, "U4": MAG, "U5": GRN, "U6": GRAY, "U7": "#c9d1d9"}
    _HATCH = (("hR", "#3b1830", "#db61a2"), ("hM", "#3a2f12", "#e3b341"), ("hG", "#16181c", "#3a3f47"))
HOSTS = list(NODE)
NAME = {"geth": "Geth", "nethermind": "Nethermind", "besu": "Besu", "erigon": "Erigon"}
CAP = {"geth-1": 16, "geth-2": 32, "geth-3": 16, "nethermind-1": 16, "nethermind-2": 32, "besu-1": 16, "besu-2": 32, "erigon-1": 32, "erigon-2": 16}
PHASE_NAME = {"U0": "wait", "U1": "keys / preimages", "U2": "leaves / scan", "U3": "build + write", "U4": "code",
              "U5": "check 2 (MPT root)", "U6": "read-back / commit", "U7": "replay to head"}
DEFS = "<defs>" + "".join(
    f'<pattern id="{i}" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
    f'<rect width="5" height="5" fill="{a}"/><rect width="2.5" height="5" fill="{b}"/></pattern>' for i, a, b in _HATCH) + "</defs>"
CHAR_W = 0.6 if THEME == "crt" else 0.56  # text width estimate, em per character
_LOGOS = json.load(open(os.path.join(HERE, "logos.json")))


def client(host):
    return host.split("-")[0]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _a(**kw):
    return "".join(f' {k.rstrip("_").replace("_", "-")}="{v}"' for k, v in kw.items() if v is not None)


class Canvas:
    def __init__(self, title, sub="", w=940, h=372):
        self.w, self.h = w, h
        self.parts = [f'<rect width="{w}" height="{h}" rx="12" fill="{BG}"/>']
        self.text(24, 38, title, 18, TXT, weight=600)
        if sub:
            self.text(24, 60, sub, 12.5, SUB)

    def add(self, s):
        self.parts.append(s)
        return self

    def text(self, x, y, s, size=11, fill=SUB, anchor="start", weight=None, rotate=None, opacity=None):
        tr = f"rotate({rotate} {x:.1f} {y:.1f})" if rotate else None
        return self.add(f'<text{_a(x=f"{x:.1f}", y=f"{y:.1f}", font_size=size, fill=fill, text_anchor=anchor, font_weight=weight, transform=tr, opacity=opacity)}>{esc(s)}</text>')

    def rect(self, x, y, w, h, fill, rx=None, opacity=None, stroke=None, sw=None, title=None):
        if w <= 0 or h <= 0:
            return self
        t = f"<title>{esc(title)}</title>" if title else ""
        return self.add(f'<rect{_a(x=f"{x:.2f}", y=f"{y:.2f}", width=f"{w:.2f}", height=f"{h:.2f}", rx=rx, fill=fill, opacity=opacity, stroke=stroke, stroke_width=sw)}>{t}</rect>')

    def line(self, x1, y1, x2, y2, stroke=GRID, width=1, dash=None, opacity=None):
        return self.add(f'<line{_a(x1=f"{x1:.1f}", y1=f"{y1:.1f}", x2=f"{x2:.1f}", y2=f"{y2:.1f}", stroke=stroke, stroke_width=width, stroke_dasharray=dash, opacity=opacity)}/>')

    def path(self, pts, stroke, width=1.6, dash=None, opacity=None, fill="none", step=False):
        """Polyline; None points split the line into segments."""
        segs, cur = [], []
        for p in pts:
            if p is None or p[1] is None or (isinstance(p[1], float) and math.isnan(p[1])):
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append(p)
        if cur:
            segs.append(cur)
        for s in segs:
            if step:
                s = [q for i, p in enumerate(s) for q in ([p] if i == 0 else [(p[0], s[i - 1][1]), p])]
            d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in s)
            self.add(f'<path{_a(d=d, fill=fill, stroke=stroke, stroke_width=width, stroke_dasharray=dash, opacity=opacity, stroke_linejoin="round")}/>')
        return self

    def area(self, top, base_y, fill, opacity=None):
        """Filled area under a polyline down to base_y (pixel); top = [(x, y)]."""
        pts = [p for p in top if p is not None and p[1] is not None]
        if len(pts) < 2:
            return self
        d = f"M{pts[0][0]:.1f},{base_y:.1f} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y in pts) + f" L{pts[-1][0]:.1f},{base_y:.1f} Z"
        return self.add(f'<path{_a(d=d, fill=fill, opacity=opacity)}/>')

    def band(self, top, bottom, fill, opacity=None):
        """Filled band between two polylines sharing x."""
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in top) + " L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in reversed(bottom)) + " Z"
        return self.add(f'<path{_a(d=d, fill=fill, opacity=opacity)}/>')

    def circle(self, x, y, r, fill, stroke=None, sw=None, opacity=None, title=None):
        t = f"<title>{esc(title)}</title>" if title else ""
        return self.add(f'<circle{_a(cx=f"{x:.1f}", cy=f"{y:.1f}", r=r, fill=fill, stroke=stroke, stroke_width=sw, opacity=opacity)}>{t}</circle>')

    def logo(self, cl, x, y, size=13, color=TXT):
        L = _LOGOS[cl]
        return self.add(f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="{L["viewBox"]}" fill="currentColor" color="{color}">{L["inner"]}</svg>')

    def node(self, x, y, host, size=11.5, anchor="start", weight=600, fill=None, suffix=""):
        """Logo + node name; y is the text baseline."""
        label = host + suffix
        wtxt = len(label) * size * CHAR_W
        lx = x if anchor == "start" else x - wtxt - size - 4
        self.logo(client(host), lx, y - size + 1, size, NODE.get(host, TXT))
        return self.text(lx + size + 4, y, label, size, fill or TXT, weight=weight)

    def client_label(self, x, y, cl, size=13.5, suffix=""):
        self.logo(cl, x, y - size + 1, size + 1, CLIENT_COLOR[cl])
        return self.text(x + size + 6, y, NAME[cl] + suffix, size, TXT, weight=600)

    def legend(self, x, y, items, size=11, gap=18):
        """items: (label, color, kind) with kind in box|line|dash|dot|pattern; laid out left to right."""
        for label, color, kind in items:
            if kind == "box":
                self.rect(x, y - 9, 12, 10, color, rx=2)
            elif kind == "pattern":
                self.rect(x, y - 9, 12, 10, f"url(#{color})", rx=2)
            elif kind == "dot":
                self.circle(x + 6, y - 4, 4, color)
            else:
                self.line(x, y - 4, x + 14, y - 4, color, 2, "4 3" if kind == "dash" else None)
            self.text(x + 18, y, label, size, SUB)
            x += 18 + len(label) * size * CHAR_W + gap
        return x

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
                f'font-family="{FONT}" font-size="14">{DEFS}{"".join(self.parts)}</svg>')

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        p = os.path.join(OUT, f"{name}.svg")
        with open(p, "w") as f:
            f.write(self.svg())
        subprocess.run(["rsvg-convert", "-z", "2", "-o", p[:-4] + ".png", p], check=True)
        return p


class Scale:
    def __init__(self, d0, d1, r0, r1, log=False):
        self.d0, self.d1, self.r0, self.r1, self.log = d0, d1, r0, r1, log

    def __call__(self, v):
        if v is None:
            return None
        if self.log:
            v, a, b = math.log10(max(v, 1e-12)), math.log10(self.d0), math.log10(self.d1)
        else:
            a, b = self.d0, self.d1
        f = (v - a) / (b - a) if b != a else 0
        return self.r0 + f * (self.r1 - self.r0)

    def clamp(self, v):
        lo, hi = min(self.r0, self.r1), max(self.r0, self.r1)
        return min(max(self(v), lo), hi)


def nice_ticks(lo, hi, n=5):
    if hi <= lo:
        return [lo]
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=10 * mag)
    t, out = math.ceil(lo / step) * step, []
    while t <= hi + step * 1e-9:
        out.append(round(t, 10))
        t += step
    return out


def log_ticks(lo, hi):
    return [10 ** e for e in range(math.floor(math.log10(lo)), math.ceil(math.log10(hi)) + 1) if lo <= 10 ** e <= hi]


def time_ticks(t0, t1, n=7):
    """Aligned UTC ticks for epoch seconds; returns [(epoch, label)]."""
    span = t1 - t0
    step = next((s for s in (900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800) if span / s <= n), 172800)
    t = math.ceil(t0 / step) * step
    out = []
    while t <= t1:
        d = datetime.fromtimestamp(t, timezone.utc)
        out.append((t, d.strftime("%m-%d") if (d.hour == 0 and d.minute == 0) or step >= 86400 else d.strftime("%H:%M")))
        t += step
    return out


def fmt_dur(s, secs=False):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return "—"
    s = int(round(s))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    if h:
        return f"{h}h{m:02d}m" + (f"{sec:02d}s" if secs else "")
    if m:
        return f"{m}m" + (f"{sec:02d}s" if secs or m < 10 else "")
    return f"{sec}s"


def fmt_num(v, digits=1):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    a = abs(v)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k")):
        if a >= div:
            x = v / div
            return f"{x:.{digits}f}".rstrip("0").rstrip(".") + suf
    return f"{v:.{digits}f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def fmt_gib(b, digits=1):
    return f"{b / 2**30:.{digits}f} GiB"


def axes(c, x0, y0, x1, y1, xs=None, ys=None, xticks=(), yticks=(), xfmt=str, yfmt=str, grid=True, ylabel=None, xlabel=None, yright=None):
    """Plot frame: horizontal grid at yticks, labels left; x labels under the frame."""
    for v in yticks:
        y = ys(v)
        if grid:
            c.line(x0, y, x1, y, GRID)
        c.text(x0 - 6, y + 3.5, yfmt(v), 10.5, SUB, anchor="end")
        if yright:
            c.text(x1 + 6, y + 3.5, yright(v), 10.5, SUB)
    for v in xticks:
        if isinstance(v, tuple):
            v, lab = v
        else:
            lab = xfmt(v)
        x = xs(v)
        if grid:
            c.line(x, y0, x, y1, GRID, opacity=0.6)
        c.text(x, y1 + 14, lab, 10, SUB, anchor="middle")
    c.line(x0, y1, x1, y1, AXIS)
    if ylabel:
        c.text(x0 - 40, (y0 + y1) / 2, ylabel, 10.5, SUB, anchor="middle", rotate=-90)
    if xlabel:
        c.text((x0 + x1) / 2, y1 + 30, xlabel, 10.5, SUB, anchor="middle")


def ts(dt):
    """pandas/py datetime → epoch seconds."""
    return dt.timestamp() if hasattr(dt, "timestamp") else float(dt)


def utc(s):
    """'10-22 09:38' or ISO → epoch seconds (2026, UTC)."""
    if len(s) <= 14:
        s = "2026-" + s
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()
