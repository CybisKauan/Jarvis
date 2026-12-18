"""Electrical checks done by code, on the circuit data.

These catch common mistakes. Passing them does not mean the circuit works:
it has not been simulated or built.
"""
from __future__ import annotations

import re

ERROR, WARNING = "ERRO", "ATENÇÃO"

# GPIO numbers with a restriction, from Espressif's datasheets for the chips.
_ESP32 = {
    **{n: "ligado à flash do módulo, não use" for n in range(6, 12)},
    **{n: "só funciona como entrada" for n in (34, 35, 36, 39)},
    **{n: "pino de boot (strapping), pode impedir a placa de ligar" for n in (0, 2, 5, 12, 15)},
}
_ESP32_S3 = {
    **{n: "usado pela flash/PSRAM, não use" for n in range(26, 33)},
    **{n: "ocupado em módulos com PSRAM octal" for n in range(33, 38)},
    **{n: "pino de boot (strapping)" for n in (0, 3, 45, 46)},
    **{n: "usado pelo USB nativo" for n in (19, 20)},
}
_LOADS = ("motor", "solenoid", "relay_coil", "pump", "fan")


def gpio_number(pin: str) -> int | None:
    m = re.match(r"^(?:GPIO|IO|G)\s*(\d+)\b", pin.strip(), re.I)
    return int(m.group(1)) if m else None


def _restrictions(component: dict) -> dict:
    name = component["name"].lower().replace("_", "-").replace(" ", "-")
    if re.search(r"esp32-?s3", name):
        return _ESP32_S3
    if "esp32" in name and not re.search(r"esp32-?(s2|c\d|h\d|p\d)", name):
        return _ESP32
    return {}


def resistance(value: str) -> float | None:
    m = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*([kKM]?)\s*(?:Ω|ohms?|R)?\s*$", value or "")
    if not m:
        return None
    return float(m.group(1).replace(",", ".")) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6}[m.group(2)]


def check(circuit: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    parts = {}
    for c in circuit["components"]:
        if c["ref"] in parts:
            out.append((ERROR, f"Referência repetida: {c['ref']}."))
        parts[c["ref"]] = c
    pins = {(r, p["name"]): p for r, c in parts.items() for p in c["pins"]}

    used: dict[tuple, str] = {}
    for net in circuit["nets"]:
        nodes = []
        for ref, pin in net["nodes"]:
            if (ref, pin) not in pins:
                out.append((ERROR, f"A rede {net['name']} usa {ref}.{pin}, que não existe."))
            elif (ref, pin) in used:
                out.append((ERROR, f"{ref}.{pin} está em duas redes: {used[ref, pin]} e {net['name']}."))
            else:
                used[ref, pin] = net["name"]
                nodes.append((ref, pin, pins[ref, pin]))
        if len(nodes) < 2:
            out.append((WARNING, f"A rede {net['name']} não liga dois pinos."))

        kinds = {p["kind"] for _, _, p in nodes}
        if "gnd" in kinds and "power_out" in kinds and net["kind"] != "gnd":
            out.append((ERROR, f"Curto: a rede {net['name']} junta alimentação e GND."))
        sources = [(f"{r}.{n}", p["v"]) for r, n, p in nodes if p["kind"] == "power_out"]
        volts = {v for _, v in sources if v is not None}
        if len(volts) > 1:
            out.append((ERROR, f"A rede {net['name']} une fontes de tensões diferentes: "
                               f"{', '.join(f'{s} ({v:g} V)' for s, v in sources if v is not None)}."))
        drive = max([p["v"] for _, _, p in nodes
                     if p["kind"] in ("power_out", "out", "io") and p["v"] is not None], default=None)
        for ref, name, p in nodes:
            if p["kind"] not in ("power_in", "in", "io"):
                continue
            if drive is not None and p["vmax"] is not None and drive > p["vmax"] + 0.05:
                out.append((ERROR, f"{ref}.{name} aceita até {p['vmax']:g} V, mas a rede "
                                   f"{net['name']} chega a {drive:g} V."))
            if (p["kind"] == "power_in" and drive is not None and p["vmin"] is not None
                    and drive < p["vmin"] - 0.05):
                out.append((ERROR, f"{ref}.{name} precisa de pelo menos {p['vmin']:g} V e recebe "
                                   f"{drive:g} V."))
            if drive is not None and p["vmax"] is None:
                out.append((WARNING, f"Limite de tensão de {ref}.{name} desconhecido: não verificado."))

        for ref, name, _ in nodes:
            why = _restrictions(parts[ref]).get(gpio_number(name))
            if why:
                out.append((WARNING, f"{ref} {name}: {why}."))
        if any(p["kind"] in ("io", "out") for _, _, p in nodes):
            for ref, name, _ in nodes:
                if parts[ref]["type"] in _LOADS:
                    out.append((ERROR, f"{ref} ({parts[ref]['name']}) está direto num pino de sinal. "
                                       "Use um transistor ou driver, com diodo de proteção."))

    grounds = {used.get(key) for key, p in pins.items() if p["kind"] == "gnd" and key in used}
    if len(grounds) > 1:
        out.append((WARNING, f"Há GNDs separados ({', '.join(sorted(grounds))}). Sem GND comum "
                             "os sinais não funcionam, a menos que o isolamento seja proposital."))
    for (ref, name), p in pins.items():
        if (ref, name) not in used and p["kind"] in ("power_in", "gnd"):
            # A board may offer several ground or supply pins; one is enough.
            if not any(k[0] == ref and q["kind"] == p["kind"] and k in used for k, q in pins.items()):
                out.append((ERROR, f"{ref}.{name} ({'GND' if p['kind'] == 'gnd' else 'alimentação'}) "
                                   "não está ligado."))

    out += _leds(parts, circuit["nets"], pins)
    for c in parts.values():
        if c["type"] not in ("resistor", "led", "capacitor", "diode") and not c["confirmed"]:
            out.append((WARNING, f"Pinagem de {c['ref']} ({c['name']}) NÃO confirmada em datasheet."))
    return list(dict.fromkeys(out))


def _leds(parts: dict, nets: list, pins: dict) -> list:
    out = []
    for ref, led in parts.items():
        if led["type"] != "led":
            continue
        mine = [n for n in nets if any(r == ref for r, _ in n["nodes"])]
        series = [parts[r] for n in mine for r, _ in n["nodes"]
                  if r in parts and parts[r]["type"] == "resistor"]
        if not series:
            out.append((ERROR, f"LED {ref} sem resistor em série: pode queimar."))
            continue
        ohms = resistance(series[0]["value"])
        drive = max([pins[tuple(x)]["v"] for n in nets
                     if any(r == series[0]["ref"] or r == ref for r, _ in n["nodes"])
                     for x in n["nodes"]
                     if tuple(x) in pins and pins[tuple(x)]["kind"] in ("io", "out", "power_out")
                     and pins[tuple(x)]["v"] is not None], default=None)
        if ohms and drive:
            vf = 2.0      # assumed: typical red LED; said in the message
            current = max(0.0, drive - vf) / ohms * 1000
            if current > 20:
                out.append((ERROR, f"LED {ref}: cerca de {current:.0f} mA (supondo queda de {vf:g} V), "
                                   "acima de 20 mA. Aumente o resistor."))
    return out
