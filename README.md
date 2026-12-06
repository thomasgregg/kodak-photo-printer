<div align="center">
  <img src="custom_components/kodak_photo_printer/brand/icon@2x.png" width="104" height="104" alt="Blue Kodak photo printer dock with a phone and an emerging print">
  <h1>Kodak Photo Printer for Home Assistant</h1>
  <p>Local Bluetooth monitoring for the Kodak Dock Plus PD460.</p>
</div>

[![Latest release](https://img.shields.io/github/v/release/thomasgregg/kodak-photo-printer)](https://github.com/thomasgregg/kodak-photo-printer/releases/latest)
[![Marketplace validation](https://github.com/thomasgregg/kodak-photo-printer/actions/workflows/validate.yml/badge.svg)](https://github.com/thomasgregg/kodak-photo-printer/actions/workflows/validate.yml)
[![Release downloads](https://img.shields.io/github/downloads/thomasgregg/kodak-photo-printer/total)](https://thomasgregg.github.io/hacs-downloads/?project=kodak-photo-printer#top)
[![License MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

I built this Home Assistant integration to monitor the **Kodak Dock Plus PD460** through a local Bluetooth adapter or an active ESPHome Bluetooth proxy. See how many prints succeeded, catch a reported paper or ribbon fault, and compare the time spent transferring a photo with the time the printer spent producing it. Monitoring runs locally. The Kodak app handles photo selection and printing.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=thomasgregg&repository=kodak-photo-printer&category=integration)

**Marketplace status:** Installation by direct link is available now. Inclusion in the searchable public catalog is **awaiting approval**. [Follow the catalog submission](https://github.com/hacs/default/pull/15769).

## What you see on the device page

![Home Assistant Sensors and Activity panels for a Kodak PD460 showing Idle, four successful prints, and zero failed prints](docs/images/device-page.png)

| Question | Where to look | When it updates |
|---|---|---|
| Is the printer idle, busy, or reporting a problem? | **Operating state**, **Fault detected**, **Last printer reading** | On a successful status read |
| What did the printer report? | **Fault change** event, including the previous and current fault codes | When successive observations show a change |
| How much has it printed? | **Total prints**, **Successful prints**, **Failed prints**, **Bluetooth prints**, **USB prints** | On a successful statistics read |
| How long did the last photo take? | **Last image transfer duration**, **Last mechanical print duration**, **Last image size**, **Last print source** | When the latest job record can be decoded |
| Did any prints finish while the phone was connected? | **Print activity** event with successful and failed counts | When the next statistics read reveals a counter increase |

The default device page has **11 sensors, one fault indicator and two events**. Enable optional entities for individual color-pass timings, pickup retries, service counters, or raw hardware readings. The [entity reference](docs/entities.md) covers all 81 entities, their defaults, and what each value means.

### What happens while the Kodak app is connected?

**The connection matters even before you press Print.** On the tested PD460 (firmware 26.26), a second Bluetooth client could not read the printer while the Kodak app held the connection. The printer exposes its status through a Bluetooth service that HA must connect to and read. Its discovery advertisements supplied no usable operating state, print progress or fault code in our tests. A Mac adapter and an ESPHome proxy both need their own connection to get those values. Polling faster cannot free the phone’s connection.

| When | What Home Assistant can tell you |
|---|---|
| Phone connected, printer apparently idle | **Last printer reading** shows when HA last heard from the printer. **Operating state** and **Fault detected** may briefly show the previous sample, then become **Unavailable** when freshness expires. HA cannot tell from silence alone whether the phone is connected, the printer is off, or it is out of range. |
| Phone printing | The last confirmed counters and job details remain visible. HA can miss the start, every color pass, the current copy, and a paper or ribbon fault that clears before the next read. |
| Phone releases the connection | Once the printer advertises again and a read succeeds, live status returns. HA compares counters and can report several successes or failures in one **Print activity** event. Its timestamp is when HA observed the increase. The newest readable job record supplies timings; the sequence of missed live states cannot be reconstructed. |

Docking the phone did not provide a second monitoring path. In the docked test the app required Bluetooth to connect, and the monitor missed the live passes of a completed print. [Bluetooth test observations and protocol details](docs/protocol.md#monitoring-during-an-app-connection).

For example, one recorded print increased **Successful prints** and **Bluetooth prints** by one. Its job record reported **972,047 bytes**, **63 seconds** of image transfer and **75 seconds** of mechanical printing. Those are two separate printer measurements. Time spent selecting or preparing a photo in the app is outside their scope. [See the captured packet and how to read it](docs/protocol.md#worked-example).

## Install and connect

**Requirements:** Kodak Dock Plus PD460, Home Assistant with Bluetooth configured, and either a supported local adapter or a proxy capable of **active Bluetooth connections**. Firmware **26.26** and Home Assistant Core **2026.12.0** were tested together. The release declares Core **2026.9.4** as its minimum. Other Kodak models have not been validated.

1. Open the **Marketplace** button above, select your Home Assistant instance and download **Kodak Photo Printer**. If your instance has no Marketplace, use the manual instructions below.
2. **Restart Home Assistant Core** to load the custom integration.
3. Power on the printer, place it within reach of the adapter or proxy, and disconnect the Kodak app for the initial setup.
4. Open **Settings → Devices & services**. When HA receives a connectable advertisement named `Kodak Instant-…`, it offers the printer under **Discovered**. Select **Configure** and confirm. HA connects briefly, reads status and identity, and checks for model **PD460** before creating the device. Alternatively, choose **Add integration → Kodak Photo Printer** and select a printer HA has already seen. You do not need to enter its MAC address or pair it in the host operating system.
5. Open the new device. A recent **Last printer reading**, plus **Idle** or **Busy** under **Operating state**, confirms a successful status read.

<details>
<summary><strong>Manual installation from a GitHub release</strong></summary>

Download <code>kodak_photo_printer.zip</code> from the <a href="https://github.com/thomasgregg/kodak-photo-printer/releases/latest">latest release</a>. Extract its contents into <code>custom_components/kodak_photo_printer/</code> inside your Home Assistant configuration directory. Check that <code>manifest.json</code> sits directly inside that folder. Continue at step 2 above. To update a manual installation, replace the integration files with the new release and restart Core.

</details>

## Using an ESPHome Bluetooth proxy

The PD460 was monitored successfully through an active ESPHome proxy. Place a Bluetooth-capable ESP32 within range of the printer and connect it to your network over Wi-Fi or Ethernet. Home Assistant can run in another room or on a server without a Bluetooth adapter. The ESP32 hears the printer’s advertisements and opens a brief Bluetooth connection when HA requests a reading. The printer itself needs no network configuration.

**Already using an ESPHome proxy?** If the node is online in HA’s **ESPHome** integration and supports active Bluetooth connections, power on the printer, disconnect the Kodak app, and follow the discovery step above. HA chooses an available connection source automatically. There is no printer address, proxy address, or Kodak component to add to the ESPHome YAML.

For an existing BLE-capable ESP32 node, these are the relevant ESPHome settings. Merge them with the node’s existing board and network configuration. Keep any existing native API encryption settings under its single `api:` block.

```yaml
api:

esp32_ble_tracker:

bluetooth_proxy:
  active: true
```

| Requirement | How to check it |
|---|---|
| Network connection to HA | Add the node under **Settings → Devices & services → ESPHome** and confirm it is online. If you changed the YAML, install the updated firmware on the node. |
| Active GATT connections | Set `bluetooth_proxy.active` to `true`. This is the current ESP32 default. Tracker **active scanning** is a separate setting that requests extra advertisement data. Keep the default scan settings for initial discovery. |
| A free connection slot | One slot must be free during setup and each poll. ESPHome’s ESP32 default is three. The printer releases its slot after each read, so it does not need a dedicated proxy. |
| Printer within Bluetooth range and available | Open the [Bluetooth Advertisement Monitor](https://my.home-assistant.io/redirect/bluetooth_advertisement_monitor/) and look for `Kodak Instant-…`. If it is missing, check proxy placement, printer power and the phone connection. If it appears but setup fails, check active connections and free slots. |

**Verify the whole path:** Confirm discovery, open the printer device and check that **Last printer reading** advances and **Operating state** has a value. Seeing an advertisement proves reception; a fresh printer reading also confirms a successful connection. The phone can still occupy the printer’s connection even when the ESP32 has free slots.

[ESPHome Bluetooth proxy configuration](https://esphome.io/components/bluetooth_proxy/) · [Home Assistant ESPHome setup](https://www.home-assistant.io/integrations/esphome/)

## Polling and availability

Open **Settings → Devices & services → Kodak Photo Printer → Configure** to set the polling interval. The default is **5 minutes**, adjustable from **1 to 60** in whole minutes. Short intervals create more opportunities to read the printer and more occasions when the app may find the Bluetooth connection occupied.

The integration checks the advertisement cache every 15 seconds. When the printer reappears it schedules an early read. Each read uses a brief connection shared by all entities. A failed connection starts a retry delay of at least one minute.

| What you notice | What it means |
|---|---|
| **Print pass** or **Current copy** has no value while the printer is idle | Those fields apply during a busy operation. A short job can also fall between polls. |
| Counters changed but last-job details are missing | The statistics header was readable, but the latest job slot could not be identified reliably. |
| The app cannot connect, or HA stops updating | Allow the other client to disconnect. Check printer power, proxy range and active-connection support. An advertisement gap alone cannot identify its cause. |

### What returns after a restart?

**Print counters, last-job details, hardware diagnostics and Last printer reading** come back from the saved snapshot. **Operating state, Fault detected and the other live status fields** wait for the first successful Bluetooth status read. This matters when the Kodak app is connected: an earlier **Idle** or **OK** reading could already be out of date.

Signal strength and last advertisement come from Bluetooth advertisements. The two event entities can show their previous event timestamp after restart. [See the restart behavior for every entity group](docs/entities.md#what-returns-after-a-restart).

## Documentation and support

- [Home Assistant entity reference](docs/entities.md) — defaults, units, events, device information and diagnostics.
- [PD460 Bluetooth protocol](docs/protocol.md) — GATT characteristics, byte offsets, fault codes, all 29 counters, job history and a worked example.
- [Report an issue](https://github.com/thomasgregg/kodak-photo-printer/issues) — include the printer model, firmware, HA version, adapter or proxy type, and whether the app was connected. Download diagnostics from the integration entry’s menu and review before sharing.
- [Test suite](tests) · [Integration review for v0.1.3](AUDIT.md) · [Release history](https://github.com/thomasgregg/kodak-photo-printer/releases) · [MIT license](LICENSE).

To remove the integration, delete its entry under **Settings → Devices & services**. This removes its saved printer snapshot. Uninstall the downloaded component separately if you also want to remove its files.

Independent community integration for Kodak hardware.
