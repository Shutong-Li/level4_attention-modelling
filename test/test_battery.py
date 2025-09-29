"""
This file is licensed under the MIT License.
See the LICENSE file in the root directory for full license text.

Copyright (c) 2025 OmniBuds Ltd

Author: Yang Liu  
Email: yang.liu3e@gmail.com  

"""

import asyncio
import logging
from bleak import BleakScanner, BleakClient

from omnibuds import (
    OmniBudsUtils,
)

# Configure logging
logger = logging.getLogger("omnibuds")
logger.setLevel(logging.DEBUG)


# ---------------------------------------------------------------------------- #
#                           BLE Device Discovery                               #
# ---------------------------------------------------------------------------- #


async def scan(device_name: str):
    """
    Scan for a BLE device with the specified name substring.
    """
    device = await BleakScanner.find_device_by_filter(
        lambda dev, adv: dev.name and device_name.lower() in dev.name.lower()
    )
    return device


# ---------------------------------------------------------------------------- #
#                               Main Logic                                     #
# ---------------------------------------------------------------------------- #


async def main():
    print("Scanning for OmniBuds...")
    device_name = "OmniBuds-4033"  # Change this to match the target device
    device = await scan(device_name)

    if device is None:
        print(
            "Device not found. If you have the device, please take the earbuds out of the charging case and try again."
        )
        return

    print(f"Connecting to {device}...")
    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")

        # Utility functions for status/info
        utils = OmniBudsUtils(client)

        # Print available service UUIDs (debug/info)
        await utils.print_all_service_uuids()

        # Read and print battery status
        battery_levels = await utils.get_battery_levels()
        print("Battery Levels:", battery_levels)
        print(utils.battery_status_str())


if __name__ == "__main__":
    asyncio.run(main())
