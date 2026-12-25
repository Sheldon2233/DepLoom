"""Build the editable vector graphic for Figure 6 from two small CSV files."""
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAL, NAVY = "#00786D", "#496689"
INK, SECONDARY, RULE = "#142635", "#374F63", "#CAD6DF"


def svg():
    with (ROOT / "data/timing_case.csv").open(encoding="utf-8") as f:
        case = [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    with (ROOT / "data/carton_times.csv").open(encoding="utf-8") as f:
        times = [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="378" viewBox="0 0 1020 378">',
             '<title>Recovery in a single observation and across dispatch times</title>',
             '<rect width="1020" height="378" fill="white"/>']

    def text(x, y, t, size=19, color=INK, align="start", bold=False):
        lines.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                     f'font-family="Arial, Liberation Sans, sans-serif" text-anchor="{align}" '
                     f'font-weight="{700 if bold else 400}">{escape(str(t))}</text>')

    def line(x1, y1, x2, y2, color=RULE, width=1.3):
        lines.append(f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>')

    def rect(x, y, w, h, color):
        lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    text(8, 27, "A   Recovered histories at 60 ms", 23, bold=True)
    text(531, 27, "B   Per ray minus one-step EC²", 23, bold=True)
    line(506, 6, 506, 365)
    for x, key, name, color in [(14,"outer","Outer",TEAL),(246,"inner","Inner",NAVY)]:
        rect(x, 49, 21, 14, color)
        t = sum(r[key] for r in case)
        text(x+29, 63, f"{name} ({t} total)", 19, color, bold=True)
    text(531, 63, "Recovery difference (percentage points)", 19, SECONDARY)
    for t in range(0, 41, 10):
        y = 298-t*5.1
        line(48, y, 486, y)
        text(38, y+7, t, 18, SECONDARY, "end")
    for i, row in enumerate(case):
        x = 76 + 54*i
        text(x, 324, row["center_mm"], 18, SECONDARY, "middle")
        for key, delta, color in [("outer",-18,TEAL),("inner",1,NAVY)]:
            value = row[key]
            if value:
                rect(x+delta, 298-value*5.1, 17, value*5.1, color)
        if i < 2:
            text(x, 289, 0, 17, SECONDARY, "middle")
    line(48,298,486,298,SECONDARY,1.5)
    text(268, 361, "Current carton distance (mm)", 20, INK, "middle")
    zero = 174
    def xpos(h):
        return 584 + (h - 39.5) * 10.25
    for t in (-8,-4,0,4):
        y = zero - t*13.5
        line(584,y,1005,y,SECONDARY if t == 0 else RULE)
        text(573, y+6, f"{t:+d}" if t else "0", 18, SECONDARY, "end")
    groups = []
    for ms in range(40,81):
        series = [r for r in times if r["ms"] == ms]
        assert len(series) == 8
        signal = sum(r["per_ray"] - r["ec2"] for r in series)
        total = sum(r["eligible"] for r in series)
        if not groups or [signal,total] != groups[-1][2:]:
            groups.append([ms,ms,signal,total])
        else:
            groups[-1][1] = ms
    # Rebuild consecutive runs of equal counts.
    assert sum((b-a+1)*n for a,b,n,_ in groups) == -97766
    for a,b,n,den in groups:
        value = 100*n/den
        x1,x2 = xpos(a-.5),xpos(b+.5)
        color = TEAL if n>0 else NAVY
        y = zero - value*13.5
        rect(x1+1,min(zero,y),x2-x1-2,abs(y-zero),color)
        mid = min((x1+x2)/2,980)
        text(mid, y-8 if n>0 else y+(31 if b == 80 else 19), f"{value:+.2f}", 17, color, "middle", True)
    for t in (40,50,60,70,80):
        text(xpos(t) if t < 80 else 997, 336, t, 18, SECONDARY, "middle")
    text(794, 366, "Dispatch after exposure (ms)", 20, INK, "middle")
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (ROOT / "figures/timing.svg").write_text(svg(), encoding="utf-8", newline="\n")
