"""Schematic (schemdraw on matplotlib), bill of materials and zoomable viewer.

Connections are drawn as net labels, the way larger schematics are: pins that
carry the same label and colour are wired together. It stays readable however
many parts there are, and the wire list under the drawing spells each one out.
Figure objects are used directly (no pyplot), so this is safe off the Qt thread.
"""
from __future__ import annotations

import csv
import html
from pathlib import Path

_COLORS = {"power": "#c62828", "gnd": "#111111", "signal": "#1256b0"}
_SPACING = 0.75
_WIDTH = 4.6


def _sides(component: dict) -> tuple[list, list]:
    pins = component["pins"]
    if len(pins) <= 2:
        return pins[:1], pins[1:]
    half = (len(pins) + 1) // 2
    return pins[:half], pins[half:]


def _height(component: dict) -> float:
    return max(2, max(map(len, _sides(component))) + 1) * _SPACING


def render(circuit: dict, out: Path, warnings: list) -> list[Path]:
    from matplotlib.figure import Figure
    import schemdraw
    import schemdraw.elements as elm

    net_of = {(r, p): n for n in circuit["nets"] for r, p in n["nodes"]}
    # The part with most pins (the board) goes first; the rest fill three columns.
    parts = sorted(circuit["components"], key=lambda c: -len(c["pins"]))
    columns: list[list] = [[], [], []]
    heights = [0.0, 0.0, 0.0]
    for i, part in enumerate(parts):
        col = 0 if i == 0 else min((1, 2) if len(parts) > 3 else (1,), key=lambda k: heights[k])
        columns[col].append(part)
        heights[col] += _height(part) + 2.2

    drawing = schemdraw.Drawing(canvas="matplotlib")
    drawing.config(fontsize=9)
    step = _WIDTH + 6.4
    for col, stack in enumerate(columns):
        x, top = col * step, 0.0
        for part in stack:
            height = _height(part)
            left, right = _sides(part)
            y = top - height
            drawing += elm.Rect(corner1=(x, y), corner2=(x + _WIDTH, top)).at((0, 0)).theta(0)
            mark = "" if part["confirmed"] or part["type"] in ("resistor", "led", "capacitor") else " (?)"
            title = f"{part['ref']}: {part['name']} {part['value']}".strip() + mark
            drawing += elm.Label().theta(0).at((x + _WIDTH / 2, top + 0.35)).label(title, fontsize=10)
            for side, group in (("l", left), ("r", right)):
                edge, sign = (x, -1) if side == "l" else (x + _WIDTH, 1)
                for i, pin in enumerate(group):
                    py = top - (i + 1) * _SPACING
                    net = net_of.get((part["ref"], pin["name"]))
                    color = _COLORS[net["kind"]] if net else "#999999"
                    drawing += elm.Line().at((edge, py)).to((edge + sign * 0.6, py)).color(color)
                    drawing += elm.Label().theta(0).at((edge - sign * 0.15, py)).label(
                        pin["name"], halign="right" if side == "r" else "left", valign="center")
                    if net:
                        tag = net["name"] + (f" [{net['protocol']}]" if net["protocol"] else "")
                        drawing += elm.Dot(radius=0.06).at((edge + sign * 0.6, py)).color(color)
                        drawing += elm.Label().theta(0).at((edge + sign * 0.75, py)).label(
                            tag, halign="left" if sign > 0 else "right", valign="center",
                            color=color)
            top = y - 2.2

    drawing += elm.Label().theta(0).at((-2.5, 1.5)).label(
        circuit["name"], fontsize=14, halign="left")
    bottom = -max(heights) - 0.2
    lines = ["Ligações:"] + [
        f"  {n['name']}: " + "  —  ".join(f"{r}.{p}" for r, p in n["nodes"]) for n in circuit["nets"]]
    lines += ["", "NÃO VALIDADO em bancada. (?) = pinagem não confirmada."]
    lines += [f"  {level}: {text}" for level, text in warnings[:14]]
    drawing += elm.Label().theta(0).at((-2.5, bottom)).label("\n".join(lines), halign="left", valign="top")

    low = bottom - 0.42 * (len(lines) + 1)
    width = 3 * step + 2
    figure = Figure(figsize=(width * 0.5, (2.5 - low) * 0.5))
    axis = figure.add_axes((0, 0, 1, 1))
    drawing.draw(canvas=axis, show=False)
    axis.set_axis_off()
    files = []
    for suffix in ("svg", "png", "pdf"):
        path = out / f"diagrama.{suffix}"
        figure.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
        files.append(path)
    return files


def bill_of_materials(circuit: dict, out: Path) -> Path:
    groups: dict[tuple, list] = {}
    for c in circuit["components"]:
        groups.setdefault((c["name"], c["value"], c["source"], c["confirmed"]), []).append(c["ref"])
    path = out / "lista_de_componentes.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        sheet = csv.writer(fh)
        sheet.writerow(["Qtd", "Referências", "Componente", "Valor", "Fonte", "Pinagem confirmada"])
        for (name, value, source, confirmed), refs in groups.items():
            row = [len(refs), " ".join(refs), name, value, source, "sim" if confirmed else "não"]
            # A leading = + - @ would be run as a formula by a spreadsheet.
            sheet.writerow([f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v for v in row])
    return path


def viewer(circuit: dict, out: Path) -> Path:
    """An HTML page to zoom and drag the diagram, with the explanation."""
    svg = (out / "diagrama.svg").read_text(encoding="utf-8")
    svg = svg[svg.index("<svg"):]
    page = f"""<!doctype html><meta charset="utf-8"><title>{html.escape(circuit['name'])}</title>
<style>body{{margin:0;font:14px sans-serif;background:#fff}}#v{{height:75vh;overflow:hidden;
border-bottom:1px solid #ccc;cursor:grab}}#v svg{{transform-origin:0 0;width:100%;height:100%}}
pre{{white-space:pre-wrap;padding:0 16px}}</style>
<div id="v">{svg}</div><pre>{html.escape(circuit['explanation'])}</pre>
<script>const v=document.getElementById('v'),s=v.querySelector('svg');let k=1,x=0,y=0,d=null;
const a=()=>s.style.transform=`translate(${{x}}px,${{y}}px) scale(${{k}})`;
v.onwheel=e=>{{e.preventDefault();const f=e.deltaY<0?1.15:1/1.15,r=v.getBoundingClientRect(),
px=e.clientX-r.left,py=e.clientY-r.top;x=px-(px-x)*f;y=py-(py-y)*f;k*=f;a()}};
v.onpointerdown=e=>{{d=[e.clientX-x,e.clientY-y];v.setPointerCapture(e.pointerId)}};
v.onpointermove=e=>{{if(d){{x=e.clientX-d[0];y=e.clientY-d[1];a()}}}};v.onpointerup=()=>d=null;</script>"""
    path = out / "visualizar.html"
    path.write_text(page, encoding="utf-8")
    return path
