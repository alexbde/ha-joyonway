<div align="center">
<img src="https://raw.githubusercontent.com/alexbde/ha-joyonway/main/custom_components/joyonway/brand/icon.png" width="128" alt="Joyonway Spa Logo" />

# Joyonway Spa for Home Assistant

**Local Home Assistant integration for Joyonway spa controllers via an RS485-to-IP bridge.**

[![HA](https://img.shields.io/badge/Home%20Assistant-2026.1.0%2B-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io)
[![Marketplace](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=alexbde&repository=ha-joyonway&category=integration)
[![License](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge&logo=open-source-initiative&logoColor=white)](https://github.com/alexbde/ha-joyonway/blob/main/LICENSE)
<br/>
[![Release](https://img.shields.io/github/v/release/alexbde/ha-joyonway?style=for-the-badge&color=green&logo=github)](https://github.com/alexbde/ha-joyonway/releases)
[![Tests](https://img.shields.io/github/actions/workflow/status/alexbde/ha-joyonway/tests.yml?style=for-the-badge&label=checks&logo=github)](https://github.com/alexbde/ha-joyonway/actions/workflows/tests.yml)
</div>

## Overview

![Joyonway Spa for Home Assistant Overview](docs/images/overview.png)

This integration brings **local monitoring and control** of **Joyonway** spa controllers into Home Assistant. Communication is purely local via RS485, bridged to your home network through any standard RS485-to-IP Ethernet or WiFi bridge (operating in TCP server mode). No cloud connection, no internet required.

The integration is built with a **modular adapter pattern**, allowing community members to extend support for different controller models (like the P20B29, P23B32, P25B37, P25B85, and others) by defining their specific byte maps and command frame formats.

> **Discussion thread:** [JoyOnWay Spa Control — Home Assistant Community](https://community.home-assistant.io/t/joyonway-spa-control/582344)

## Compatibility & Supported Hardware

This integration is designed around a modular model adapter interface to support multiple Joyonway controller models. Since these systems are highly model-specific, integration complexity varies depending on how similar a model's protocol is to the verified reference configuration.

### Support & Integration Effort Rating

Based on community reverse-engineering efforts and sibling codebases, we have mapped the estimated integration difficulty for popular Joyonway models:

| Controller Model | Touchpad Panel | UART Config | Support Status | Integration Difficulty & Assessment |
|---|---|---|---|---|
| **Joyonway P20B29** | PB555 (Segment) | 38400 8N1 | ✅ Supported | **Supported:** P20 family adapter. All read and write commands (independent single-speed pumps, blower, light with colors, ozone toggle, heater, setpoint, datetime schedules) are fully implemented. Manual mode switches (Manual Ozone / Manual Heating) are disabled due to an unresolved byte 13 encoding anomaly — Ozone and Heater switches are always available instead. *Note: Verified via unit tests. Any community live testing is highly appreciated!* |
| **Joyonway P23B32** | PB554 (Colour) | 38400 8N1 | ✅ Supported | **Supported:** P23 family adapter. All read and write commands (independent single-speed pumps, blower, light, heater, setpoint, ozone, datetime schedules) are fully implemented. *Note: Verified via unit tests. Any community live testing is highly appreciated!* |
| **Joyonway P25B37** | PB554 (Colour) | 38400 8N1 | ✅ Supported | **Supported:** Shares the P25 family broadcast layout, but utilizes discrete light controls and a variant command context byte. 80 % implemented and tested. |
| **Joyonway P25B85** | PB554 (Colour) | 38400 8N1 | ✅ Supported | **Verified Reference Case:** 100% of read and write commands (pumps, blower, light, heater, setpoint, ozone, datetime schedules) are fully implemented and tested. |
| **Joyonway P69B133** | PB562/PB563/PB565 | 38400 8N1 | ⏳ High Effort | **High Effort:** Advanced high-performance controller supporting up to four pumps. Uses a completely distinct framing structure, packet layout, timing boundaries, and command builder. |

### Verified Reference Configuration

For a detailed, step-by-step guide on how to wire the RS485 bridge and configure the adapter software for the reference model, see the [Joyonway P25B85 Setup Guide](docs/p25b85_setup.md).

## Features

- **Current temperature** monitoring (°C)
- **Setpoint temperature** monitoring (°C)
- **Thermostat control** (10°C to 40°C) with fast debounced slider writes, supporting HVAC modes (`HEAT`/`OFF`) to enable/disable the heater directly
- **Jets/pumps control** — supports speed percentage control (0% / 50% / 100%) for dual-speed pumps (e.g. P25B85) or standard ON/OFF controls for models with independent single-speed pumps (e.g. P20B29, P23B32)
- **Manual ozone** switch (CONFIG category) to toggle between Auto and Manual ozone mode, unlocking the **Ozone** ON/OFF switch
- **Manual heating** switch (CONFIG category) to toggle between Auto and Manual heating mode, unlocking the **Heating** ON/OFF switch
- **Light** on/off control
- **Blower (air bubbler, optional hardware)** on/off
- **Heat schedule** — 2 time slots with begin/end times and enable/disable
- **Filter schedule** — 2 time slots with begin/end times and enable/disable
- **Auto-sync clock** switch (CONFIG category) to automatically align the spa's internal clock when drift exceeds 30 seconds
- **Status sensor** — off / standby / circulation / heating / ozone (with dynamic icons)
- **Jets sensor** — off / low / high
- **Persistent TCP connection** — real-time state updates (~1–2 s), automatic reconnect with exponential backoff
- **Optimistic UI** — writable entities show immediate feedback; snap back if the spa reports a different state
- **Math-correct CRC-32 generation** — all commands are built dynamically using a reverse-engineered CRC-32 algorithm (standard polynomial `0x04C11DB7` with 32-bit word-swap, detailed in [protocol.md](docs/protocol.md)), preventing potential invalid CRC hazards
- **Bus-safe pacing & serialization** — write commands are paced relative to the RS485 sync frame to avoid bus collisions, managed via a serialized and coalesced intent queue
- Fully local, no cloud, no internet
- English, French, German, and Polish UI translations

## Installation

### Via Home Assistant Marketplace (recommended)

Starting with Home Assistant 2026.11, the built-in **Marketplace** replaces HACS (no separate store installation or GitHub account required):

1. Open **Settings → Marketplace** in Home Assistant (and accept the community code notice on first use)
2. Search for **Joyonway Spa** and select it
3. Click **Install** and confirm the installation
4. Restart Home Assistant if prompted
5. Go to **Settings → Devices & Services → Add integration** and search for **Joyonway Spa**

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=alexbde&repository=ha-joyonway&category=integration)

> **ℹ️ Legacy HACS (Home Assistant 2026.1 – 2026.10):** On versions prior to 2026.11, open **HACS**, search for **Joyonway Spa**, click **⋮ → Download**, restart Home Assistant, and add the integration under **Settings → Devices & Services**. Existing HACS installations migrate to the Marketplace automatically when upgrading to 2026.11+.

### Manual

1. Copy `custom_components/joyonway/` into your HA `config/custom_components/` folder
2. Restart Home Assistant
3. Add the integration via the UI

## Configuration

Once installed, go to **Settings → Devices & Services → Add integration** and search for **Joyonway Spa**.

| Field | Value |
|-------|-------|
| IP address | The IP of your RS485 bridge on the local network |
| TCP port | Bridge listening port (typically `8899`) |

The integration performs a TCP connection test before saving.

> **⚠️ Connection note:** The Elfin EW11 supports up to 4 simultaneous TCP connections. Home Assistant uses one; you can still use debug/capture tools in parallel.

## Entities

The integration exposes entities grouped under the standard Home Assistant device cards:

### Controls

| Entity | Platform | Description |
|---|---|---|
| **Thermostat** | Climate | User setpoint and requested mode (`HEAT`/`OFF`) |
| **Jets** | Fan | Jets / pump speed control |
| **Heating** | Switch | Heating manual ON/OFF (available when **Manual heating** is ON) |
| **Ozone** | Switch | Ozone ON/OFF (available when **Manual ozone** is ON) |
| **Light** | Light | Light ON/OFF control with preset effects and color picker (if supported by model) |
| **Blower** | Switch | Air blower / air bubbler ON/OFF (optional hardware) |

### Sensors

| Entity | Description |
|---|---|
| **Current temperature** | Current water temp in °C |
| **Setpoint temperature** | Current target temperature in °C |
| **Heating element active** (Binary Sensor) | Controller feedback that the heating element relay is active |
| **Status** | Current operational status (`off`, `standby`, `circulation`, `heating`, `ozone`) with dynamic icons |
| **Jets** | Current jets speed state (`off`, `low`, `high`) |

### Configuration

These entities allow managing the schedules and operating modes of the spa:

| Entity | Platform | Description |
|---|---|---|
| **Manual ozone** | Switch | Toggle Ozone Mode between Auto and Manual |
| **Manual heating** | Switch | Toggle Heating Mode between Auto and Manual |
| **Auto-sync clock** | Switch | Enable/disable automatic clock sync |
| **Heat slot 1/2** | Switch | Enable/disable heating schedule slots |
| **Filter slot 1/2** | Switch | Enable/disable filtration schedule slots |
| **Heat slot 1/2 begin/end** | Time | Heating schedule start and end times (HH:MM) |
| **Filter slot 1/2 begin/end** | Time | Filtration schedule start and end times (HH:MM) |

### Diagnostics

These sensors monitor connection health and expose raw registers for advanced troubleshooting:

| Entity | Platform | Description |
|---|---|---|
| **RS485 bridge** | Binary Sensor | Strict TCP connectivity to the IP bridge (enabled by default) |
| **Date & time** | Sensor | Controller internal date/time as a timestamp sensor (disabled by default) |
| **Heater byte (raw)** | Sensor | Raw byte 14 value shown as hex (e.g. `0x40`, disabled by default) |
| **Jets byte (raw)** | Sensor | Raw byte 12 value shown as hex (e.g. `0x00`, disabled by default) |
| **Ozone mode byte (raw)** | Sensor | Raw byte 13 value shown as hex (e.g. `0x80`, disabled by default) |
| **Activity byte (raw)** | Sensor | Raw byte 28 value shown as hex (e.g. `0x08`, disabled by default) |
| **Light/cycle byte (raw)** | Sensor | Raw byte 17 value shown as hex (e.g. `0x80`, disabled by default) |
| **Frame length** | Sensor | Logical post-unescape frame length in bytes (disabled by default) |
| **Unmapped bytes hash** | Sensor | MD5 fingerprint hash of all unmapped broadcast registers (disabled by default) |

## Contributions & Development

This integration is built as a collaborative community-oriented project! We welcome all contributions, whether it is reverse-engineering new controller models, submitting bug fixes, or improving translations.

For guidelines on setting up your development environment, running unit/simulation tests, reverse-engineering raw telemetry, or understanding the internal architecture, please see the [Contribution & Developer Guide](CONTRIBUTING.md).

## Related Projects

- **[ha-joyonway-p23b32](https://github.com/KnapTheBuilder/ha-joyonway-p23b32)** — HA integration for the P23B32 controller (by christopheknap)
- **[joyonway-frame-analyzer](https://github.com/KnapTheBuilder/joyonway-frame-analyzer)** — Browser-based frame analysis tool for all Joyonway models

## Credits

| Contributor                                                  | Contribution                                                                                     |
|--------------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| **[c0mpleX](https://community.home-assistant.io/u/c0mplex)** | Frame samples and community discussion                                                           |
| **[christopheknap](https://github.com/KnapTheBuilder)**      | P23B32 HACS integration, command frame captures, frame analyzer tool                             |
| **[felixwe710](https://github.com/felixwe710)**              | Controller board v1.6 broadcast frame (`0x06`) enabling lenient board version matching          |
| **[Gaet78](https://community.home-assistant.io/u/gaet78)**   | P69B133 integration                                                                              |
| **[gordontervit](https://github.com/gordontervit)**          | P25B85 board v1.5 broadcast frame (`0x05`), `0x00` heater byte offset and color light findings  |
| **[KDy](https://community.home-assistant.io/u/kdy)**         | Baud rate discovery (oscilloscope), initial P25B85 byte map, pseudo-escape mechanism, CRC safety warning, RS485 bus sync/collision avoidance discovery, HA startup bootstrap timeout report and fix |
| **[sergiu.balota](https://community.home-assistant.io/u/sergiu.balota)** | P20B29 broadcast signature variant (`0x06`) and heater state check fix |
| **[svmdevelopment](https://github.com/svmdevelopment)**      | P23B32 escaped broadcast captures leading to universal full-frame unescaping                    |
| **[tprommi](https://github.com/tprommi)**                    | P25B37 light/jets command captures, background reader/reconnect tasks, `hvac_mode` support in `climate.set_temperature`, native climate temperature API migration |
| **[Yannickt26](https://community.home-assistant.io/u/yannickt26)** | Initial P20B29 control script and schedule unescaping analysis |

## Disclaimer

This project is **not affiliated with, endorsed by, or connected to Joyonway, Home Deluxe, or any of their subsidiaries or affiliates**. "Joyonway", "Home Deluxe", "White Marble", model numbers (P25B85, PB554, etc.), and any associated logos or product names are trademarks or registered trademarks of their respective owners. All product names, brand names, and images are used solely for identification and compatibility purposes.

This software is provided as-is, without warranty. **Use at your own risk.** The authors accept no liability for any damage to hardware, property, or persons resulting from the use of this integration.

## License

This project is released under the [MIT License](LICENSE).

<div align="center">

**Made for the Home Assistant community. 🧖‍♂️**

</div>
