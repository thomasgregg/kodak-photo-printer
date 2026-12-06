from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from .entity import KodakEntity


PARALLEL_UPDATES = 0  # Reads are serialized by the shared coordinator.


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Problem(entry.runtime_data, "problem")])


class Problem(KodakEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def available(self):
        return self.coordinator.fresh

    @property
    def is_on(self):
        return bool(self.coordinator.snapshot.get("status", {}).get("error"))
