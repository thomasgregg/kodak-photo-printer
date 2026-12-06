# PD460 integration review · v0.1.3

Reviewed the manifest, discovery and options flows, Bluetooth transport, coordinator and storage, packet decoders, entity platforms, translations, diagnostics, unload/removal, and end-user documentation. The references below are the Home Assistant developer rules used for the review. The integration is a local custom component and has no official quality-scale rating.

| Area | Finding or verified behavior |
|---|---|
| Options UI | A bounded integer schema produced a slider. The native number selector now uses box mode, a visible minute unit and step 1. Server-side validation accepts whole minutes from 1 through 60. Fractional inputs previously lost their fractional part during integer coercion. |
| Discovery and setup | Advertising names identify candidates only. On confirmation, a bounded session validates the service, status layout and reported PD460 model. An unavailable device offers a retry. Unsupported models abort. Duplicate entries use the printer's Bluetooth address. |
| Existing entries | Options take effect on the next scheduling check. Device and entity identities are unchanged. Reloading an existing entry restores its historical snapshot and starts live state as unavailable until read. This lets users access the last print while the phone owns Bluetooth. |
| Bluetooth scheduling | All platforms share one coordinator. Advertisements gate active reads. A device disappearing between discovery and connection now triggers the retry path. Brief reappearance respects an outstanding failure cooldown. Connections are released after a successful read, error, or cancellation. |
| Partial reads | A statistics failure leaves a fresh status usable. An ambiguous history layout can still supply counters. Previous job details survive when counts match. A changed count invalidates unverifiable job details. |
| Events and edge cases | First sync establishes a baseline. Duplicate observations, resets and wrap to zero cannot produce a spurious burst of completed prints. A gap can yield a batch with successful and failed deltas. Fault events compare fresh observations. |
| Device page | Ordinary sensors and two events stay visible. Diagnostic measurements are opt-in. The binary fault entity remains disabled by default. Names and fault labels come from translation keys; whole-second durations request zero decimals. |
| Diagnostics and persistence | The integration redacts local printer identifiers from its diagnostic data. Per-entry storage keeps counters, history and observation times across restarts. Removing the entry removes that snapshot. |
| Tests | The suite exercises real Home Assistant selector, flow and entity classes, mocked Bluetooth boundaries, and captured PD460 packets. The local HA API baseline was 2026.9.4. The installation host runs 2026.12.0. |
| Remaining limitations | History-layout detection is conservative and can intentionally leave details unknown. Firmware 26.26 is the hardware baseline. No physical paper jam, device replacement, adapter failure or ten-job rollover was induced in the user's home. |
| Distribution gaps | The manifest's web help link still goes to Kodak's product page. Integration-specific setup and troubleshooting are in README.md. Official brand registration, public ownership/CI and strict whole-project typing have not been verified. Credential reauthentication, HTTP session injection and printer-control actions do not apply to this read-only BLE design. |

## References

- [Home Assistant integration quality rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/)
- [Bluetooth integration development](https://developers.home-assistant.io/docs/bluetooth/)
- [Native number selector](https://www.home-assistant.io/docs/blueprint/selectors/#number-selector)
- [Config-flow test coverage](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/config-flow-test-coverage/)
- [Entity availability](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-unavailable/)
