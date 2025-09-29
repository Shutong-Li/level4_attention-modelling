""" 
This file is licensed under the MIT License.
See the LICENSE file in the root directory for full license text.

Copyright (c) 2025 OmniBuds Ltd

Author: Yang Liu  
Email: yang.liu3e@gmail.com  

"""

import csv
import asyncio
import logging
from omnibuds import (
    OmniBudsParsedPacket,
    OmniBudsUUID,
    OmniBudsComManager,
    EarbudsSleepCommand
)
from omnibuds import SensorConfig as SC
from bleak import BleakScanner, BleakClient
from omnibuds.ids import PeripheralID, MsgErrorCode
from omnibuds.conf import GlobalConfig

logger = logging.getLogger("omnibuds")
logger.setLevel(logging.INFO)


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
#                        BLE Notification Callback                             #
# ---------------------------------------------------------------------------- #


def notification_handler(sender, data):

    parsed = OmniBudsParsedPacket(data)

    if parsed.is_config_response:
        if parsed.peripheral_id == PeripheralID.OMNIBUD_SLEEP:
            if parsed.error_code == MsgErrorCode.SUCCESS.value:
                print("OmniBuds is now going to sleep...")
            else:
                print("Problem with the sleep command...")


# ---------------------------------------------------------------------------- #
#                               Main Logic                                     #
# ---------------------------------------------------------------------------- #


async def main():
    print("Scanning for OmniBuds")
    device_name = "OmniBuds-43BD"  # Change this to match the target device
    device = await scan(device_name)

    if device is None:
        print(
            f"Device '{device_name}' not found. Please take the earbuds out of the charging case and try again."
        )
        return

    print(f"Connecting to {device}...")

    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")

        manager = OmniBudsComManager(client)
        omnibuds_handler = manager.build_omnibuds_handler(notification_handler)
        OmniBudsUUID_CHAR_UUID = OmniBudsUUID.CHAR_UUID_RIGHT  # Use right earbud

        await client.start_notify(OmniBudsUUID_CHAR_UUID, omnibuds_handler)
        await asyncio.sleep(1)

        # Power Management Setup
        sleep_cmd = EarbudsSleepCommand(client, manager)

        # put earbud to sleep
        await sleep_cmd.send_command(
                CHAR_UUID=OmniBudsUUID_CHAR_UUID
            )

        # Data Collection Window
        print("[INFO] The earbud is now sleeping. A single press of the button will wake it up!")

        print("[INFO] Done!")
        # Stop notifications
        if client.is_connected:
            try:
                await client.stop_notify(OmniBudsUUID_CHAR_UUID)
            except Exception as e:
                print(f"[WARNING] Could not stop notifications: {e}")
        else:
            print("[INFO] Device already disconnected.")


if __name__ == "__main__":
    asyncio.run(main())
