"""HA flow, Bluetooth session and coordinator regressions. Mock only IO boundaries."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from custom_components.kodak_photo_printer import config_flow as flows, connection, coordinator
from custom_components.kodak_photo_printer.diagnostics import async_get_config_entry_diagnostics
from custom_components.kodak_photo_printer.protocol import decode_statistics
from custom_components.kodak_photo_printer.const import CONF_POLL_MINUTES, STATUS, STATS, INFO

PKTS = {k: bytes.fromhex(v) for k,v in json.loads(Path(__file__).with_name("packets.json").read_text()).items()}
ADDRESS = "00:00:00:00:00:01"


class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_options(self):
        flow = flows.KodakFlow.async_get_options_flow(None)
        with patch.object(type(flow), "config_entry", new_callable=PropertyMock,
                          return_value=SimpleNamespace(options={CONF_POLL_MINUTES:7,"other":True})):
            form = await flow.async_step_init()
            key, selector = next(iter(form["data_schema"].schema.items()))
            self.assertEqual(key.default(), 7)
            self.assertEqual(selector.config["mode"], "box")
            self.assertNotIn("unit_of_measurement", selector.config)
            for bad in (0, 61, 1.5, True, "nan", "", None):
                with self.subTest(bad=bad):
                    result = await flow.async_step_init({CONF_POLL_MINUTES:bad})
                    self.assertIn(CONF_POLL_MINUTES,result["errors"])
            for good in (1, 5, 60):
                result = await flow.async_step_init({CONF_POLL_MINUTES:good})
                self.assertEqual(result["data"],{CONF_POLL_MINUTES:good,"other":True})

    async def test_confirm_probe_and_retry(self):
        flow = flows.KodakFlow()
        flow.hass, flow.address, flow.name = MagicMock(), ADDRESS, "Kodak Instant-Test"
        with patch.object(flows,"printer_connection") as session, patch.object(flows,"read_status",new_callable=AsyncMock) as status, patch.object(flows,"read_identity",new_callable=AsyncMock) as identity:
            self.assertEqual((await flow.async_step_confirm())["step_id"], "confirm")
            session.assert_not_called()
            status.side_effect=ConnectionError()
            self.assertEqual((await flow.async_step_confirm({}))["errors"],{"base":"cannot_connect"})
            status.side_effect=None
            identity.side_effect=connection.UnsupportedPrinter()
            self.assertEqual((await flow.async_step_confirm({}))["reason"],"unsupported_model")
            identity.side_effect=None
            self.assertEqual((await flow.async_step_confirm({}))["data"],{"address":ADDRESS})

    async def test_discovery_choices(self):
        flow = flows.KodakFlow()
        flow.hass = MagicMock()
        flow.context = {}
        device = SimpleNamespace(name="Kodak Instant-Test",address=ADDRESS)
        with patch.object(flows.bluetooth,"async_discovered_service_info",return_value=[device]), patch.object(flow,"_async_current_ids",return_value={ADDRESS}):
            self.assertEqual((await flow.async_step_user())["reason"],"no_devices_found")
        with patch.object(flows.bluetooth,"async_discovered_service_info",return_value=[device]), patch.object(flow,"_async_current_ids",return_value=set()):
            self.assertEqual((await flow.async_step_user())["step_id"],"user")
        with patch.object(flows.bluetooth,"async_last_service_info",return_value=device), patch.object(flow,"async_set_unique_id",new_callable=AsyncMock) as unique, patch.object(flow,"_abort_if_unique_id_configured") as guard:
            self.assertEqual((await flow.async_step_user({"address":ADDRESS}))["step_id"],"confirm")
            unique.assert_awaited_once_with(ADDRESS)
            guard.assert_called_once()


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_on_error_and_cancel(self):
        for failure in (ValueError, asyncio.CancelledError):
            client = MagicMock()
            client.disconnect=AsyncMock()
            with patch.object(connection.bluetooth,"async_ble_device_from_address",return_value=MagicMock()),patch.object(connection,"establish_connection",new_callable=AsyncMock,return_value=client):
                with self.assertRaises(failure):
                    async with connection.printer_connection(None,ADDRESS):
                        raise failure()
            client.disconnect.assert_awaited_once()

    async def test_missing_service(self):
        client=MagicMock()
        client.disconnect=AsyncMock()
        client.services.get_service.return_value=None
        with patch.object(connection.bluetooth,"async_ble_device_from_address",return_value=MagicMock()),patch.object(connection,"establish_connection",new_callable=AsyncMock,return_value=client):
            with self.assertRaises(connection.UnsupportedPrinter):
                async with connection.printer_connection(None,ADDRESS):
                    self.fail("unsupported service accepted")
        client.disconnect.assert_awaited_once()

    async def test_vanishing_proxy(self):
        with patch.object(connection.bluetooth,"async_ble_device_from_address",return_value=None):
            with self.assertRaises(ConnectionError):
                async with connection.printer_connection(None,ADDRESS):
                    self.fail("absent printer accepted")

    async def test_bad_status_and_identity(self):
        client = MagicMock()
        for packet in (bytes(8), bytes(16)):
            client.read_gatt_char=AsyncMock(return_value=packet)
            with self.assertRaises(ValueError):
                await connection.read_status(client)
        client.read_gatt_char=AsyncMock(return_value=bytes(343))
        with self.assertRaises(connection.UnsupportedPrinter):
            await connection.read_identity(client)


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.c = object.__new__(coordinator.KodakCoordinator)
        self.c.hass = MagicMock()
        self.c.address = ADDRESS
        self.c.config_entry = SimpleNamespace(options={})
        self.c.snapshot = {}
        self.c.activity = None
        self.c.visible = self.c.fresh = False
        self.c.next_attempt = self.c.last_good = 0
        self.c.last_attempt = self.c.adv_time = None
        self.c.errors = {}
        self.c.store = AsyncMock()

    def ingest(self,key,when):
        result=decode_statistics(PKTS[key])
        self.c._apply_statistics(result,when)
        return result

    def test_baseline_duplicate_reset_and_gap(self):
        self.ingest("before","a")
        self.assertIsNone(self.c.activity)
        self.ingest("after","b")
        self.assertEqual(self.c.activity,("b",1,0))
        self.ingest("after","c")
        self.ingest("before","d")
        self.assertEqual(self.c.activity,("b",1,0))
        data=decode_statistics(PKTS["after"])
        data["counters"].update(success=6,fail=1,prints=7)
        self.c._apply_statistics(data,"e")
        self.assertEqual(self.c.activity,("e",3,1))

    def test_partial_history_same_and_changed_counts(self):
        self.ingest("before","a")
        job=self.c.snapshot["job"]
        for key in ("before","after"):
            data=decode_statistics(PKTS[key][:80])
            self.c._apply_statistics(data,"b")
            if key=="before":
                self.assertEqual(self.c.snapshot["job"],job)
            else:
                self.assertIsNone(self.c.snapshot.get("job"))

    async def test_poll_interval_and_backoff(self):
        c=self.c
        c._read=AsyncMock()
        ad=SimpleNamespace(time=100,rssi=-70,source="proxy")
        with patch.object(coordinator,"monotonic") as clock, patch.object(coordinator.bluetooth,"async_last_service_info",return_value=ad):
            async def tick(t,seen=True):
                clock.return_value=t
                if seen:ad.time=t
                await c._async_update_data()
            await tick(100)
            c._read.assert_not_awaited()
            await tick(115)
            await tick(180)
            self.assertEqual(c._read.await_count,1)
            c.config_entry.options[CONF_POLL_MINUTES]=1
            c._read.side_effect=TimeoutError()
            await tick(195)
            await tick(210)
            self.assertEqual(c._read.await_count,2)
            c._read.side_effect=None
            await tick(255)
            self.assertEqual(c._read.await_count,3)
            c.fresh=True
            await tick(330,False)
            self.assertFalse(c.fresh)
            self.assertEqual(c._read.await_count,3)
            await tick(345)
            await tick(360)
            self.assertEqual(c._read.await_count,4)

    async def test_status_survives_statistics_timeout(self):
        c=self.c
        self.ingest("before","a")
        c.snapshot.update(info={"oem_model":"PD460"},status={"firmware_major":26,"firmware_minor":26})
        client=MagicMock()
        async def read(uuid):
            if uuid==STATUS:return PKTS["status"]
            if uuid==STATS:raise TimeoutError()
            self.fail(f"unexpected read {uuid}")
        client.read_gatt_char=read
        with patch.object(coordinator,"printer_connection") as context:
            context.return_value.__aenter__.return_value=client
            await c._read()
        self.assertTrue(c.fresh)
        self.assertEqual(c.errors,{"statistics":"TimeoutError"})
        self.assertEqual(c.snapshot["statistics_read"],"a")
        c.store.async_save.assert_awaited_once()

    async def test_diagnostics_redaction(self):
        c=self.c
        c.rssi,c.receiver=None,None
        c.snapshot["info"]={k:"PRIVATE" for k in ("mac","serial_number","device_name")}
        result=await async_get_config_entry_diagnostics(None, SimpleNamespace(runtime_data=c))
        self.assertNotIn("PRIVATE",json.dumps(result))
        self.assertEqual(c.snapshot["info"]["mac"],"PRIVATE")

    async def test_radio_backoff_survives_brief_reappearance(self):
        c=self.c
        c.next_attempt=250
        ad=SimpleNamespace(time=200,rssi=-55,source="proxy")
        with patch.object(coordinator,"monotonic",return_value=200), patch.object(coordinator.bluetooth,"async_last_service_info",return_value=ad), patch.object(c,"_read",new_callable=AsyncMock) as read:
            await c._async_update_data()
            read.assert_not_awaited()
        self.assertEqual(c.next_attempt,250)

    def test_wrapped_counter_is_new_baseline(self):
        data=decode_statistics(PKTS["after"])
        data["counters"].update(success=65535,prints=65535)
        self.c._apply_statistics(data,"a")
        data=decode_statistics(PKTS["after"])
        data["counters"].update(success=0,prints=0)
        self.c._apply_statistics(data,"b")
        self.assertIsNone(self.c.activity)
        data=decode_statistics(PKTS["after"])
        data["counters"].update(success=1,prints=1)
        self.c._apply_statistics(data,"c")
        self.assertEqual(self.c.activity,("c",1,0))
