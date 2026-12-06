from datetime import datetime
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory

from .catalog import FIELDS
from .entity import KodakEntity


PARALLEL_UPDATES = 0  # Reads are serialized by the shared coordinator.


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(KodakSensor(entry.runtime_data, field) for field in FIELDS)


class KodakSensor(KodakEntity, SensorEntity):
    def __init__(self, coordinator, field):
        super().__init__(coordinator, field.id)
        self.field = field
        self._attr_entity_registry_enabled_default = field.enabled
        if field.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if field.kind:
            self._attr_device_class = SensorDeviceClass(field.kind)
        self._attr_native_unit_of_measurement = field.unit
        if field.kind == "duration":
            self._attr_suggested_display_precision = 0
        if field.options:
            self._attr_options = list(field.options)
        if field.group == "counters":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def available(self):
        if self.field.group == "status":
            return self.coordinator.fresh
        if self.field.key == "rssi":
            return self.coordinator.visible
        return True

    @property
    def native_value(self):
        c, f = self.coordinator, self.field
        s = c.snapshot
        if f.group == "monitor":
            if f.key == "last_read":
                return datetime.fromisoformat(s["last_read"]) if s.get("last_read") else None
            return getattr(c, f.key)
        if f.group == "counters":
            return s.get("statistics", {}).get("counters", {}).get(f.key)
        section = s.get(f.group) or {}
        value = section.get(f.key)
        if f.key == "operation":
            return {0: "idle", 1: "busy"}.get(value)
        if f.key == "job_copy_total" and section.get("operation") != 1:
            return None
        if f.key == "print_source" and value is not None:
            return "bluetooth" if value == 1 else "unrecognized"
        if value is not None and f.index is not None:
            return value[f.index]
        return value
