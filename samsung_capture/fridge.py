"""Map a refrigerator's resources onto the stored layout.

Only temperatures and energy are stored. A row is (tags, fields). Each
compartment gets a row, and energy goes in one without a compartment tag.
"""
import math

P = "x.com.samsung.da."
# Some resources call the fridge compartment "cooler".
COMPARTMENTS = {"cooler": "fridge"}


def _compartment(name) -> str:
    name = str(name).lower()
    return COMPARTMENTS.get(name, name)


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _present(fields: dict) -> dict:
    return {k: v for k, v in fields.items() if v is not None and v != ""}


def _items(resources: dict, href: str) -> list:
    items = resources.get(href, {}).get(P + "items")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _temperatures(resources):
    for item in _items(resources, "/temperatures/vs/0"):
        name = _compartment(item.get(P + "description") or item.get(P + "id", ""))
        fields = _present({
            "current": _number(item.get(P + "current")),
            "desired": _number(item.get(P + "desired")),
            "min": _number(item.get(P + "minimum")),
            "max": _number(item.get(P + "maximum")),
            "unit": item.get(P + "unit"),
        })
        if name and fields:
            yield name, fields


def _energy(resources) -> dict:
    rep = resources.get("/energy/consumption/vs/0", {})
    total = _number(rep.get(P + "cumulativePower"))  # energy, despite its name
    wh = rep.get(P + "cumulativeUnit", "Wh") == "Wh"
    fields = _present({
        "power_w": _number(rep.get(P + "instantaneousPower")),
        # A lifetime counter reading 0 or less is a glitch, not a reset.
        "energy_wh": total if wh and total and total > 0 else None,
        "saved_energy_wh": _number(rep.get(P + "cumulativeSavedPower")) if wh else None,
        "cumulative_consumption": _number(rep.get(P + "cumulativeConsumption")),
    })
    return fields


def rows(resources: dict) -> list:
    out = [({"compartment": name}, fields) for name, fields in sorted(_temperatures(resources))]
    energy = _energy(resources)
    if energy:
        out.append(({}, energy))
    return out
