"""Exercise the actual HA entity classes, coordinator lifecycle and platform setup."""
from datetime import datetime
import json
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components import kodak_photo_printer as integration
from custom_components.kodak_photo_printer import binary_sensor, catalog, coordinator, event, sensor
from custom_components.kodak_photo_printer.const import STATUS, STATS, INFO
from homeassistant.helpers.update_coordinator import CoordinatorEntity

PACKETS = {k:bytes.fromhex(v) for k,v in json.loads(Path(__file__).with_name("packets.json").read_text()).items()}


class EntityTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.entry = MagicMock()
        self.entry.entry_id = "kodak"
        self.entry.data = {"address": "00:00:00:00:00:01"}
        self.entry.options = {}
        self.entry.title = "Test printer"
        self.store = AsyncMock()
        self.store.async_load.return_value = None
        with patch.object(coordinator, "Store", return_value=self.store):
            # Real HA coordinator requires an active HomeAssistant instance for timers.
            from homeassistant.core import HomeAssistant
            self.hass = HomeAssistant("/tmp")
            self.c = coordinator.KodakCoordinator(self.hass,self.entry)
        self.entry.runtime_data = self.c

    async def test_complete_read_and_sensors(self):
        info = bytearray(343)
        info[183:188]=b"PD460"
        client=MagicMock()
        client.read_gatt_char=AsyncMock(side_effect=lambda uuid:{STATUS:PACKETS["status"],INFO:info,STATS:PACKETS["after"]}[uuid])
        with patch.object(coordinator,"printer_connection") as ctx, patch.object(coordinator.dr,"async_get"):
            ctx.return_value.__aenter__.return_value=client
            await self.c._read()
        self.assertEqual(self.c.snapshot["info"]["oem_model"],"PD460")
        entities=[]
        await sensor.async_setup_entry(self.hass,self.entry,entities.extend)
        values={e.translation_key:e.native_value for e in entities}
        self.assertEqual(len(values),len(catalog.FIELDS))
        self.assertEqual(values["status_operation"],"idle")
        self.assertEqual(values["job_print_source"],"bluetooth")
        self.assertEqual(values["job_component_print_time_1"],9)
        self.assertEqual(values["counters_success"],4)
        self.assertIsInstance(values["monitor_last_read"],datetime)
        self.assertIsNone(values["status_job_copy_total"])
        self.assertEqual(entities[0].device_info["model"],"PD460")
        fields={e.translation_key:e for e in entities}
        self.c.snapshot["status"].update(operation=99,printer_fault="unknown")
        self.c.snapshot["job"]["print_source"]=3
        self.assertIsNone(fields["status_operation"].native_value)
        self.assertNotIn("status_printer_fault", fields)
        self.assertEqual(fields["job_print_source"].native_value,"unrecognized")
        self.c.fresh=False
        self.assertFalse(fields["status_operation"].available)
        self.assertFalse(fields["monitor_rssi"].available)
        self.assertTrue(fields["counters_success"].available)

    async def test_events_and_problem(self):
        entities=[]
        await binary_sensor.async_setup_entry(self.hass,self.entry,entities.extend)
        problem=entities.pop()
        self.assertTrue(problem.entity_registry_enabled_default)
        self.assertFalse(problem.available)
        self.c.snapshot={"status":{"error":2,"printer_fault":"paper_empty"},"last_read":"now"}
        self.c.fresh=True
        self.assertTrue(problem.available)
        self.assertTrue(problem.is_on)
        await event.async_setup_entry(self.hass,self.entry,entities.extend)
        activity,fault=entities
        with patch.object(CoordinatorEntity,"async_added_to_hass",new_callable=AsyncMock), patch.object(CoordinatorEntity,"_handle_coordinator_update"), patch.object(activity,"_trigger_event") as printed, patch.object(fault,"_trigger_event") as faulted:
            for e in entities: await e.async_added_to_hass()
            self.c.activity=("now",2,1)
            self.c.snapshot["status"].update(error=0,printer_fault="none")
            for _ in range(2):
                for e in entities: e._handle_coordinator_update()
            printed.assert_called_once_with("prints_detected",{"observed":"now","successful":2,"failed":1})
            faulted.assert_called_once_with("fault_cleared",{"previous_code":2,"fault_code":0,"fault":"none","observed":"now"})

    async def test_restore_and_shutdown(self):
        self.store.async_load.return_value={"last_read":"saved"}
        with patch.object(self.c,"async_refresh",new_callable=AsyncMock) as refresh:
            await self.c.async_start()
            refresh.assert_awaited_once()
        self.assertFalse(self.c.fresh)
        self.assertEqual(self.c.snapshot,{"last_read":"saved"})
        await self.c.async_stop()

    async def test_setup_unload_remove(self):
        hass=MagicMock()
        hass.config_entries.async_forward_entry_setups=AsyncMock()
        hass.config_entries.async_unload_platforms=AsyncMock(side_effect=[False,True])
        c=AsyncMock()
        with patch.object(integration,"KodakCoordinator",return_value=c):
            self.assertTrue(await integration.async_setup_entry(hass,self.entry))
        self.assertIs(self.entry.runtime_data,c)
        self.assertFalse(await integration.async_unload_entry(hass,self.entry))
        c.async_stop.assert_not_awaited()
        self.assertTrue(await integration.async_unload_entry(hass,self.entry))
        c.async_stop.assert_awaited_once()
        with patch("homeassistant.helpers.storage.Store",return_value=self.store):
            await integration.async_remove_entry(hass,self.entry)
        self.store.async_remove.assert_awaited_once()

    async def test_retired_fault_entity_migration(self):
        hass = MagicMock()
        entry = self.entry
        entry.version, entry.minor_version = 1, 1
        with patch.object(integration.er, "async_get") as get_registry:
            registry = get_registry.return_value
            registry.async_get_entity_id.return_value = "sensor.custom_fault_name"
            registry.async_get.return_value.config_entry_id = entry.entry_id
            self.assertTrue(await integration.async_migrate_entry(hass, entry))
            registry.async_remove.assert_called_once_with("sensor.custom_fault_name")
            registry.async_remove.reset_mock()
            registry.async_get_entity_id.return_value = None
            self.assertTrue(await integration.async_migrate_entry(hass, entry))
            registry.async_remove.assert_not_called()
