"""The circuit as data, and the projects on disk.

Everything else (checks, drawing, KiCad, code) is derived from this structure,
so what is drawn and what is checked cannot disagree.

    circuit = {"name", "description", "explanation", "assumptions": [str],
               "components": [{"ref", "name", "type", "value", "source", "confirmed",
                               "pins": [{"name", "kind", "v", "vmin", "vmax"}]}],
               "nets": [{"name", "kind", "protocol", "nodes": [[ref, pin]]}]}

A voltage that is not known stays None; nothing fills it in.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path.home() / "Documents" / "JARVIS Electronics"

PIN_KINDS = ("power_out", "power_in", "gnd", "in", "out", "io", "passive")
NET_KINDS = ("power", "gnd", "signal")


def _text(value, limit: int = 200) -> str:
    return " ".join(str(value if value is not None else "").split())[:limit]


def _number(value) -> float | None:
    try:
        return float(str(value).replace(",", ".").rstrip("Vv "))
    except (TypeError, ValueError):
        return None


def clean_pin(raw) -> dict | None:
    if isinstance(raw, str):
        raw = {"name": raw}
    if not isinstance(raw, dict) or not _text(raw.get("name"), 24):
        return None
    kind = _text(raw.get("kind")).lower()
    return {"name": _text(raw["name"], 24), "kind": kind if kind in PIN_KINDS else "passive",
            "v": _number(raw.get("v")), "vmin": _number(raw.get("vmin")),
            "vmax": _number(raw.get("vmax"))}


def clean(raw) -> dict:
    """A well-formed circuit from whatever a model (or a hand edit) produced."""
    if not isinstance(raw, dict):
        raise ValueError("the circuit is not a JSON object")
    components = []
    for i, c in enumerate(raw.get("components") or [], 1):
        if not isinstance(c, dict):
            continue
        pins, seen = [], set()
        for p in map(clean_pin, c.get("pins") or []):
            if p and p["name"] not in seen:
                seen.add(p["name"])
                pins.append(p)
        components.append({
            "ref": re.sub(r"[^A-Za-z0-9_]", "", str(c.get("ref") or "")) or f"X{i}",
            "name": _text(c.get("name"), 60) or "component",
            "type": _text(c.get("type"), 24).lower(), "value": _text(c.get("value"), 24),
            "source": _text(c.get("source"), 300), "confirmed": bool(c.get("confirmed")),
            "pins": pins[:60]})
    if not components:
        raise ValueError("the circuit has no components")

    nets = []
    for i, n in enumerate(raw.get("nets") or [], 1):
        if not isinstance(n, dict):
            continue
        nodes = []
        for node in n.get("nodes") or []:
            if isinstance(node, (list, tuple)) and len(node) == 2:
                pair = [str(node[0]).strip(), _text(node[1], 24)]
                if pair not in nodes:
                    nodes.append(pair)
        kind = _text(n.get("kind")).lower()
        nets.append({"name": _text(n.get("name"), 24) or f"NET{i}",
                     "kind": kind if kind in NET_KINDS else "signal",
                     "protocol": _text(n.get("protocol"), 16), "nodes": nodes})
    return {"name": _text(raw.get("name"), 60) or "circuito",
            "description": _text(raw.get("description"), 400),
            "explanation": str(raw.get("explanation") or "").strip()[:6000],
            "assumptions": [_text(a, 300) for a in raw.get("assumptions") or []][:12],
            "components": components[:40], "nets": nets[:80]}


# ── Projects and versions ────────────────────────────────────────────────────

def slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "circuito"


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def state() -> dict:
    return read_json(ROOT / "state.json", {})


def set_state(**changes) -> None:
    write_json(ROOT / "state.json", {**state(), **changes})


def projects() -> list[str]:
    return sorted(p.name for p in ROOT.glob("*") if (p / "v001").is_dir()) if ROOT.is_dir() else []


def versions(project: str) -> list[int]:
    return sorted(int(p.name[1:]) for p in (ROOT / slug(project)).glob("v[0-9]*")
                  if p.name[1:].isdigit())


def folder(project: str, version: int = 0) -> Path:
    found = versions(project)
    if not found:
        raise ValueError(f"there is no project '{project}'")
    if version and version not in found:
        raise ValueError(f"project '{project}' has versions {found}")
    return ROOT / slug(project) / f"v{version or found[-1]:03d}"


def load(project: str, version: int = 0) -> dict:
    data = read_json(folder(project, version) / "circuit.json", None)
    if data is None:
        raise ValueError(f"circuit.json of '{project}' cannot be read")
    return clean(data)


def new_version(project: str, circuit: dict) -> Path:
    """Saved versions are never written over."""
    found = versions(project)
    out = ROOT / slug(project) / f"v{(found[-1] if found else 0) + 1:03d}"
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "circuit.json", circuit)
    set_state(project=slug(project))
    return out
