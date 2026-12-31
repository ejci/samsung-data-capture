"""Map a refrigerator's resources onto the stored layout.

Only temperatures are stored. A row is (tags, fields), one per compartment.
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


def rows(resources: dict) -> list:
    return [({"compartment": name}, fields) for name, fields in sorted(_temperatures(resources))]
