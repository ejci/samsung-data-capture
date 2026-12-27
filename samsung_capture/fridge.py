"""Map a refrigerator's resources onto the stored layout.

Only what is named here is stored, so identity and network data never is.
A row is (tags, fields). Each compartment gets a row, and the appliance as a
whole gets one without a compartment tag.
"""
import math

P = "x.com.samsung.da."
# The door resources call the fridge compartment "cooler".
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


def _switch(value):
    return {"On": True, "Off": False}.get(value)


def _text(value):
    """Some models report a single value, others a list of them."""
    if isinstance(value, list):
        return ",".join(map(str, value))
    return None if value is None else str(value)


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


def _doors(resources):
    # /door/<name>/0 says which door it is; the /doors list only numbers them.
    doors = {
        href.split("/")[2]: rep.get("openState")
        for href, rep in resources.items()
        if href.startswith("/door/") and len(href.split("/")) == 4
    }
    if not doors:
        doors = {
            str(i.get(P + "id")): i.get(P + "openState")
            for i in _items(resources, "/doors/vs/0")
        }
    for name, state in sorted(doors.items()):
        if state:
            yield _compartment(name), {"open": state == "Open"}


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


def _state(resources) -> dict:
    def get(href, key):
        return resources.get(href, {}).get(key)

    return _present({
        "rapid_fridge": _switch(get("/refrigeration/vs/0", P + "rapidFridge")),
        "rapid_freezing": _switch(get("/refrigeration/vs/0", P + "rapidFreezing")),
        "modes": _text(get("/mode/vs/0", P + "modes")),
        "running_mode": _number(get("/runningmode/vs/0", P + "runningMode")),
        "ai_energy_level": _number(get("/energy/ailevel/vs/0", "aiLevel")),
        "drlc_level": _number(get("/drlc/vs/0", P + "drlcLevel")),
        "selfcheck_result": _text(get("/selfcheck/vs/0", P + "result")),
        "selfcheck_error": _text(get("/selfcheck/vs/0", P + "error")),
    })


def rows(resources: dict) -> list:
    compartments = {}
    for section in (_temperatures, _doors):
        for name, fields in section(resources):
            compartments.setdefault(name, {}).update(fields)
    out = [({"compartment": name}, fields) for name, fields in sorted(compartments.items())]
    appliance = {**_energy(resources), **_state(resources)}
    if appliance:
        out.append(({}, appliance))
    return out
