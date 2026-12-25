# Typhur integration for Home Assistant

A native Home Assistant custom integration that connects **Typhur** devices
(e.g. Sync Quad, Sync Dual and other WT-series models) to Home Assistant
through the Typhur cloud.

> ## Disclaimer
>
> This project is vibe coded and not actively maintained — it was developed
> for personal use. Feel free to fork, copy, or reuse it however you like.
> It is **not affiliated with Typhur** and is not supported by Typhur in any
> way. Use at your own risk.

## Features

- Config flow sign-in with your Typhur account (email + password), with
  region selection (EU / US) and optional country override
- Automatic re-authentication handling and a reauth flow
- Cloud polling of all devices bound to your account
- Climate entity per device: current temperature (probe average), target
  temperature, and HVAC mode (HEAT while cooking, otherwise OFF)
- Sensors per device: online status, cooking time, remaining cooking time,
  cooking progress (% done, available once the device reports a cook end
  time), target temperature, cooking state, battery, WiFi signal
- Entities automatically become unavailable when the device reports offline

## Installation

### HACS (recommended)

1. Add this repository as a custom repository in HACS (category: Integration)
2. Install "Typhur" and restart Home Assistant

### Manual

Copy `custom_components/typhur` into your Home Assistant
`custom_components` directory and restart.

## Setup guide (UI)

1. Open **Settings → Devices & Services** in Home Assistant and click
   **+ Add Integration**.
2. Search for **Typhur** and select it.
3. Enter the credentials of your Typhur account:
   - **Email** and **Password** you use in the Typhur app
   - **Region**: Europe (`api.iot.typhur.de`) or US (`api.iot.typhur.com`)
   - **Country code** (optional): the ISO country code of your account, needed
     when it differs from the region default (e.g. `DK`, `CA`, `AU`, `NZ`)
4. Submit. The integration logs in to the Typhur cloud, discovers all devices
   bound to your account, and creates a config entry. Your devices now appear
   under **Settings → Devices & Services → Typhur** with a climate entity and
   sensors (cooking time, cooking state, battery, WiFi signal, probe
   temperatures).
5. Add the entities to a dashboard: open a dashboard, click **+ Add card**,
   and pick the Typhur climate card or sensor tiles.

![Typhur dashboard cards](docs/screenshots/02-dashboard-typhur.png)

> Note: if a device is powered off, the Typhur cloud reports it as offline
> and temperatures/cooking values show as unknown until it is switched on.

## How it works

The integration logs in to the Typhur cloud REST API (the same API the Typhur
app uses), requests the bound device list including each device's latest
status, and polls it every 30 seconds. Temperatures reported by the devices
in tenths of a degree Fahrenheit are converted to Celsius.

## Credits

Inspired by [oleost/typhurHA](https://github.com/oleost/typhurHA).
