"""Power state of TVs and soundbars, from their REST API on port 8001."""
import requests

TIMEOUT_S = 3


class PowerDevice:
    def __init__(self, host: str):
        self.host = host

    def close(self) -> None:
        pass

    def read(self) -> list:
        """Rows of (tags, fields). Raises requests exceptions when nothing answers."""
        response = requests.get(f"http://{self.host}:8001/api/v2/", timeout=TIMEOUT_S)
        response.raise_for_status()
        state = response.json().get("device", {}).get("PowerState")  # absent on older models
        fields = {"powered_on": state == "on" if state else True}
        if state:
            fields["power_state_str"] = state
        return [({}, fields)]
