async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    snapshot = dict(c.snapshot)
    snapshot["info"] = {k: v for k, v in snapshot.get("info", {}).items()
                        if k not in {"serial_number", "mac", "device_name"}}
    return {"snapshot": snapshot, "fresh": c.fresh, "recent_advertisement": c.visible,
            "rssi": c.rssi, "receiver_type": "local" if c.receiver == "local" else "remote_or_unknown",
            "read_errors": c.errors}
