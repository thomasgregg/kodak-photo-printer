<div align="center">
  <img src="custom_components/kodak_photo_printer/brand/icon@2x.png" width="104" height="104" alt="Blue Kodak photo printer dock with a phone and an emerging print">
  <h1>Kodak Photo Printer for Home Assistant</h1>
  <p>Print from the Kodak app. See what happened in Home Assistant.</p>
</div>

[![Latest release](https://img.shields.io/github/v/release/thomasgregg/kodak-photo-printer)](https://github.com/thomasgregg/kodak-photo-printer/releases/latest)
[![Marketplace validation](https://github.com/thomasgregg/kodak-photo-printer/actions/workflows/validate.yml/badge.svg)](https://github.com/thomasgregg/kodak-photo-printer/actions/workflows/validate.yml)
[![Release downloads](https://img.shields.io/github/downloads/thomasgregg/kodak-photo-printer/total)](https://thomasgregg.github.io/hacs-downloads/?project=kodak-photo-printer#top)
[![License MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Monitor a **Kodak Dock Plus PD460** through a local Bluetooth adapter or an active ESPHome Bluetooth proxy. See how many prints succeeded, catch a reported paper or ribbon fault, and compare the time spent transferring a photo with the time the printer spent producing it. Monitoring runs locally. The Kodak app handles photo selection and printing.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=thomasgregg&repository=kodak-photo-printer&category=integration)

**Marketplace status:** Installation by direct link is available now. Inclusion in the searchable public catalog is **awaiting approval**. [Follow the catalog submission](https://github.com/hacs/default/pull/15769).

## What you see on the device page

| Question | Where to look | When it updates |
|---|---|---|
| Is the printer idle, busy, or reporting a problem? | **Operating state**, **Fault detected**, **Last printer reading** | On a successful status read |
| What did the printer report? | **Fault change** event, including the previous and current fault codes | When successive observations show a change |
| How much has it printed? | **Total prints**, **Successful prints**, **Failed prints**, **Bluetooth prints**, **USB prints** | On a successful statistics read |
| How long did the last photo take? | **Last image transfer duration**, **Last mechanical print duration**, **Last image size**, **Last print source** | When the latest job record can be decoded |
| Did any prints finish while the phone was connected? | **Print activity** event with successful and failed counts | When the next statistics read reveals a counter increase |

The default device page has **11 sensors, one fault indicator and two events**. Enable optional entities for individual color-pass timings, pickup retries, service counters, or raw hardware readings. The [entity reference](docs/entities.md) covers all 81 entities, their defaults, and what each value means.

### What happens while the Kodak app is printing?

On the tested PD460, the phone and Home Assistant share a single Bluetooth connection. While the app holds it, HA can miss the entire print, including any temporary fault. Docking the phone still required Bluetooth in testing. Once the printer advertises again, HA reconnects and reads the counters and job history. Several completed prints can arrive as one activity event.

For example, one recorded print increased **Successful prints** and **Bluetooth prints** by one. Its job record reported **972,047 bytes**, **63 seconds** of image transfer and **75 seconds** of mechanical printing. Those are two separate printer measurements. Time spent selecting or preparing a photo in the app is outside their scope. [See the captured packet and how to read it](docs/protocol.md#worked-example).

## Install and connect

**Requirements:** Kodak Dock Plus PD460, Home Assistant with Bluetooth configured, and either a supported local adapter or a proxy capable of **active Bluetooth connections**. Firmware **26.26** and Home Assistant Core **2026.12.0** were tested together. The release declares Core **2026.9.4** as its minimum. Other Kodak models have not been validated.

1. Open the **Marketplace** button above, select your Home Assistant instance and download **Kodak Photo Printer**. If your instance has no Marketplace, use the manual instructions below.
2. **Restart Home Assistant Core** to load the custom integration.
3. Power on the printer, place it within reach of the adapter or proxy, and disconnect the Kodak app for the initial setup.
4. Open **Settings → Devices & services** and confirm the discovered printer. Alternatively, select **Add integration → Kodak Photo Printer** and choose its advertised name. Both paths verify the model over Bluetooth.
5. Open the new device. A recent **Last printer reading**, plus **Idle** or **Busy** under **Operating state**, confirms a successful status read.

<details>
<summary><strong>Manual installation from a GitHub release</strong></summary>

Download <code>kodak_photo_printer.zip</code> from the <a href="https://github.com/thomasgregg/kodak-photo-printer/releases/latest">latest release</a>. Extract its contents into <code>custom_components/kodak_photo_printer/</code> inside your Home Assistant configuration directory. Check that <code>manifest.json</code> sits directly inside that folder. Continue at step 2 above. To update a manual installation, replace the integration files with the new release and restart Core.

</details>

## Polling and availability

Open **Settings → Devices & services → Kodak Photo Printer → Configure** to set the polling interval. The default is **5 minutes**, adjustable from **1 to 60** in whole minutes. Short intervals create more opportunities to read the printer and more occasions when the app may find the Bluetooth connection occupied.

The integration checks the advertisement cache every 15 seconds. When the printer reappears it schedules an early read. Each read uses a brief connection shared by all entities. A failed connection starts a retry delay of at least one minute.

| What you notice | What it means |
|---|---|
| Counters appear immediately after restarting HA, but operating state and fault detection show **Unavailable** | HA restored the last confirmed counters from disk. Live indicators wait for a fresh status read. |
| **Print pass** or **Current copy** has no value while the printer is idle | Those fields apply during a busy operation. A short job can also fall between polls. |
| Counters changed but last-job details are missing | The statistics header was readable, but the latest job slot could not be identified reliably. |
| The app cannot connect, or HA stops updating | Allow the other client to disconnect. Check printer power, proxy range and active-connection support. An advertisement gap alone cannot identify its cause. |

## Documentation and support

- [Home Assistant entity reference](docs/entities.md) — defaults, units, events, device information and diagnostics.
- [PD460 Bluetooth protocol](docs/protocol.md) — GATT characteristics, byte offsets, fault codes, all 29 counters, job history and a worked example.
- [Report an issue](https://github.com/thomasgregg/kodak-photo-printer/issues) — include the printer model, firmware, HA version, adapter or proxy type, and whether the app was connected. Download diagnostics from the integration entry’s menu and review before sharing.
- [Test suite](tests) · [Integration review for v0.1.3](AUDIT.md) · [Release history](https://github.com/thomasgregg/kodak-photo-printer/releases) · [MIT license](LICENSE).

To remove the integration, delete its entry under **Settings → Devices & services**. This removes its saved printer snapshot. Uninstall the downloaded component separately if you also want to remove its files.

Independent community integration for Kodak hardware.
