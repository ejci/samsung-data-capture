# Samsung Data Capture

Reads Samsung appliances over the local network and stores the values in InfluxDB 2.
Read-only: no command is ever sent to an appliance.

| Type | How it is read | What you get |
|---|---|---|
| `refrigerator` | CoAP-DTLS ([smartthings-local](https://github.com/QuiteYellow/SmartThings-Local)) | Temperatures, doors, power, energy, modes, self-check |
| `soundbar` | REST (8001) | Power state |
| `tv` | REST (8001) | Power state |

A TV or soundbar that does not answer is stored as `powered_on=false`, with
`samsung_status` `reachable=false`. A network fault looks the same as "off".

Tested against a refrigerator, a TV and a soundbar.

## Start here: probe

Find out what the collector can read from your appliances. Needs Python 3.11 or newer.
Stop a running collector first: an appliance accepts one local client at a time.

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m samsung_capture probe 192.168.1.20 192.168.1.30
```

The output holds appliance state, so look it over before sharing it.

## Run

```bash
cp .env.example .env   # then edit
docker compose up -d --build
```

Without Docker: `.venv/bin/python -m samsung_capture`. Set `SAMSUNG_DRY_RUN=true`
to log points without writing them.

`compose.yaml` uses host networking, which Docker supports fully on Linux.

## Run from GitHub on a server

Docker can build straight from the repository, so the server needs only a compose
file:

```yaml
services:
  samsung-data-capture:
    build: https://github.com/ejci/samsung-data-capture.git#main
    network_mode: host
    restart: unless-stopped
    stop_grace_period: 20s
    logging:
      options:
        max-size: "10m"
        max-file: "3"
    environment:
      SAMSUNG_DEVICES: fridge=refrigerator@192.168.1.20,living-tv=tv@192.168.1.30
      SAMSUNG_POLL_INTERVAL: "60000"
      INFLUX_URL: http://localhost:8086
      INFLUX_TOKEN: ${INFLUX_TOKEN}
      INFLUX_ORG: my-org
      INFLUX_BUCKET: my-bucket
```

Put `INFLUX_TOKEN=...` in a `.env` file next to the compose file, then run
`docker compose up -d --build`. Run the same command again to update.

## Data

| Measurement | Tags | Fields |
|---|---|---|
| `samsung_refrigerator` | `device`, `compartment` (`fridge`, `freezer`) | `current`, `desired`, `min`, `max`, `unit`, `open` |
| `samsung_refrigerator` | `device` (whole appliance) | `power_w`, `energy_wh`, `saved_energy_wh`, `cumulative_consumption`, `rapid_fridge`, `rapid_freezing`, `modes`, `running_mode`, `ai_energy_level`, `drlc_level`, `selfcheck_result`, `selfcheck_error` |
| `samsung_tv`, `samsung_soundbar` | `device` | `powered_on`, `power_state_str` |
| `samsung_status` | `device`, `type` | `reachable` |

`device` is the name from `SAMSUNG_DEVICES`. A field is left out when the appliance
does not report it. `cumulative_consumption` has no known unit.

- `samsung_status` holds `reachable` for each device on each poll.
- Safe to share a bucket: all measurements start with `samsung_` except `application_errors`,
  where `service=samsung-data-capture` tells this app apart.
- `application_errors` records a failure once, when it starts or changes.
- Serial numbers, network names, MAC addresses and account data are not stored.

## Good to know

- Meant for appliances you own, on your own network.
- Older appliances that use TCP 8888 are not supported.
- An appliance accepts one local CoAP client at a time.
- Keep appliances registered in SmartThings. Removing one resets its network settings.
- Access relies on a public Samsung identity that appliances trust. A firmware update
  could end it, and anything on your LAN can use it: consider an IoT VLAN.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

## Credits and license

The local protocol comes from [SmartThings-Local](https://github.com/QuiteYellow/SmartThings-Local);
[localthings](https://github.com/mbillow/localthings) documented the appliance resources.
Not affiliated with or endorsed by Samsung. MIT licensed, see [LICENSE](LICENSE).
