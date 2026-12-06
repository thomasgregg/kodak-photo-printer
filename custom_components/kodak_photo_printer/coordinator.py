"""One bounded, read-only GATT session per printer update."""
import asyncio
from datetime import timedelta
import logging
from time import monotonic

from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES, DOMAIN, STATS
from .connection import printer_connection, read_status, read_identity
from .protocol import decode_statistics

_LOGGER = logging.getLogger(__name__)


class KodakCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=15))
        self.address = entry.data["address"]
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.snapshot = {}
        self.fresh = False
        self.visible = False
        self.next_attempt = 0.0
        self.last_attempt = None
        self.last_good = 0.0
        self.activity = None
        self.errors = {}
        self.receiver = None
        self.rssi = None
        self.last_advertisement = None
        self.adv_time = None

    async def async_start(self):
        self.snapshot = await self.store.async_load() or {}
        await self.async_refresh()

    async def async_stop(self):
        await self.async_shutdown()

    async def _async_update_data(self):
        was_fresh = self.fresh
        now = monotonic()
        interval = self.config_entry.options.get(CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES) * 60
        ad = bluetooth.async_last_service_info(self.hass, self.address, connectable=True)
        visible = bool(ad and now - ad.time < 60)
        if visible:
            self.rssi, self.receiver = ad.rssi, ad.source
            if ad.time != self.adv_time:
                self.adv_time = ad.time
                self.last_advertisement = dt_util.utcnow() - timedelta(seconds=max(0, now - ad.time))
            if not self.visible:
                self.last_attempt = None
                self.next_attempt = max(self.next_attempt, now + 5)
        self.visible = visible
        if not visible or now - self.last_good > interval + 30:
            self.fresh = False
        due = self.last_attempt is None or now >= self.last_attempt + interval
        if visible and due and now >= self.next_attempt:
            self.last_attempt = now
            try:
                await self._read()
            except (TimeoutError, OSError, ValueError, RuntimeError, BleakError) as err:
                self.errors["connection"] = type(err).__name__
                self.fresh = False
                self.last_attempt = None
                self.next_attempt = monotonic() + 60
        if was_fresh and not self.fresh:
            _LOGGER.debug("Live printer readings unavailable")
        elif not was_fresh and self.fresh:
            _LOGGER.debug("Live printer readings available")
        return self.snapshot

    async def _read(self):
        stats = None
        async with printer_connection(self.hass, self.address) as client:
            status = await read_status(client)
            old = self.snapshot.get("status", {})
            firmware = (status["firmware_major"], status["firmware_minor"])
            if not self.snapshot.get("info") or (old.get("firmware_major"), old.get("firmware_minor")) != firmware:
                info = await read_identity(client)
                self.snapshot["info"] = info
                dr.async_get(self.hass).async_get_or_create(
                    config_entry_id=self.config_entry.entry_id,
                    identifiers={(DOMAIN, self.address)},
                    connections={(dr.CONNECTION_BLUETOOTH, self.address)},
                    manufacturer="Kodak", model=info["oem_model"], name=info["device_name"],
                    serial_number=info["serial_number"], sw_version=f"{firmware[0]}.{firmware[1]}",
                )
            observed = dt_util.utcnow().isoformat()
            self.snapshot.update(status=status, last_read=observed)
            self.fresh = True
            self.last_good = monotonic()
            self.errors.pop("connection", None)
            try:
                async with asyncio.timeout(5):
                    stats = decode_statistics(bytes(await client.read_gatt_char(STATS)))
                self.errors.pop("statistics", None)
            except (TimeoutError, ValueError, OSError, RuntimeError, BleakError) as err:
                self.errors["statistics"] = type(err).__name__
        if stats is not None:
            self._apply_statistics(stats, observed)
        await self.store.async_save(self.snapshot)

    def _apply_statistics(self, stats, observed):
        previous = self.snapshot.get("statistics", {}).get("counters")
        current = stats["counters"]
        if previous:
            success = current["success"] - previous["success"]
            failed = current["fail"] - previous["fail"]
            if success >= 0 and failed >= 0 and success + failed > 0 and current["prints"] >= previous["prints"]:
                self.activity = (observed, success, failed)
        self.snapshot.update(statistics=stats, statistics_read=observed)
        if not stats["history_complete"]:
            if not previous or any(previous[k] != current[k] for k in ("prints", "success", "fail")):
                self.snapshot.pop("job", None)
            return
        latest = (stats["next_buffer_index"] - 1) % 10
        self.snapshot["job"] = next((j for j in stats["history"] if j["slot"] == latest), None)
