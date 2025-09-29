# OmniBuds Python Library

This repository provides a Python-based interface to communicate with **OmniBuds** through BLE (Bluetooth Low Energy).

**OmniBuds**  is the world's first sensory earable, uniquely designed to continuously monitor all 5 vital signs, complemented by state-of-the-art augmented hearing capabilities.

Web: https://www.omnibuds.tech/

## 🚀 Features

- Send configuration commands to OmniBuds sensors (e.g., enable, sampling rate, modes)
- Receive and parse responses from OmniBuds
- Cleanly structured BLE packet construction and parsing
- Support for a wide range of sensor modules
- Async I/O with `bleak`

---
## ✅ Prerequisite

You should give the Bluetooth permission to the application where you run the script, e.g., Terminal or Visual Studio Code.

- On **Mac**, go to:
  - System Settings → Privacy & Security → Bluetooth
  - Then, add the application (e.g., Terminal)

---

## 📦 Installation

1. (Optional) Create a virtual environment

    <details>
    <summary>macOS / Linux / Raspberry Pi</summary>

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

    </details>

    <details>
    <summary>Windows (CMD)</summary>

    ```cmd
    python -m venv .venv
    .venv\Scripts\activate.bat
    ```

    </details>

    <details>
    <summary>Windows (PowerShell)</summary>

    ```powershell
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    ```
    </details>

2. Install Python packages

    ```bash
    pip install -r requirements.txt
    ```

3. Install this package as a library (editable mode)

    ```bash
    pip install -e .
    ```

---

## ▶️ Test Code
Check the test file:

```bash
python test/test_ppg_left_right.py
python test/test_vitals.py
python test/test_imu.py
python test/test_battery.py
...
```

## 📦 Structure

### Sensor Commands

Each OmniBuds sensor or module has a corresponding command class derived from `BaseSensorCommand`. These include:

```python
AccelerometerCommand
GyroCommand
MagnetometerCommand
PPGRawCommand
HeartRateCommand
... and many more
```

Each class has:

- A `CONFIG` dictionary mapping configuration options to endpoint IDs
- A `default_peripheral_id` (linked to the BLE protocol PeripheralID enum)

### Base Command Structure

All sensor commands inherit from:

```python
class BaseSensorCommand:
    def construct_packet(...):
        # Builds a BLE-compliant packet

    async def send_command(...):
        # Sends the constructed packet over BLE
```

---

## 📥 Packet Parsing

All incoming packets from OmniBuds are parsed using:

```python
class OmniBudsParsedPacket:
    def __init__(self, raw_packet: bytes):
        # Parses peripheral ID, message ID/type, endpoint, and config data
```

It auto-detects whether the message is:

- A **configuration response** (from the device)
- A **configuration request** (from the device)
- A **data message** (from the device)
- A **event message** (from the device)
- Other message types (ignored for now)


## 🔧 Usage Examples

### Connect to OmniBuds and Send Command

```python
import sys
import asyncio
from omnibuds import OmniBudsParsedPacket,OmniBudsUUID,SensorToggle,PPGRawCommand
from bleak import BleakScanner, BleakClient


async def scan(device_name: str):
    device = await BleakScanner.find_device_by_filter(
        lambda dev, adv: dev.name and device_name.lower() in dev.name.lower()
    )
    return device

def notification_handler(sender, data):
    print(data)
    parsed = OmniBudsParsedPacket(data)
    print(parsed)

 
async def main():
    print("Scanning for OmniBuds")
    device_name = "OmniBuds-4033"
    device = await scan(device_name)
    if device is None:
        print(f"Device '{device_name}' not found. If you have the device, please take the earbuds out of the charging case and try again.")
        return
    print(f"Connecting to {device}...")
    async with BleakClient(device) as client:
        print(f"Connected: {client.is_connected}")
        await client.start_notify(OmniBudsUUID.CHAR_UUID_RIGHT, notification_handler)


        ppg_cmd = PPGRawCommand(client)
        await ppg_cmd.send_command(
            endpoint=ppg_cmd.CONFIG["enable"],
            data=SC.SensorToggle.ENABLE
        )

        await asyncio.sleep(15)
        # Stop notifications after the duration
        try:
            if client.is_connected:
                await client.stop_notify(OmniBudsUUID.CHAR_UUID_RIGHT)
            else:
                print("[INFO] Device already disconnected.")
        except Exception as e:
            print(f"[WARNING] Could not stop notifications: {e}")


if __name__ == '__main__':
    asyncio.run(main())
```

### Parse a Received BLE Packet

```python
from omnibuds import OmniBudsParsedPacket

raw = bytes([0x05, 0x09, 0x02, 0x00, 0x00, 0x01, 0x00])
packet = OmniBudsParsedPacket(raw)
print(packet)
```

---



## 💡 Future Work

- Packet CRC validation
- BLE auto-reconnect
- GUI for live packet display

---

## 🛠 Dependencies

- Python 3.11+
- `bleak` for BLE communication

---

## ⚙️ Testing Environment


### Windows Environment
- Operating System: Windows 10 (22H2)
- Hardware: Lenovo ThinkPad P16 Gen 2

### Linux Environment

#### Ubuntu 
- Operating System: Ubuntu 20.04.6 LTS  

- Kernel Version: 5.15.0-139-generic
- Bluetooth Stack Version: Bluetoothctl 5.83
- Hardware: Intel NUC6i3SYH with Intel Core i3-6100U CPU

#### Raspberry Pi

- Operating System: Raspberry Pi OS (64-bit)

- Kernel version: 6.12
- Debian version: 12 (bookworm)
- Release date: May 13th 2025
- Hardware: Raspberry Pi 5 16GB


### macOS Environment
- Operating System: macOS 14.4.1 (Sonoma), 14.7.5 (Sonoma)
- Hardware: MacBook Pro


---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.


## Citation

If you use this code or find it helpful in your research, please consider citing the following paper:

BibTeX:
```bibtex
@article{montanari2024omnibudssensoryearableplatform,
    title={OmniBuds: A Sensory Earable Platform for Advanced Bio-Sensing and On-Device Machine Learning}, 
    author={Alessandro Montanari and Ashok Thangarajan and Khaldoon Al-Naimi and Andrea Ferlini and Yang Liu and Ananta Narayanan Balaji and Fahim Kawsar},
    year={2024},
    eprint={2410.04775},
    archivePrefix={arXiv},
    primaryClass={cs.ET},
    url={https://arxiv.org/abs/2410.04775}, 
}
```

---

## 👤 Maintainer

For questions or contributions, contact Yang Liu (yang.liu3e@gmail.com) or open an issue.

---

Happy Hacking with OmniBuds! 🎧📡

