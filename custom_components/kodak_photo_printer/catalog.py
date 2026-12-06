"""Sensor catalog shared with translation validation."""
from dataclasses import dataclass

from .protocol import COUNTERS, PASSES


@dataclass(frozen=True)
class Field:
    group: str
    key: str
    title: str
    unit: str | None = None
    kind: str | None = None
    enabled: bool = False
    options: tuple = ()
    index: int | None = None

    @property
    def diagnostic(self):
        if self.group == "monitor":
            return self.key != "last_read"
        if self.group == "status":
            return self.key not in {"operation", "print_pass", "current_copy", "job_copy_total"}
        if self.group == "counters":
            return self.key not in USAGE_COUNTERS
        if self.group == "job":
            return self.key not in {"print_source", "jpg_size"} and self.kind != "duration"
        return True

    @property
    def id(self):
        suffix = "" if self.index is None else f"_{self.index + 1}"
        return f"{self.group}_{self.key}{suffix}"


USAGE_COUNTERS = {"prints", "success", "fail", "bluetooth_prints", "usb_prints", "camera_prints"}
COUNTER_NAMES = {
    "power_on": "Power cycles", "prints": "Total prints", "pickups": "Paper pickups",
    "success": "Successful prints", "fail": "Failed prints", "bluetooth_prints": "Bluetooth prints",
    "usb_prints": "USB prints", "camera_prints": "Camera prints", "battery_low": "Low-battery occurrences",
    "pickup_fail": "Paper pickup failures", "pickup_retry": "Paper pickup retries",
    "yellow_retry": "Yellow pass retries", "paper_sensor_on": "Paper sensor activations (counter)",
    "disconnect_preheating": "Disconnections during preheating",
    "cartridge_removed_after_pickup": "Cartridge removals after pickup",
    "power_off_button": "Power-button shutdowns", "power_off_auto": "Automatic shutdowns",
    "firmware_updates": "Printer firmware updates", "firmware_update_fail": "Printer firmware update failures",
    "camera_updates": "Camera firmware updates", "camera_update_fail": "Camera firmware update failures",
}
for code, label in (("yellow", "Yellow"), ("magenta", "Magenta"), ("cyan", "Cyan"), ("overcoat", "Protective coat")):
    COUNTER_NAMES[code + "_search"] = label + " ribbon searches"
    COUNTER_NAMES[code + "_fail"] = label + " pass failures"

FIELDS = [
    Field("status", "operation", "Operating state", kind="enum", enabled=True, options=("idle", "busy")),
    Field("status", "print_pass", "Print pass", kind="enum", options=tuple(PASSES.values())),
    Field("job", "print_source", "Last print source", kind="enum", enabled=True,
          options=("bluetooth", "unrecognized")),
    Field("monitor", "last_read", "Last printer reading", kind="timestamp", enabled=True),
    Field("monitor", "last_advertisement", "Last advertisement", kind="timestamp"),
    Field("monitor", "rssi", "Bluetooth signal strength", "dBm", "signal_strength"),
]
for key, title in {
    "temperature_raw": "Printer temperature (raw)", "power_value_raw": "Power value (raw)",
    "power_flag_raw": "Power flags (raw)", "current_copy": "Current copy",
    "job_copy_total": "Copies in job", "media_code_raw": "Media code",
    "model_code": "Model code", "model_variant_raw": "Model variant",
    "camera_esp_version_raw": "Camera ESP version"
}.items():
    FIELDS.append(Field("status", key, title))

for key in COUNTERS:
    FIELDS.append(Field("counters", key, COUNTER_NAMES[key],
                        enabled=key in {"prints", "success", "fail", "bluetooth_prints", "usb_prints"}))

for key in ("paper_adjust", "tph_resistance", "engine_mode_stepper", "engine_tph_type", "subtype"):
    FIELDS.append(Field("info", key, {"paper_adjust": "Paper feed adjustment", "tph_resistance": "Printhead resistance", "engine_mode_stepper": "Stepper motor mode", "engine_tph_type": "Printhead type", "subtype": "Hardware subtype"}[key] + " (raw)"))

for key in ("jpg_size", "ribbon_type", "status", "start_battery", "start_temperature", "start_rs",
            "start_ps", "transfer_time", "preheat_time", "yellow_search_time", "pickup_time",
            "eject_time", "print_time", "fw_major", "fw_minor", "camera_version"):
    duration = key.endswith("_time")
    title = {
        "jpg_size": "Last image size", "start_battery": "Last job start battery (raw)",
        "start_temperature": "Last job start temperature (raw)", "start_rs": "Last job RS reading (raw)",
        "start_ps": "Last job PS reading (raw)", "status": "Last job result code", "ribbon_type": "Last ribbon type code",
        "transfer_time": "Last image transfer duration", "print_time": "Last mechanical print duration",
        "preheat_time": "Last preheating duration", "yellow_search_time": "Last yellow ribbon search duration",
        "pickup_time": "Last paper pickup duration", "eject_time": "Last paper ejection duration",
        "fw_major": "Last job firmware major version", "fw_minor": "Last job firmware minor version",
        "camera_version": "Last job camera firmware version",
    }[key]
    FIELDS.append(Field("job", key, title, "s" if duration else "B" if key == "jpg_size" else None,
                        "duration" if duration else "data_size" if key == "jpg_size" else None,
                        enabled=key in ("transfer_time", "print_time", "jpg_size")))
for key, count in (("component_print_time", 4), ("component_back_time", 3),
                   ("ribbon_search_time", 3), ("adjust_time", 3)):
    for i in range(count):
        FIELDS.append(Field("job", key, {"component_print_time": f"Last {tuple(PASSES.values())[i].replace('_', ' ')} pass duration", "component_back_time": f"Last paper return {i + 1} duration", "ribbon_search_time": f"Last ribbon search {i + 1} duration", "adjust_time": f"Last adjustment {i + 1} duration"}[key], "s", "duration", index=i))
