____   ____ ___ _     ____  _____ _   _ ____  _____ 
                  / ___| / ___|_ _| |   / ___|| ____| \ | / ___|| ____|
                  \___ \| |    | || |   \___ \|  _| |  \| \___ \|  _|  
                   ___) | |___ | || |___ ___) | |___| |\  |___) | |___ 
                  |____/ \____|___|_____|____/|_____|_| \_|____/|_____|

                     [ SOIL SENSE: HARDWARE ARCHITECTURE MANUAL ]
                        "Putting the 'dirty' back into clean code"


================================================================================
1. SYSTEM ARCHITECTURE & BILL OF MATERIALS (BOM)
================================================================================

* Microcontroller:
  ESP32 NodeMCU (Dual-Core 240MHz, Wi-Fi/Bluetooth enabled for streaming JSON telemetry over WebSockets).

* Soil Moisture Sensor:
  Capacitive Moisture Sensor v1.2 (Corrosion-resistant; chosen over resistive sensors to prevent PCB rot).

* Temperature & Humidity Sensor:
  DHT22 / AM2302 (High precision for microclimate monitoring).

* Ambient Light Sensor:
  TSL2561 I2C digital luminosity sensor.

* Power Management:
  18650 Li-ion cell paired with a TP4056 charging module and a 3.7V to 5V Step-Up boost converter.

* Solar Panel:
  5V 200mA mini solar module for off-grid battery trickle charging.

* Status Display:
  0.96-inch I2C OLED display (128x64 resolution) for quick field status checks.


================================================================================
2. CUSTOM PCB DESIGN DETAILS
================================================================================

              +-------------------------------------------------+
              |                 SOIL SENSE V1.0                 |
              |             [Solar In] -- [TP4056]              |
              |                              |                  |
              |   +-------+              [Li-Ion]               |
              |   | ESP32 |                  |                  |
              |   |       |             [Boost 5V]              |
              |   +-------+                  |                  |
              |     ||  ||===================+                  |
              |  [Moisture]  [DHT22]  [OLED Screen]             |
              +-------------------------------------------------+

* Board Specifications:
  Dual-layer FR4 substrate, 1.6mm thickness, Green Solder Mask with Silkscreen legend.

* Trace Routing:
  Standard 10mil signal traces with isolated ground copper pour zones (GND plane top/bottom) to reduce analog signal noise from the capacitive probe.

* Form Factor:
  Compact enclosure-ready footprint (65mm x 45mm) with M3 mounting holes for weatherproof 3D-printed housing.


================================================================================
3. DEVELOPER NOTES & FIELD WARNINGS
================================================================================

> TODO: Fix telemetry spike when a goat nibbles the ground wire

* Firmware Loop:
  Reads sensor values every 2000ms, runs a low-pass moving average filter to smooth out noise, and broadcasts a lightweight payload over MQTT/WebSockets:

  {
    "node_id": "soil_zone_01",
    "moisture_pct": 42.5,
    "temp_celsius": 24.1,
    "battery_v": 3.92,
    "status": "NOMINAL"
  }

* Debugging Tip:
  If moisture reads 999%, check if someone dumped coffee on probe #3 again.

* 3D Visual Sync:
  The web app's Three.js central cube rotation speed is tied dynamically to incoming moisture delta values—higher moisture flux equals faster orbital spin.