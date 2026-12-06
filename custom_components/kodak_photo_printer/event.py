from homeassistant.components.event import EventEntity
from homeassistant.core import callback
from .entity import KodakEntity


PARALLEL_UPDATES = 0  # Reads are serialized by the shared coordinator.


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PrintActivity(entry.runtime_data, "print_activity"), FaultChange(entry.runtime_data, "fault_change")])


class PrintActivity(KodakEntity, EventEntity):
    _attr_event_types = ["prints_detected"]

    async def async_added_to_hass(self):
        self.last_activity = self.coordinator.activity
        await super().async_added_to_hass()

    @callback
    def _handle_coordinator_update(self):
        activity = self.coordinator.activity
        if activity and activity != self.last_activity:
            self.last_activity = activity
            observed, success, failed = activity
            self._trigger_event("prints_detected", {"observed": observed, "successful": success, "failed": failed})
        super()._handle_coordinator_update()

class FaultChange(KodakEntity, EventEntity):
    _attr_event_types = ["fault_reported", "fault_cleared"]

    async def async_added_to_hass(self):
        self.previous_code = self.coordinator.snapshot.get("status", {}).get("error")
        await super().async_added_to_hass()

    @callback
    def _handle_coordinator_update(self):
        c = self.coordinator
        if c.fresh:
            status = c.snapshot["status"]
            code = status["error"]
            if self.previous_code is not None and code != self.previous_code:
                self._trigger_event("fault_reported" if code else "fault_cleared", {
                    "previous_code": self.previous_code, "fault_code": code,
                    "fault": status["printer_fault"], "observed": c.snapshot["last_read"]})
            self.previous_code = code
        super()._handle_coordinator_update()
