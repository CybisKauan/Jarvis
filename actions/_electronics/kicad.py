"""Export as a KiCad schematic (format of KiCad 7, which later versions open).

Each part gets a symbol built from its own pin list and each connected pin a
global label with the net's name, so KiCad reads the same netlist. Footprints
are not assigned: choose them in KiCad before designing a board.
"""
from __future__ import annotations

import uuid
from pathlib import Path

_TYPE = {"power_out": "power_out", "power_in": "power_in", "gnd": "power_in", "in": "input",
         "out": "output", "io": "bidirectional", "passive": "passive"}
_P = 2.54


def _q(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', "'") + '"'


def _font(justify: str = "") -> str:
    extra = f" (justify {justify})" if justify else ""
    return f"(effects (font (size 1.27 1.27)){extra})"


def _layout(component: dict) -> list:
    """(pin, x, y, angle) relative to the symbol; y grows upwards in a symbol."""
    pins = component["pins"]
    half = (len(pins) + 1) // 2
    out = []
    for i, pin in enumerate(pins):
        left = i < half
        row = i if left else i - half
        out.append((pin, -12.7 if left else 12.7, -row * _P, 0 if left else 180))
    return out


def export(circuit: dict, out: Path, filename: str) -> Path:
    root = str(uuid.uuid4())
    net_of = {(r, p): n["name"] for n in circuit["nets"] for r, p in n["nodes"]}
    library, body = [], []
    x, y, row_height = 63.5, 50.8, 0.0
    for c in circuit["components"]:
        lib = f"jarvis:{c['ref']}"
        rows = (len(c["pins"]) + 1) // 2
        height = max(rows, 1) * _P + _P
        shapes = [f"(rectangle (start -10.16 {_P}) (end 10.16 {-(rows - 1) * _P - _P:.2f}) "
                  "(stroke (width 0.254) (type default)) (fill (type background)))"]
        for number, (pin, px, py, angle) in enumerate(_layout(c), 1):
            shapes.append(
                f"(pin {_TYPE[pin['kind']]} line (at {px} {py:.2f} {angle}) (length 2.54) "
                f"(name {_q(pin['name'])} {_font()}) (number \"{number}\" {_font()}))")
        props = lambda ref, value, at_y: (
            f"(property \"Reference\" {_q(ref)} (at {at_y[0]:.2f} {at_y[1]:.2f} 0) {_font()}) "
            f"(property \"Value\" {_q(value)} (at {at_y[0]:.2f} {at_y[2]:.2f} 0) {_font()})")
        library.append(f"(symbol {_q(lib)} (in_bom yes) (on_board yes) "
                       f"{props(c['ref'], c['name'], (0, 7.62, 5.08))} "
                       f"(symbol \"{c['ref']}_1_1\" {' '.join(shapes)}))")

        if x > 250:
            x, y, row_height = 63.5, y + row_height + 25.4, 0.0
        value = f"{c['name']} {c['value']}".strip()
        numbers = " ".join(f"(pin \"{n}\" (uuid {uuid.uuid4()}))" for n in range(1, len(c["pins"]) + 1))
        body.append(
            f"(symbol (lib_id {_q(lib)}) (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) "
            f"(uuid {uuid.uuid4()}) {props(c['ref'], value, (x, y - 7.62, y - 5.08))} {numbers} "
            f"(instances (project {_q(filename)} (path \"/{root}\" (reference {_q(c['ref'])}) (unit 1)))))")
        for pin, px, py, angle in _layout(c):
            net = net_of.get((c["ref"], pin["name"]))
            at = f"{x + px:.2f} {y - py:.2f}"
            if net:
                turn, just = (180, "right") if angle == 0 else (0, "left")
                body.append(f"(global_label {_q(net)} (shape passive) (at {at} {turn}) "
                            f"{_font(just)} (uuid {uuid.uuid4()}))")
            else:
                body.append(f"(no_connect (at {at}) (uuid {uuid.uuid4()}))")
        row_height = max(row_height, height)
        x += 76.2

    text = (f"(kicad_sch (version 20230121) (generator jarvis)\n (uuid {root})\n (paper \"A2\")\n"
            f" (lib_symbols\n  " + "\n  ".join(library) + "\n )\n " + "\n ".join(body)
            + "\n (sheet_instances (path \"/\" (page \"1\")))\n)\n")
    path = out / f"{filename}.kicad_sch"
    path.write_text(text, encoding="utf-8")
    return path
