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
from bleak import BleakScanner, BleakClient

from omnibuds import (
    OmniBudsParsedPacket,
    OmniBudsUUID,
    OmniBudsComManager,
    PPGRawCommand,
    PowerManagementCommand,
)
from omnibuds import SensorConfig as SC
from omnibuds.ids import PeripheralID

# Setup logger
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
#                        BLE Notification Callback                             #
# ---------------------------------------------------------------------------- #


def notification_handler_left(sender, data):
    parsed = OmniBudsParsedPacket(data)
    if parsed.is_data_message:
        rows = parsed.get_samples()
        if not rows:
            return

        filename_map = {
            PeripheralID.PPG_RAW: "ppg_left.csv",
        }

        filename = filename_map.get(parsed.peripheral_id)
        if not filename:
            logger.warning(f"Unhandled peripheral ID (left): {parsed.peripheral_id}")
            return

        try:
            with open(filename, mode="a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerows(rows)
        except Exception as e:
            logger.error(f"Failed to write to {filename}: {e}")


def notification_handler_right(sender, data):
    parsed = OmniBudsParsedPacket(data)
    if parsed.is_data_message:
        rows = parsed.get_samples()
        if not rows:
            return

        filename_map = {
            PeripheralID.PPG_RAW: "ppg_right.csv",
        }

        filename = filename_map.get(parsed.peripheral_id)
        if not filename:
            logger.warning(f"Unhandled peripheral ID (right): {parsed.peripheral_id}")
            return

        try:
            with open(filename, mode="a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerows(rows)
        except Exception as e:
            logger.error(f"Failed to write to {filename}: {e}")


# ---------------------------------------------------------------------------- #
#                               Main Logic                                     #
# ---------------------------------------------------------------------------- #


async def main():
    print("Scanning for OmniBuds...")
    device_name = "OmniBuds-4033"  # Change this to match the target device
    device = await scan(device_name)

    if device is None:
        print(
            f"Device '{device_name}' not found. Please take earbuds out of case and try again."
        )
        return

    print(f"Connecting to {device}...")
    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")

        # Create managers for each ear
        manager_right = OmniBudsComManager(client)
        manager_left = OmniBudsComManager(client)

        # Register notification handlers
        notification_r = manager_right.build_omnibuds_handler(
            notification_handler_right
        )
        notification_l = manager_left.build_omnibuds_handler(notification_handler_left)

        await client.start_notify(OmniBudsUUID.CHAR_UUID_RIGHT, notification_r)
        await client.start_notify(OmniBudsUUID.CHAR_UUID_LEFT, notification_l)

        await asyncio.sleep(0.5)

        # Prepare to send commands

        # Disable all sensors and load balancing to start clean
        for side, manager in zip(["RIGHT", "LEFT"], [manager_right, manager_left]):
            char_uuid = getattr(OmniBudsUUID, f"CHAR_UUID_{side}")
            pm_cmd = PowerManagementCommand(client, manager)
            await pm_cmd.disable_all_sensors(char_uuid)
            await pm_cmd.disable_power_optimization(char_uuid)

        # Configure and enable PPG sensors on both ears

        for side, manager in zip(["RIGHT", "LEFT"], [manager_right, manager_left]):
            char_uuid = getattr(OmniBudsUUID, f"CHAR_UUID_{side}")
            ppg_cmd = PPGRawCommand(client, manager)
            await ppg_cmd.send_command(
                CHAR_UUID=char_uuid,
                endpoint=ppg_cmd.CONFIG["sampling_rate"],
                data=SC.PPG.SamplingRate.RATE_100HZ,
            )

            await ppg_cmd.send_command(
                CHAR_UUID=char_uuid,
                endpoint=ppg_cmd.CONFIG["led_current"],
                data=SC.PPG.LEDCurrent.CURRENT_31MA,
            )

        for side, manager in zip(["RIGHT", "LEFT"], [manager_right, manager_left]):
            char_uuid = getattr(OmniBudsUUID, f"CHAR_UUID_{side}")
            ppg_cmd = PPGRawCommand(client, manager)
            await ppg_cmd.send_command(
                CHAR_UUID=char_uuid,
                endpoint=ppg_cmd.CONFIG["enable"],
                data=SC.SensorToggle.ENABLE,
            )

        # Data collection period
        print("Collecting data for a few seconds...")
        await asyncio.sleep(10)

        print("[INFO] Data collection Done!")

        # Cleanup: disable sensors and re-enable load balancing
        for side, manager in zip(["RIGHT", "LEFT"], [manager_right, manager_left]):
            char_uuid = getattr(OmniBudsUUID, f"CHAR_UUID_{side}")
            pm_cmd = PowerManagementCommand(client, manager)
            await pm_cmd.disable_all_sensors(char_uuid)
            await pm_cmd.enable_power_optimization(char_uuid)

        print("[INFO] Done!")

        # Stop notifications
        await asyncio.sleep(2)
        if client.is_connected:
            try:
                await client.stop_notify(OmniBudsUUID.CHAR_UUID_RIGHT)
                await client.stop_notify(OmniBudsUUID.CHAR_UUID_LEFT)
            except Exception as e:
                print(f"[WARNING] Could not stop notifications: {e}")
        else:
            print("[INFO] Device already disconnected.")


if __name__ == "__main__":
    asyncio.run(main())
