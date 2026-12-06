# Kodak Dock Plus PD460 Bluetooth protocol

[Project overview](../README.md) · [Home Assistant entity reference](entities.md)

This reference describes the **read path implemented by this integration**. It combines the Android parser’s field layout with observations from a PD460 running firmware 26.26. The [decoder](../custom_components/kodak_photo_printer/protocol.py), [transport checks](../custom_components/kodak_photo_printer/connection.py), and [packet fixtures](../tests/packets.json) are the reproducible references. Fields marked raw retain their wire values; units and flag meanings require independent confirmation.

## Discovery and GATT reads

HA looks for a connectable Bluetooth Low Energy advertisement with a local name matching `Kodak Instant-*`. Confirmation connects to the advertised address, verifies the service, reads status and checks the identity model. A matching name alone does not establish compatibility.

| Purpose | GATT UUID | What the integration requests |
|---|---|---|
| Printer service | `9877e0cb-a4d5-4860-a50b-ac10d83b6967` | Must exist before reading characteristics |
| Status | `9877e0cd-a4d5-4860-a50b-ac10d83b6967` | Every active read. Transport requires 16 bytes and model code 6 |
| Identity | `9877e0ce-a4d5-4860-a50b-ac10d83b6967` | Setup, missing cached identity, or firmware change. Requires at least 343 bytes and OEM model PD460 |
| Statistics and job history | `9877e0cf-a4d5-4860-a50b-ac10d83b6967` | During polling after status. At least 65 bytes for counters; exactly 385 for the supported ring layouts |

One poll shares a single GATT session. Connection establishment has a 12-second timeout and one attempt per session. Individual characteristic reads have a five-second timeout; disconnect has a four-second bound. HA issues reads only. All offsets below are **zero-based** and ranges include both ends. Multibyte values use the byte order given for that field.

## Monitoring during an app connection

There are two distinct observations in this protocol. A connectable advertisement lets a receiver discover the printer. Reading operation, pass and fault requires a successful read of the **status characteristic**. The proxy performs that read as its own Bluetooth client; it has no access to the Kodak app’s session. The tested printer offered no usable concurrent status read or status broadcast while the app held the connection. These findings describe the PD460 on firmware 26.26. They do not establish whether the restriction comes from the radio hardware or the printer firmware.

The undocked baseline returned status, statistics and identity. With the phone docked and connected in the app, a separate Mac scan timed out at discovery. During the longer docked-print capture, the monitor logged **133 scan timeouts**. All **15 successful status samples** later in the capture reported operation 0 (idle). A print completed, but the monitor saw no busy sample or color pass. Docking with Bluetooth disabled also left the app disconnected in this test.

After reconnection, the **status** characteristic describes the printer at read time. The **statistics** characteristic can reveal that a job completed during the gap. If a paper jam occurred and cleared entirely during that gap, a later idle, fault-free status cannot establish when it happened or that it happened at all. The job ring and cumulative counters do not provide a timestamped history of live fault transitions.

## Status packet

| Byte(s) | Field | Interpretation |
|---|---|---|
| 0 | Model code | 6 on the supported PD460 |
| 1 | Operation | 0 = idle, 1 = busy. Other values yield an unknown operating state |
| 2 | Stage | During operation 1 only: 0 yellow, 1 magenta, 2 cyan, 3 protective coat. Other stages have no mapped pass |
| 3 | Fault code | See below. Any nonzero value sets the HA problem indicator |
| 4–5 | Power | Firmware ≥26.11: byte 4 raw flags, byte 5 raw value. Older layout: unsigned big-endian 16-bit value, no separate flags |
| 6–7 | Temperature | Unsigned big-endian raw value. Physical unit unverified |
| 8, 9 | Printer firmware | Major and minor bytes, displayed as major.minor |
| 10, 11 | Copy index, job total | During busy operation, HA displays byte 10 + 1 as the current copy and byte 11 as the total |
| 12, 13, 14 | Model variant, camera ESP version, media code | Raw identifiers in that order. Media code has no verified mapping to remaining paper |
| 15 | Unmapped | Ignored |

### Fault codes

| Decimal | Decoded value | Meaning |
|---:|---|---|
| 0 | `none` | No fault reported in this reading |
| 1 | `ribbon_empty` | Ribbon empty |
| 2 | `paper_empty` | Paper empty |
| 3 | `paper_jam` | Paper jam |
| 4 | `mode_pos_error` | Mode-position error; the specific mechanical cause is unverified |
| 5 | `no_cartridge` | Cartridge absent |
| 6 | `battery_low` | Low-battery fault code |
| 9 | `paper_not_clear` | Paper path did not clear |
| 10 | `temp_wait` | Temperature wait |
| Other | `unknown` | Unmapped code. Fault change events preserve its numeric value |

These are decoder mappings. Physical faults have not all been induced on the test printer. The protocol exposes an empty-paper condition; the integration has no verified remaining-sheet count.

## Identity record

Text fields stop at the first NUL byte, use UTF-8 with replacement for invalid bytes, and are trimmed. Manufacturer is set to Kodak in HA. The device page uses the reported device name, OEM model and serial number; the firmware version comes from status.

| Bytes | Field | Encoding or use |
|---|---|---|
| 0–31 | Serial number | Text, device registry |
| 32–63 | Manufacturing field (`mfd`) | Text retained verbatim; no date parsing |
| 64–87 | Device name | Text |
| 88–93 | MAC | Six bytes rendered in wire order with colon separators |
| 94 | Hardware subtype | Unsigned byte |
| 95–98 | Paper feed adjustment | Signed 32-bit big-endian |
| 99, 100 | Stepper motor mode, printhead type | One raw byte each |
| 101–102 | Printhead resistance | Unsigned 16-bit little-endian, unit unverified |
| 103–118 | Bluetooth name prefix | Text |
| 119–182 | OEM name | Text |
| 183–198 | OEM model | Text used for the PD460 compatibility check |
| 199–214 | OEM bundle seed | Text |
| 215–278 | OEM bundle ID | Text |
| 279–342 | OEM protocol | Text |

## Statistics and job history

Bytes **0–57** hold 29 unsigned, little-endian, 16-bit counters. Counter number *i* begins at offset *2i*, starting at zero. The [counter table](entities.md#printer-counters) lists every register in wire order with its exact byte range and the HA entity it feeds. Bytes **58–63** have no assigned field in the decoder. A short packet that meets the 65-byte minimum can still supply all counters.

### Resolving the ten-slot ring

| Candidate layout | Next-free-slot byte | Ten consecutive 32-byte records |
|---|---:|---|
| Android parser layout | 64 | Bytes 65–384 |
| Observed PD460 layout, inferred from captures | 384 | Bytes 64–383 |

For a 385-byte packet, exactly one candidate index must lie in **0–9**. If both candidates look valid, or neither does, HA accepts the counters and leaves the layout unresolved. For a resolved layout, the most recent slot is `(next_free_slot - 1) % 10`. An all-zero record is empty. The printer can overwrite older jobs after ten entries.

A failed statistics read retains the previous statistics and job. An unresolved history layout retains the previous job only when the observed print, success and failure counters match the previous snapshot. If those counts change, HA clears the unverifiable job details. A resolved but empty latest slot also yields no last job.

### One job record

| Byte(s) in slot | Encoding | Meaning |
|---|---|---|
| 0–2 | Unsigned 24-bit little-endian | JPEG payload size in bytes |
| 3 | Packed flags | Bits 7–6: print source (1 = Bluetooth, others unrecognized). Bits 5–4: ribbon type. Bits 3–0: raw job result |
| 4, 5 | Byte each | Battery and temperature at job start, both raw |
| 6, 7 | Byte each | RS and PS readings at job start, both raw; physical scales unverified |
| 8, 9 | Byte each, seconds | Image transfer and preheat |
| 10, 11 | Byte each, seconds | Initial yellow-ribbon search and paper pickup |
| 12–15 | Four bytes, seconds per byte | Yellow, magenta, cyan and protective-coat pass durations |
| 16–18 | Three bytes, seconds per byte | Paper returns 1–3 |
| 19–21 | Three bytes, seconds per byte | Ribbon searches 1–3 |
| 22–24 | Three bytes, seconds per byte | Adjustments 1–3 |
| 25, 26 | Byte each, seconds | Paper ejection and mechanical print duration |
| 27, 28, 29 | Byte each | Printer firmware major, printer firmware minor, camera firmware version captured with the job |
| 30–31 | Unmapped | Ignored |

The decoded job record contains no wall-clock timestamp. The observation time belongs to HA. Transfer and mechanical durations describe printer-reported phases; individual phase durations need not add up to elapsed time in the phone app.

## Worked example

The status fixture is `06 00 07 00 80 64 00 23 1A 1A 01 01 00 00 00 00`. Byte 1 is zero, so HA reports **Idle** and leaves print pass unset even though byte 2 contains 7. Byte 3 is zero, so **Fault detected** is off. The firmware bytes `1A 1A` give **26.26**. The raw power value is 100; it is exposed without a percent unit.

Across the paired statistics fixtures, successful prints and Bluetooth prints each increase by one. The new next-free index is 4, so the latest job occupies slot 3. That slot contains a **972,047-byte** image, a **63-second** transfer and a **75-second** mechanical print. HA can recover those facts on reconnection even when it missed every live pass. [Inspect the fixtures](../tests/packets.json) · [Inspect the assertions](../tests/test_protocol.py).

## Reproduce the decoder checks

From the repository root, run `python -m unittest discover -s tests -p test_protocol.py` to exercise the packet fixtures without printer hardware. To run all integration, entity and flow tests, use a Python environment containing Home Assistant Core and its Bluetooth integration requirements, then run `python -m unittest discover -s tests`.
