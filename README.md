# Typhur integration for Home Assistant

A native Home Assistant custom integration that connects **Typhur** devices
(e.g. Sync Quad, Sync Dual and other WT-series models) to Home Assistant
through the Typhur cloud.

## Features

- Config flow sign-in with your Typhur account (email + password), with
  region selection (EU / US) and optional country override
- Automatic re-authentication handling and a reauth flow
- Cloud polling of all devices bound to your account
- Climate entity per device: current temperature (probe average), target
  temperature, and HVAC mode (cooking vs. idle)
- Sensors per device: cooking time, cooking state, battery, WiFi signal
- Temperature sensor per probe

## Installation

### HACS (recommended)

1. Add this repository as a custom repository in HACS (category: Integration)
2. Install "Typhur" and restart Home Assistant

### Manual

Copy `custom_components/typhur` into your Home Assistant
`custom_components` directory and restart.

## Configuration

Settings → Devices & Services → Add Integration → "Typhur", then enter:

- **Email** / **Password** of your Typhur account
- **Region**: Europe (`api.iot.typhur.de`) or US (`api.iot.typhur.com`)
- **Country code** (optional): your account's ISO country code, needed when it
  differs from the region default (e.g. CA, AU, NZ on the US endpoint)

## How it works

The integration logs in to the Typhur cloud REST API (the same API the Typhur
app uses), requests the bound device list including each device's latest
status, and polls it every 30 seconds. Temperatures reported by the devices
in tenths of a degree Fahrenheit are converted to Celsius.

## Credits

Inspired by [oleost/typhurHA](https://github.com/oleost/typhurHA).
