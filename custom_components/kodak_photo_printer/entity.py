from homeassistant.helpers.device_registry import DeviceInfo, CONNECTION_BLUETOOTH
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


class KodakEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{key}"
        self._attr_translation_key = key

    @property
    def device_info(self):
        c = self.coordinator
        info = c.snapshot.get("info", {})
        status = c.snapshot.get("status", {})
        return DeviceInfo(identifiers={(DOMAIN, c.address)}, connections={(CONNECTION_BLUETOOTH, c.address)},
                          name=info.get("device_name") or c.config_entry.title, manufacturer="Kodak",
                          model=info.get("oem_model"), serial_number=info.get("serial_number"),
                          sw_version=(f"{status['firmware_major']}.{status['firmware_minor']}" if status else None))
