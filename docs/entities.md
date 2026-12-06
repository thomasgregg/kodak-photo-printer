# Home Assistant entity reference

[Project overview](../README.md) · [Bluetooth protocol](protocol.md)

The PD460 creates **78 sensors, one binary sensor and two event entities**. Fourteen are enabled by default. Names below are the English labels on the device page. HA generates entity IDs for your installation, so select your printer’s actual entity when building a dashboard or automation.

To enable an optional reading, open the printer under **Settings → Devices & services**, expand its disabled entities, select the entity and enable it in its settings. All entities use the same Bluetooth poll. Enabling another field adds no separate printer connection.

## What returns after a restart?

| Source after Home Assistant starts | Entities | What the displayed value means |
|---|---|---|
| Saved printer snapshot | All [printer counters](#printer-counters), [most recent job fields](#most-recent-job), [hardware diagnostics](#hardware-diagnostics), and **Last printer reading** | The last confirmed value appears as soon as the integration loads its snapshot, even with the printer off. Fields with no saved value remain unknown. **Last printer reading** dates the last successful status read; statistics may be older if their read failed. |
| First successful Bluetooth status read | **Fault detected** and every [live printer status sensor](#live-printer-status), including **Operating state**, **Print pass**, **Current copy**, and the raw power and temperature fields | These start unavailable. HA retains the previous status packet internally for comparison, but requires fresh data before showing current conditions. A pass or copy may still be unknown while idle. |
| Recent Bluetooth advertisement | **Last advertisement** and **Bluetooth signal strength** | These come from the Bluetooth advertisement cache during the current session. A printer connection is unnecessary. Until HA sees a recent advertisement, the timestamp is unknown and signal strength is unavailable. |
| Home Assistant event history | **Print activity** and **Fault change** | HA can restore the previous event’s timestamp, type and attributes. Restarting alone does not generate an event. New activity requires a qualifying counter increase or fault transition observed on a later read. |

If the Kodak app holds the connection during startup, saved counters and job details remain readable. Seeing an advertisement alone cannot bring **Fault detected** or **Operating state** back online.

## Fault indicator and events

| Entity | Default | Meaning |
|---|---|---|
| Fault detected | On | Binary problem sensor. **OK** (off) is a fresh zero fault code. **Problem** (on) is any nonzero code. **Unavailable** means HA cannot confirm the live status. |
| Fault change | On | An observed transition to a nonzero code emits `fault_reported`, including a change between two different faults. A transition to zero emits `fault_cleared`. Attributes include `previous_code`, `fault_code`, `fault` and `observed`. |
| Print activity | On | `prints_detected` carries integer deltas in `successful` and `failed`, plus HA’s `observed` timestamp. A single event can cover several jobs. |

Event entities show the last event time. The event type and payload appear in the attributes. First setup establishes a baseline. An unchanged fault does not generate repeated notifications. During a Bluetooth gap, a fault can appear and clear entirely between observations. A decreasing success, failure or total-print counter suppresses a print activity event for that comparison.

For a “prints finished” automation, use a state trigger on your **Print activity** entity. Ignore startup transitions from unknown/unavailable and check that the new event has type `prints_detected` and a positive `successful` attribute. The notification time is when HA learned about the prints.


## Bluetooth and observation times

Last printer reading persists across restarts. Advertisement time and signal strength are observed locally during this HA session. RSSI becomes unavailable when the advertisement expires.

| Entity | Default | Meaning |
|---|---|---|
| Last printer reading | On | Time HA last read printer status successfully. A statistics read can fail independently. |
| Last advertisement | Off | Time of the last connectable advertisement observed by the coordinator. Seeing an advertisement alone does not confirm a status read. |
| Bluetooth signal strength | Off | Signal strength of the most recent visible advertisement in dBm. Less negative usually means stronger reception. |

## Live printer status

These readings require a fresh status packet. After a Core restart they stay unavailable until the first successful read. An available printer can still return an unknown value for a field that does not apply.

| Entity | Default | Meaning |
|---|---|---|
| Operating state | On | Idle (0) or Busy (1). Other codes are unknown. Busy can include multiple print stages. |
| Print pass | Off | Yellow, magenta, cyan or protective coat during a recognized busy stage. |
| Printer temperature (raw) | Off | Current raw temperature register. No verified Celsius conversion. |
| Power value (raw) | Off | Current power reading, decoded according to firmware version. No verified percentage scale. |
| Power flags (raw) | Off | Power flag byte on firmware 26.11 or newer. Individual bits are unverified. |
| Current copy | Off | One-based copy index during a busy operation. |
| Copies in job | Off | Printer-reported number of copies in the active job. Unknown while idle. |
| Media code | Off | Media identifier. No verified paper-size or remaining-sheet mapping. |
| Model code | Off | Numeric identifier in the status header. The supported model reports 6. |
| Model variant | Off | Variant identifier in the status packet. |
| Camera ESP version | Off | Raw camera ESP version byte in the current status packet. |

## Printer counters

These printer-maintained totals survive a Home Assistant restart in the saved snapshot. HA uses the total-increasing state class. Each wire register is an unsigned 16-bit count and can reset or wrap. Byte ranges below refer to the statistics characteristic.

| Entity | Default | Statistics bytes | Meaning |
|---|---|---|---|
| Power cycles | Off | 0–1 | Power-on cycles recorded by the printer. |
| Total prints | On | 2–3 | Total prints recorded by the printer. Use Successful prints for completed successes. |
| Yellow ribbon searches | Off | 4–5 | Search operations for the yellow ribbon panel. |
| Paper pickups | Off | 6–7 | Paper-pickup operations. |
| Magenta ribbon searches | Off | 8–9 | Search operations for the magenta ribbon panel. |
| Cyan ribbon searches | Off | 10–11 | Search operations for the cyan ribbon panel. |
| Protective coat ribbon searches | Off | 12–13 | Search operations for the protective-coat ribbon panel. |
| Successful prints | On | 14–15 | Prints recorded as successful. |
| Failed prints | On | 16–17 | Prints recorded as failed. |
| Yellow pass failures | Off | 18–19 | Failures attributed to the yellow pass. |
| Magenta pass failures | Off | 20–21 | Failures attributed to the magenta pass. |
| Cyan pass failures | Off | 22–23 | Failures attributed to the cyan pass. |
| Protective coat pass failures | Off | 24–25 | Failures attributed to the protective-coat pass. |
| Paper pickup failures | Off | 26–27 | Failed attempts to pick up paper. |
| Paper pickup retries | Off | 28–29 | Retried paper pickups. |
| Yellow pass retries | Off | 30–31 | Retries associated with the yellow pass. |
| Paper sensor activations (counter) | Off | 32–33 | Activations of the paper sensor. This register counts transitions and cannot report sheets remaining. |
| Disconnections during preheating | Off | 34–35 | Disconnections recorded during preheating. |
| Cartridge removals after pickup | Off | 36–37 | Recorded cartridge removals after pickup. |
| Low-battery occurrences | Off | 38–39 | Recorded low-battery occurrences. |
| Power-button shutdowns | Off | 40–41 | Shutdowns attributed to the power button. |
| Automatic shutdowns | Off | 42–43 | Automatic shutdowns. |
| Printer firmware updates | Off | 44–45 | Printer firmware update operations. |
| Printer firmware update failures | Off | 46–47 | Failed printer firmware update operations. |
| Camera firmware updates | Off | 48–49 | Camera firmware update operations. |
| Camera firmware update failures | Off | 50–51 | Failed camera firmware updates. |
| Bluetooth prints | On | 52–53 | Prints attributed to Bluetooth by the printer. |
| Camera prints | Off | 54–55 | Prints attributed to the camera source by the printer. |
| USB prints | On | 56–57 | Prints attributed to USB by the printer. A docked phone can still print over Bluetooth. |

## Most recent job

These fields describe the latest identifiable history slot. Values persist while disconnected. Durations use seconds and image size uses bytes. A blank value can mean the slot is empty or the history layout was ambiguous after the counts changed.

| Entity | Default | Meaning |
|---|---|---|
| Last print source | On | Bluetooth for source code 1. Other codes display as Unrecognized. |
| Last image size | On | JPEG payload size in bytes recorded for the last job. |
| Last ribbon type code | Off | Two-bit ribbon type code. Consumable names are unverified. |
| Last job result code | Off | Four-bit job result code. The success and failure counters provide separate outcome totals. |
| Last job start battery (raw) | Off | Battery register at job start. No verified percentage scale. |
| Last job start temperature (raw) | Off | Temperature register at job start. No verified physical unit. |
| Last job RS reading (raw) | Off | RS reading at job start. Meaning and unit unverified. |
| Last job PS reading (raw) | Off | PS reading at job start. Meaning and unit unverified. |
| Last image transfer duration | On | Seconds attributed to transferring the image to the printer. |
| Last preheating duration | Off | Seconds attributed to preheating before the passes. |
| Last yellow ribbon search duration | Off | Seconds spent finding the initial yellow ribbon position. |
| Last paper pickup duration | Off | Seconds spent picking up the sheet. |
| Last paper ejection duration | Off | Seconds spent ejecting the finished sheet. |
| Last mechanical print duration | On | Printer-reported seconds of mechanical printing, separate from image transfer. |
| Last job firmware major version | Off | Major printer firmware byte saved with this job. |
| Last job firmware minor version | Off | Minor printer firmware byte saved with this job. |
| Last job camera firmware version | Off | Camera firmware byte saved with this job. |
| Last yellow pass duration | Off | Seconds spent printing the yellow pass. |
| Last magenta pass duration | Off | Seconds spent printing the magenta pass. |
| Last cyan pass duration | Off | Seconds spent printing the cyan pass. |
| Last protective coat pass duration | Off | Seconds spent printing the protective-coat pass. |
| Last paper return 1 duration | Off | Seconds spent returning the sheet at return 1. |
| Last paper return 2 duration | Off | Seconds spent returning the sheet at return 2. |
| Last paper return 3 duration | Off | Seconds spent returning the sheet at return 3. |
| Last ribbon search 1 duration | Off | Seconds spent on ribbon search 1 in the recorded sequence. |
| Last ribbon search 2 duration | Off | Seconds spent on ribbon search 2 in the recorded sequence. |
| Last ribbon search 3 duration | Off | Seconds spent on ribbon search 3 in the recorded sequence. |
| Last adjustment 1 duration | Off | Seconds spent on adjustment 1 in the recorded sequence. |
| Last adjustment 2 duration | Off | Seconds spent on adjustment 2 in the recorded sequence. |
| Last adjustment 3 duration | Off | Seconds spent on adjustment 3 in the recorded sequence. |

## Hardware diagnostics

Raw configuration values read from the identity characteristic. HA caches them and refreshes identity when the reported firmware changes.

| Entity | Default | Meaning |
|---|---|---|
| Paper feed adjustment (raw) | Off | Signed paper-feed calibration value. |
| Printhead resistance (raw) | Off | Printhead resistance register. Physical unit unverified. |
| Stepper motor mode (raw) | Off | Stepper motor mode code from identity. |
| Printhead type (raw) | Off | Thermal printhead type code from identity. |
| Hardware subtype (raw) | Off | Hardware subtype code from identity. |

## Device information and downloaded diagnostics

The device registry shows the reported device name, manufacturer (Kodak), OEM model, serial number and printer firmware version. These are device properties. HA uses the Bluetooth address to identify the printer across restarts.

From the integration entry’s menu choose **Download diagnostics** to inspect the last status and statistics packets, observation times, parsed counters, history layout, latest job, and cached identity fields. The download also includes freshness, whether a recent advertisement was seen, RSSI, receiver classification and recorded connection or statistics errors. The integration removes the serial number, MAC field and device name from its identity snapshot. Review the export before attaching it to a public issue.

The internal reachability value in a successfully decoded status packet describes that observation. Current availability comes from the coordinator’s freshness check. HA has no dedicated sensor that can distinguish “phone connected” from “out of range” or “printer powered off.”
