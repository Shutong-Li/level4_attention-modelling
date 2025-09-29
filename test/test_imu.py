""" 
This file is licensed under the MIT License.
See the LICENSE file in the root directory for full license text.

Copyright (c) 2025 OmniBuds Ltd

Author: Yang Liu  
Email: yang.liu3e@gmail.com  

"""

import sys
import csv
import asyncio
import logging
from bleak import BleakScanner, BleakClient

from omnibuds import (
    OmniBudsParsedPacket,
    OmniBudsUUID,
    AccelerometerCommand,
    GyroCommand,
    MagnetometerCommand,
    OmniBudsComManager,
    PowerManagementCommand,
)
from omnibuds import SensorConfig as SC
from omnibuds.ids import PeripheralID

# Setup logging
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


def notification_handler(sender, data):
    """
    Handle incoming BLE notifications and write parsed sensor data to CSV files.
    """
    parsed = OmniBudsParsedPacket(data)

    if not parsed.is_data_message:
        return

    rows = parsed.get_samples()
    if not rows:
        return

    filename_map = {
        PeripheralID.ACC: "acc.csv",
        PeripheralID.GYRO: "gyro.csv",
        PeripheralID.MAG: "mag.csv",
    }

    filename = filename_map.get(parsed.peripheral_id)
    if not filename:
        logger.warning(f"Unhandled peripheral ID: {parsed.peripheral_id}")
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
    # device_name = "OmniBuds-4033"  # Change this to match the target device
    device_name = "OmniBuds-43BD"  # Change this to match the target device
    device = await scan(device_name)

    if device is None:
        print(
            f"Device '{device_name}' not found. Please take the earbuds out of the case and try again."
        )
        return

    print(f"Connecting to {device}...")
    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")

        manager = OmniBudsComManager(client)
        omnibuds_handler = manager.build_omnibuds_handler(notification_handler)
        OmniBudsUUID_CHAR_UUID = OmniBudsUUID.CHAR_UUID_LEFT

        # Register notification handler
        await client.start_notify(OmniBudsUUID_CHAR_UUID, omnibuds_handler)
        await asyncio.sleep(0.5)

        # Power Management Setup
        pm_cmd = PowerManagementCommand(client, manager)

        # Disable all peripherals first
        await pm_cmd.disable_all_sensors(OmniBudsUUID_CHAR_UUID)
        # Disable load balancing
        await pm_cmd.disable_power_optimization(OmniBudsUUID_CHAR_UUID)

        # Initialize command instances
        acc_cmd = AccelerometerCommand(client, manager)
        gyro_cmd = GyroCommand(client, manager)
        mag_cmd = MagnetometerCommand(client, manager)
        pm_cmd = PowerManagementCommand(client, manager)

        # Configure Accelerometer - 50Hz, 4G
        await acc_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=acc_cmd.CONFIG["sampling_rate"],
            data=SC.Accel.SamplingRate.RATE_50HZ,
        )

        await acc_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=acc_cmd.CONFIG["scale_range"],
            data=SC.Accel.Scale.SCALE_4G,
        )

        # Configure Gyroscope - 50Hz, 500 dps
        await gyro_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=gyro_cmd.CONFIG["sampling_rate"],
            data=SC.Gyro.SamplingRate.RATE_50HZ,
        )

        await gyro_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=gyro_cmd.CONFIG["scale_range"],
            data=SC.Gyro.Scale.DPS_500,
        )

        # Configure Magnetometer - 50Hz
        await mag_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=mag_cmd.CONFIG["sampling_rate"],
            data=SC.Mag.SamplingRate.RATE_50HZ,
        )

        # Enable sensors
        await acc_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=acc_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE,
        )

        await gyro_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=gyro_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE,
        )

        await mag_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=mag_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE,
        )

        # Data Collection Window
        print("[INFO] Data collection for a few seconds...")
        await asyncio.sleep(6)

        # Shut Down Sensors
        await pm_cmd.disable_all_sensors(OmniBudsUUID_CHAR_UUID)

        # Re-enable load balancing
        await pm_cmd.enable_power_optimization(OmniBudsUUID_CHAR_UUID)

        print("[INFO] Done!")
        # Stop notifications
        await asyncio.sleep(1)
        if client.is_connected:
            try:
                await client.stop_notify(OmniBudsUUID_CHAR_UUID)
            except Exception as e:
                print(f"[WARNING] Could not stop notifications: {e}")
        else:
            print("[INFO] Device already disconnected.")


if __name__ == "__main__":
    asyncio.run(main())
