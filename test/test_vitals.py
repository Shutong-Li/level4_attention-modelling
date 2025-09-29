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
    HeartRateCommand,
    HRVCommand,
    SpO2Command,
    RespirationRateCommand,
    TempObjectCommand,
    PowerManagementCommand,
    OmniBudsComManager,
    InEarDectetionCommand,
    ButtonPressDetectionCommand,
    FirmwareVersionCommand
)
from omnibuds import SensorConfig as SC
from bleak import BleakScanner, BleakClient
from omnibuds.ids import PeripheralID, MsgType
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
    """
    Callback for BLE notifications. Parses data and appends to appropriate CSV.
    """
    parsed = OmniBudsParsedPacket(data)

    if parsed.is_data_message:
        rows = parsed.get_samples()
        if not rows:
            return

        filename_map = {
            PeripheralID.TEMP_OBJ: "temp_obj.csv",
            PeripheralID.HR: "hr.csv",
            PeripheralID.HRV: "hrv.csv",
            PeripheralID.SPO2: "spo2.csv",
            PeripheralID.RESP_RATE: "resp_rate.csv",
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

    if parsed.is_event_message:
        if parsed.peripheral_id == PeripheralID.IN_EAR:
            payload_str = "".join(chr(b) for b in parsed.data_payload if 32 <= b <= 126)
            timestamp, in_ear = payload_str.split(',')
            in_ear_status = "inside the ear" if in_ear.strip() == "1" else "outside the ear"
            print(f"Timestamp: {timestamp}, In-ear: {in_ear} ({in_ear_status})")

        elif parsed.peripheral_id == PeripheralID.BUTTON_PRESS:
            payload_str = "".join(chr(b) for b in parsed.data_payload if 32 <= b <= 126)
            timestamp, button = payload_str.split(',')
            button_map = {
                "0": "Single Press",
                "1": "Double Press",
                "2": "Triple Press",
                "3": "Long Press",
            }
            button_desc = button_map.get(button.strip(), f"Unknown ({button.strip()})")
            print(f"Timestamp: {timestamp}, Button: {button} ({button_desc})")

    if parsed.is_config_response:
        if parsed.peripheral_id == PeripheralID.OMNIBUD_FIRMWARE_VERSION:
            payload_str = "".join(chr(b) for b in parsed.config_data if 32 <= b <= 126)
            print(f"OmniBuds FW version {payload_str}")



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
        pm_cmd = PowerManagementCommand(client, manager)

        # Shut Down Sensors
        await pm_cmd.disable_all_sensors(OmniBudsUUID_CHAR_UUID)

        # Disable load balancing
        await pm_cmd.disable_power_optimization(OmniBudsUUID_CHAR_UUID)

        # Enable Individual Sensors
        hr_cmd = HeartRateCommand(client, manager)
        hrv_cmd = HRVCommand(client, manager)
        spo2_cmd = SpO2Command(client, manager)
        temp_cmd = TempObjectCommand(client, manager)
        resp_cmd = RespirationRateCommand(client, manager)
        inear_det_cmd = InEarDectetionCommand(client, manager)
        button_cmd = ButtonPressDetectionCommand(client, manager)
        fw_version = FirmwareVersionCommand(client, manager)

        # read FW version
        await fw_version.send_command(
                CHAR_UUID=OmniBudsUUID_CHAR_UUID,
                message_type = MsgType.READ
            )

        for cmd in [hr_cmd, hrv_cmd, spo2_cmd, resp_cmd, temp_cmd]:
            await cmd.send_command(
                CHAR_UUID=OmniBudsUUID_CHAR_UUID,
                endpoint=cmd.CONFIG["enable"],
                data=SC.SensorToggle.ENABLE,
            )
            await asyncio.sleep(2.5)

        # Enable in-ear detection (this requires vitals enabled)
        await inear_det_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=inear_det_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE,
            )
        
        # Enable button press detection
        await button_cmd.send_command(
            CHAR_UUID=OmniBudsUUID_CHAR_UUID,
            endpoint=button_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE,
            )

        # Data Collection Window
        print("[INFO] Data collection for a few seconds...")
        await asyncio.sleep(60)

        # Shut Down Sensors
        await pm_cmd.disable_all_sensors(OmniBudsUUID_CHAR_UUID)

        # Re-enable load balancing
        await pm_cmd.enable_power_optimization(OmniBudsUUID_CHAR_UUID)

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
