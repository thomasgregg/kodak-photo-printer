"""Short-lived read-only sessions shared by discovery and polling."""
import asyncio
from contextlib import asynccontextmanager, suppress

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection
from homeassistant.components import bluetooth

from .const import INFO, SERVICE, STATUS
from .protocol import decode_info, decode_status


class UnsupportedPrinter(ValueError):
    """The device is reachable but its protocol or model is unsupported."""


@asynccontextmanager
async def printer_connection(hass, address):
    device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if device is None:
        raise ConnectionError("Printer is no longer reachable")
    async with asyncio.timeout(12):
        client = await establish_connection(BleakClient, device, device.name or "Kodak", max_attempts=1)
    try:
        if client.services.get_service(SERVICE) is None:
            raise UnsupportedPrinter("Kodak service missing")
        yield client
    finally:
        with suppress(TimeoutError, OSError, BleakError):
            async with asyncio.timeout(4):
                await client.disconnect()


async def read_status(client):
    async with asyncio.timeout(5):
        packet = bytes(await client.read_gatt_char(STATUS))
    if len(packet) != 16:
        raise ValueError("Incomplete status packet")
    if packet[0] != 6:
        raise UnsupportedPrinter("Unsupported model code")
    return decode_status(packet)


async def read_identity(client):
    async with asyncio.timeout(5):
        info = decode_info(bytes(await client.read_gatt_char(INFO)))
    if info["oem_model"].upper() != "PD460":
        raise UnsupportedPrinter("Unsupported printer model")
    return info
