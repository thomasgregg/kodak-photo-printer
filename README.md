# Kodak Photo Printer for Home Assistant

Monitor a Kodak Dock Plus PD460 using a local Bluetooth adapter or an active ESPHome Bluetooth proxy. Tested with printer firmware 26.26 and Home Assistant Core 2026.12.0. The official Kodak app starts prints.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=thomasgregg&repository=kodak-photo-printer&category=integration)

## Setup and settings

1. Place the printer in range of an adapter that can make Bluetooth connections. Power it on and disconnect the Kodak app.
2. Open the Marketplace link above and download **Kodak Photo Printer**. Restart Home Assistant Core. For a manual installation, extract the release asset `kodak_photo_printer.zip` into `custom_components/kodak_photo_printer/` in your HA configuration directory.
3. Open **Settings → Devices & services** and confirm the discovered Kodak printer. For manual discovery, choose **Add integration → Kodak Photo Printer**. Confirmation reads the printer's model before adding it.
4. To change polling, open the printer's integration entry and choose **Configure**. Enter a whole number from 1 to 60 minutes. The default is 5. Changes apply to the next scheduling check.

## Reading the device page

**Operating state** shows the latest fresh observation. The **Fault change** event includes the observed fault. **Last printer reading** timestamps it. Confirmed counters and job details remain available across connection gaps and HA restarts. Additional service counters, individual pass durations and raw battery or temperature fields are opt-in. Raw values have no verified physical unit. **Fault detected** is enabled by default and becomes unavailable when live readings expire.

HA checks its Bluetooth advertisement cache every 15 seconds. The configured interval governs active reads while the printer is visible. Brief connections fetch status and statistics; identity is refreshed when needed. When advertising resumes, HA attempts an early read after a short grace period. A failed connection backs off for at least one minute.

For a notification after a print, use the **Print activity** event entity. An observation can include multiple prints; the event carries successful and failed deltas. **Fault change** fires when a fresh reading shows a different fault or a previously observed fault clears. Event timestamps indicate when HA observed the change. First setup establishes a baseline.

## Troubleshooting

If live readings become unavailable, check power, range, the active proxy and whether the Kodak app has a connection. With this PD460 the phone and proxy cannot both read over Bluetooth. Closing the phone app may let the printer advertise again. A gap does not identify its cause. Job history has ten slots. HA can recover counts for a longer gap even if individual job details have been overwritten. Download diagnostics from the device page to inspect packet lengths and decoding status.

To remove the integration, delete its entry in **Settings → Devices & services**. HA removes the integration's saved snapshot. For a full uninstall, remove its custom component directory and restart Core.

## Development tests

From this directory, in a Python environment containing Home Assistant Core, its Bluetooth integration requirements, and coverage.py, run:

```sh
python -m coverage run --branch --source=custom_components.kodak_photo_printer -m unittest discover -s tests
python -m coverage report -m
```

The packet fixtures contain status and statistics only. See AUDIT.md for review scope and remaining limitations.
