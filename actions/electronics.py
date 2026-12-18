"""
actions/electronics.py — electronics by voice: identify parts with the camera,
design circuits, check them, draw them, write their code and keep the versions.

The model proposes; code (actions/_electronics) checks, draws and exports.
Projects are saved in Documents/JARVIS Electronics, one folder per version.

Needs:  pip install schemdraw matplotlib
"""
from __future__ import annotations

import json
import os
import webbrowser
from pathlib import Path

from actions._electronics import ai, draw, kicad, library, model, rules
from core import outcome

_PASSIVE = ("resistor", "led", "capacitor", "diode")


def _log(player, text: str) -> None:
    print(f"[Electronics] {text}")
    if player:
        player.write_log(text)


def _image(p: dict, player) -> tuple[bytes, str]:
    """A file the user gave (or attached on screen), else a camera shot."""
    path = str(p.get("file_path") or "")
    if not path and str(p.get("source") or "").lower() == "file":
        path = str(getattr(player, "current_file", None) or "")
        if not path:
            raise ValueError("no image is attached")
    if path:
        file = Path(path).expanduser()
        kinds = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".webp": "image/webp"}
        if file.suffix.lower() not in kinds or not file.is_file():
            raise ValueError("give a PNG, JPG or WEBP image")
        return file.read_bytes(), kinds[file.suffix.lower()]
    from actions.screen_processor import _capture_camera
    data, mime = _capture_camera()
    if player and hasattr(player, "show_camera_frame"):
        player.show_camera_frame(data)
    return data, mime


def _project(p: dict) -> str:
    name = str(p.get("project") or model.state().get("project") or "")
    if not name:
        raise ValueError("there is no project yet; ask for a circuit first")
    return model.slug(name)


def _show(player, title: str, text: str) -> None:
    if player and hasattr(player, "show_content"):
        player.show_content(title, text)


def _publish(circuit: dict, player) -> tuple[Path, list]:
    """Save a new version with every file derived from it, and show it."""
    warnings = rules.check(circuit)
    name = model.slug(circuit["name"])
    out = model.new_version(name, circuit)
    draw.render(circuit, out, warnings)
    draw.bill_of_materials(circuit, out)
    draw.viewer(circuit, out)
    kicad.export(circuit, out, name)
    if player and hasattr(player, "show_image"):
        player.show_image(str(out / "diagrama.png"), circuit["name"])
    notes = "\n".join(f"{level}: {text}" for level, text in warnings)
    _show(player, circuit["name"], f"{circuit['explanation']}\n\n{notes}\n\nArquivos: {out}")
    return out, warnings


def _report(action: str, circuit: dict, out: Path, warnings: list) -> str:
    errors = [t for level, t in warnings if level == rules.ERROR]
    head = outcome.done(action, project=model.slug(circuit["name"]), version=out.name,
                        errors=len(errors), warnings=len(warnings) - len(errors),
                        validated="no: automatic checks only, never built or simulated")
    lines = [f"{level}: {text}" for level, text in warnings[:8]]
    body = outcome.untrusted("circuit", "\n".join([circuit["description"], *lines]))
    return f"{head}\n{body}\nThe diagram and the wiring steps are on screen."


# ── Actions ──────────────────────────────────────────────────────────────────

def _identify(p: dict, player) -> str:
    found = ai.identify(_image(p, player), str(p.get("request") or ""))
    parts = [c for c in found.get("components") or [] if isinstance(c, dict)]
    if not parts:
        return outcome.failed("electronics_identify",
                              "no component recognised; " + str(found.get("advice") or ""))
    model.set_state(seen=parts[:8])
    text = json.dumps(found, indent=2, ensure_ascii=False)
    _show(player, "Componentes", text)
    return (outcome.done("electronics_identify", count=len(parts)) + "\n"
            + outcome.untrusted("camera", text[:3000])
            + "\nSay the confidence of each. 'research' confirms a model in its datasheet.")


def _design(p: dict, player) -> str:
    request = str(p.get("request") or "").strip()
    if not request:
        return outcome.ask("electronics_design", "what should the circuit do")
    state = model.state()
    seen = state.get("seen") or []
    current = None
    if not p.get("new") and (p.get("project") or state.get("project")):
        current = model.load(_project(p))

    _log(player, "Consultando datasheets...")
    names = ai.parts_needed(request, json.dumps(
        {"seen": seen, "circuit": [c["name"] for c in (current or {}).get("components", [])]},
        ensure_ascii=False))
    known = []
    for name in names:
        entry = library.research(name, ai.ask_json, log=print)
        if entry:
            known.append(entry)

    _log(player, "Desenhando o circuito...")
    problems = None
    for attempt in range(2):
        circuit = model.clean(ai.design(request, current, known, seen, problems))
        _apply_library(circuit)
        problems = [t for level, t in rules.check(circuit) if level == rules.ERROR]
        if not problems:
            break
    if current:                        # a change stays in the same project
        circuit["name"] = current["name"]
    elif model.versions(circuit["name"]):
        base, n = circuit["name"], 2
        while model.versions(f"{base} {n}"):
            n += 1
        circuit["name"] = f"{base} {n}"
    out, warnings = _publish(circuit, player)
    return _report("electronics_design", circuit, out, warnings)


def _apply_library(circuit: dict) -> None:
    """Datasheet data wins over the model's: its pins replace the proposed ones."""
    for c in circuit["components"]:
        entry = None if c["type"] in _PASSIVE else library.get(c["name"])
        c["confirmed"], c["source"] = False, ""
        if entry:
            c["source"], c["confirmed"] = entry["source"], entry["confirmed"]
        if entry and entry["confirmed"]:
            proposed = {x["name"]: x for x in c["pins"]}
            merged = []
            for pin in entry["pins"]:
                guess = proposed.get(pin["name"], {})
                merged.append({**pin, **{k: guess.get(k) for k in ("v", "vmin", "vmax")
                                         if pin[k] is None}})
            c["pins"] = merged


def _analyse(p: dict, player) -> str:
    circuit = None
    if model.state().get("project"):
        circuit = model.load(_project(p))
    text = ai.analyse(_image(p, player), str(p.get("request") or ""), circuit)
    _show(player, "Análise do circuito", text)
    return (outcome.done("electronics_analyse", validated="no: judged from a picture") + "\n"
            + outcome.untrusted("camera", text[:4000]))


def _research(p: dict, player) -> str:
    name = str(p.get("component") or p.get("request") or "").strip()
    if not name:
        return outcome.ask("electronics_research", "which component")
    entry = library.research(name, ai.ask_json)
    if not entry:
        return outcome.failed("electronics_research", "no readable datasheet was found")
    text = json.dumps(entry, indent=2, ensure_ascii=False)
    _show(player, name, text)
    return (outcome.done("electronics_research", confirmed=entry["confirmed"],
                         source=entry["source"]) + "\n" + outcome.untrusted("web", text[:4000]))


def _code(p: dict, player) -> str:
    project = _project(p)
    circuit = model.load(project)
    python = "python" in str(p.get("language") or "").lower()
    language = "MicroPython" if python else "Arduino C++"
    source = ai.code(circuit, language, str(p.get("request") or ""))
    base = model.folder(project)
    # Arduino IDE wants the sketch in a folder of the same name.
    path = base / "main.py" if python else base / project / f"{project}.ino"
    if path.exists():                  # never overwrite code the user may have edited
        n = 2
        while (path.parent / f"{path.stem}_{n}{path.suffix}").exists():
            n += 1
        path = path.parent / f"{path.stem}_{n}{path.suffix}"
    path.parent.mkdir(exist_ok=True)
    path.write_text(source, encoding="utf-8")
    _show(player, f"{language} - {circuit['name']}", source)
    wrong = ai.unwired_gpios(source, circuit)
    return outcome.done("electronics_code", file=str(path), tested="no: not compiled",
                        check_these_gpios=", ".join(map(str, wrong)) or None)


def _open(p: dict, player) -> str:
    project = _project(p)
    version = int(p.get("version") or 0)
    base = model.folder(project, version)
    model.set_state(project=project)
    if str(p.get("action")) == "export":
        if os.name == "nt":
            os.startfile(base)
        else:
            webbrowser.open(base.as_uri())
    else:
        webbrowser.open((base / "visualizar.html").as_uri())
    files = ", ".join(sorted(x.name for x in base.iterdir() if x.is_file()))
    return outcome.done("electronics_" + str(p.get("action")), folder=str(base), files=files)


def _list(p: dict, player) -> str:
    rows = [f"{n}: versions {model.versions(n)}" for n in model.projects()]
    return "\n".join(rows) if rows else "No saved projects."


def _restore(p: dict, player) -> str:
    project, version = _project(p), int(p.get("version") or 0)
    if not version:
        return outcome.ask("electronics_restore", f"which version, of {model.versions(project)}")
    circuit = model.load(project, version)
    out, warnings = _publish(circuit, player)       # the old one, as a new version
    return _report("electronics_restore", circuit, out, warnings)


def _redraw(p: dict, player) -> str:
    """After circuit.json was edited by hand."""
    circuit = model.load(_project(p))
    out, warnings = _publish(circuit, player)
    return _report("electronics_redraw", circuit, out, warnings)


_ACTIONS = {"identify": _identify, "design": _design, "analyse": _analyse,
            "research": _research, "code": _code, "show": _open, "export": _open,
            "list": _list, "restore": _restore, "redraw": _redraw}


def electronics(parameters: dict, player=None) -> str:
    p = dict(parameters or {})
    action = str(p.get("action") or "").lower().strip().replace("analyze", "analyse")
    p["action"] = action
    if action not in _ACTIONS:
        return outcome.failed("electronics", "unknown action")
    try:
        return _ACTIONS[action](p, player)
    except ImportError as e:
        result = outcome.failed(f"electronics_{action}",
                                f"missing package {e.name}; run pip install schemdraw matplotlib")
    except Exception as e:
        result = outcome.failed(f"electronics_{action}", str(e) or type(e).__name__)
    _log(player, result)
    return result


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "electronics",
    "description": (
        "Electronics engineering. identify: recognise boards, sensors and parts on the camera. "
        "design: create a circuit, or change the current one ('add a display') - draws it, checks "
        "it, saves a version. analyse: review a circuit seen by camera or image. research: a "
        "component's datasheet, pinout and limits. code: Arduino C++ or MicroPython for the "
        "project. show: open the zoomable diagram. export: open the folder with PNG, SVG, PDF, "
        "KiCad and parts list. list, restore (an old version), redraw. Use this for anything about "
        "circuits, wiring or electronic parts, and never answer a pinout from memory. design "
        "takes a minute or two: say so first. Never call a circuit validated."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "identify | design | analyse | research | code | show | "
                                      "export | list | restore | redraw"},
            "request": {"type": "STRING",
                        "description": "What the user wants, complete, with what was said before"},
            "new": {"type": "BOOLEAN",
                    "description": "design: true for a new project, false to change the current one"},
            "project": {"type": "STRING", "description": "Project name; empty = the current one"},
            "version": {"type": "INTEGER", "description": "For show, export or restore"},
            "component": {"type": "STRING", "description": "For research: the exact model"},
            "language": {"type": "STRING", "description": "For code: arduino | micropython"},
            "source": {"type": "STRING", "description": "camera (default) | file (attached image)"},
            "file_path": {"type": "STRING", "description": "Image to look at, if a path was given"},
        },
        "required": ["action"],
    },
    "handler": electronics,
}
