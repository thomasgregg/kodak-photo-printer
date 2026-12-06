from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er
from .const import DOMAIN
from .coordinator import KodakCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.EVENT]


async def async_setup_entry(hass, entry):
    coordinator = KodakCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_stop()
        return True
    return False


async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()

async def async_migrate_entry(hass, entry):
    """Retire the 1.1 fault enum, including customized entity IDs."""
    if entry.version != 1 or entry.minor_version > 2:
        return False
    if entry.minor_version < 2:
        registry = er.async_get(hass)
        unique_id = f"{entry.data['address']}_status_printer_fault"
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if entity_id and registry.async_get(entity_id).config_entry_id == entry.entry_id:
            registry.async_remove(entity_id)
        fault_id = registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.data['address']}_problem")
        if fault_id:
            fault = registry.async_get(fault_id)
            if fault.config_entry_id == entry.entry_id and fault.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
                registry.async_update_entity(fault_id, disabled_by=None)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True
