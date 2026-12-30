# bq Edison 3 Mini — Linux Post-Install Suite (antiX & Debian + IceWM)

[![Hardware](https://img.shields.io/badge/Hardware-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#verified-hardware-compatibility-matrix)
[![Distro](https://img.shields.io/badge/Distro-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#quick-installation)
[![Kernel](https://img.shields.io/badge/Linux%20Kernel-6.x%20x86__64%20UEFI-f59e0b?style=flat-square)](#the-goodix-gt9271-i2c-gpio-fix)
[![i18n](https://img.shields.io/badge/Languages-EN%20%7C%20ES%20%7C%20FR%20%7C%20ZH%20%7C%20JA-8b5cf6?style=flat-square)](#multi-language-support-i18n)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

> **Device-specific post-installation hardware enablement and touch UX suite for the _bq Edison 3 Mini_ tablet (Intel Atom Z3735F Bay Trail, 64-bit UEFI, 1 GB RAM, 16 GB eMMC) running antiX Linux or Debian with IceWM.**

Turns a neglected Bay Trail tablet with a notoriously broken Goodix touchscreen, inverted accelerometer, and desktop-oriented UI into a **rock-solid, responsive, touch-first Linux tablet** — with **zero out-of-tree kernel modules** and full **5-language support** (English default, plus Spanish, French, Chinese, and Japanese).

---

## Table of Contents

- [Verified Hardware Compatibility Matrix](#verified-hardware-compatibility-matrix)
- [Key Features](#key-features)
- [The Goodix GT9271 `i2c-gpio` Fix](#the-goodix-gt9271-i2c-gpio-fix)
- [Screenshots](#screenshots)
- [Quick Installation](#quick-installation)
- [Touch Gestures & Smooth Scroll](#touch-gestures--smooth-scroll)
- [Multi-Language Support (i18n)](#multi-language-support-i18n)
- [Repository Structure](#repository-structure)
- [Troubleshooting & Rollback](#troubleshooting--rollback)
- [License](#license)

---

## Verified Hardware Compatibility Matrix

> **Important:** This repository targets the **bq Edison 3 Mini** specifically (ACPI table structure, GPIO pin offsets on `INT33FC:00/01/02`, IO-APIC IRQ `0x44`, and `INVN6500` orientation calibration are board-specific). Do **not** blindly flash `acpi/ssdt_goodix_i2cgpio.dsl` onto a different Bay Trail tablet without verifying its DSDT first.

Every component below has been tested and verified on **antiX 26.1 (Debian 13 Trixie base, Linux `6.6.139-antix.1-amd64-smp`, `runit`, `IceWM 4.1.0`, `zzzFM`)**:

| Component | Hardware / Chipset | ACPI / Bus / Driver | Status | Notes |
| :--- | :--- | :--- | :---: | :--- |
| **SoC / CPU** | Intel Atom Z3735F (Bay Trail, 4C @ 1.33–1.83 GHz) | `x86_64` 64-bit UEFI | ✅ Verified | `intel_idle.max_cstate=1 processor.max_cstate=1` prevents Bay Trail freeze |
| **RAM / Swap** | 1 GB DDR3L (867 MiB usable) | `zram` (`lz4`) | ✅ Verified | ~200–250 MiB idle RAM with IceWM + Conky + OSD |
| **GPU / Display** | Intel HD Graphics Gen7 (Bay Trail) 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ Verified | Native landscape from ms 0 via `10-edison-display.conf`; Cairo renderer for GTK4/WebKitGTK |
| **Touchscreen** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10-point) | `GDIX1001` @ `0x14` via **`i2c-gpio` (`LOON0005`)** on `GPO0` pins 84/85, `GPO1:26` RST, `GPO2:3` IRQ 68 | ✅ Verified | **100% stable** (`500/500` stress reads, 2,600+ touch IRQs, 0 errors); replaces buggy `80860F41:03` |
| **Accelerometer / Gyro** | InvenSense MPU6050 / `INVN6500` 6-axis IMU | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ Verified | Calibrated 4-way auto-rotation + smooth fullscreen rotation overlay |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ Verified | Full ConnMan + `/proc/net/wireless` signal monitoring in Conky |
| **Audio** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire | ✅ Verified | Auto-routes internal speakers (`Audio Interno`) instead of unplugged HDMI |
| **Physical Buttons** | Volume Up (`115`), Volume Down (`114`), Power | `gpio-keys` (`INTCFD9:00`) + `axp20x-pek` | ✅ Verified | Direct `evdev` listener in `edison-power-osd.py` with live Volume OSD pill |
| **PMIC / Battery / Charger** | X-Powers **AXP288** PMIC (`INT33F4:00` @ `0x34`) | `axp288_fuel_gauge`, `axp288_charger`, `axp288_adc` | ✅ Verified | Real-time `%`, voltage (`V`), current (`mA`), plug/unplug OSD & low-voltage alerts |
| **Storage & USB OTG** | 16 GB eMMC + MicroSD slot + Micro-USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ Verified | Plug-and-play automount for FAT32, exFAT, NTFS, ext4 |
| **Phantom Touch Device** | Disabled FocalTech entry in stock BIOS (`FTSC1000:00`) | Blacklisted `i2c_hid_acpi` / `i2c_hid` | ✅ Neutralized | Prevents bus/IRQ/reset GPIO collisions with Goodix GT9271 |

---

## Key Features

- **Permanent Goodix GT9271 Freeze Fix (`i2c-gpio` ACPI Override):** Eliminates the infamous Bay Trail `80860F41:03` `lost arbitration` / `controller timed out (-110)` / `-121` touchscreen lockups permanently using mainline Linux's built-in `i2c-gpio` driver (`LOON0005`).
- **Windows-Style Touch Controller (`touch-gestures.py`):** Uses `EVIOCGRAB` + `/dev/uinput` (`Edison Touch Mouse`) to deliver:
  - Short tap → clean click / select
  - Double tap → open file / folder / app
  - Touch & drag on empty space → rubber-band multi-selection
  - Touch & drag on icons → smooth move
  - Long-press still (480 ms) → pure right-click (keeps multi-selection & context menu open)
  - 2-finger swipe (vertical & horizontal) → **silky-smooth high-resolution (`REL_WHEEL_HI_RES`) scrolling** with **live Natural / Normal direction toggle**
  - 2-finger quick tap → instant right-click
- **Crash-Free 4-Way Auto-Rotation with Transition Overlay (`tablet-autorotate.sh` + `edison-rotate-overlay.py`):**
  - Displays a sleek fullscreen dark-slate rotation splash with animated dual-arrow tablet icon to completely hide `xrandr` / `zzzFM` / `Conky` redraws (zero ghost wallpaper flash).
  - Gracefully stops & restarts `zzzfm --desktop` around `xrandr --rotate` to prevent the known GTK3/zzzFM segfault on screen resize.
  - Preserves solid-color backgrounds (`xprop -root -remove _XROOTPMAP_ID`) and automatically applies **Zoom (`wallpaper_mode=4` / `feh --bg-fill`)** so image wallpapers fill the full screen height in vertical portrait mode without black bars or stretching.
- **Touch-First IceWM & Floating Keyboard (`onboard-control.sh`):**
  - Single-tap Start Menu submenus (`MenuMouseTracking=0`).
  - Custom dark `EdisonTouch` Onboard keyboard theme with docked bottom, **transparent full-width docked**, centered floating, and 4-corner floating modes.
- **Unified Power, Volume & Low-Voltage Warning OSD (`edison-power-osd.py`):**
  - Dynamic battery `%` taskbar tray icon.
  - Animated charger plug/unplug and physical Volume Up/Down pills.
  - **Low-battery voltage alerts** at ≤ 15% (`< 3.60 V`, amber) and ≤ 10% (`< 3.52 V`, red critical) warning about potential AXP288 LDO dropout on touch/Wi-Fi.
- **5-Language Internationalization (i18n):** Defaults to **English (`en`)** with complete translations for **Spanish (`es`)**, **French (`fr`)**, **Chinese (`zh`)**, and **Japanese (`ja`)**, switchable on the fly via the Touch Settings dialog.

---

## The Goodix GT9271 `i2c-gpio` Fix

### Root Cause
On the bq Edison 3 Mini, the Goodix GT9271 touchscreen (`0x14`) is physically wired to Bay Trail **I2C4 (`80860F41:03`, pads `SIO_I2C3_DATA` = `GPO0:84` and `SIO_I2C3_CLK` = `GPO0:85`)**. Across multiple Linux distributions (Zorin OS, Debian, antiX), the hardware `i2c_designware` controller drops communication after only a handful of transfers with:

```text
Goodix-TS i2c-GDIX1001:01: Error reading 10 bytes from 0x814e: -121
i2c_designware 80860F41:03: i2c_dw_handle_tx_abort: lost arbitration
i2c_designware 80860F41:03: controller timed out
```

Even with custom ACPI `SSCN`/`FMCN` timings (`SDA_HOLD = 560 ns`), disabled runtime PM, and `max_cstate=1`, the Bay Trail DesignWare hardware block still fails under rapid I2C reads (failing at iteration 5 of 300 in direct `I2C_RDWR` stress tests).

### Solution
Our ACPI SSDT override ([`acpi/ssdt_goodix_i2cgpio.dsl`](acpi/ssdt_goodix_i2cgpio.dsl)):
1. Declares an ACPI **`i2c-gpio`** bus (`_HID = "LOON0005"`, supported natively in mainline Linux 6.x) directly on **`\_SB.GPO0` pins `84` (SDA) and `85` (SCL)**, preserving the board's internal **2 kΩ pull-ups** (`PullDefault`) and using gpiolib open-drain emulation (`delay-us = 6`).
2. Attaches `GDIX1001` (`0x14`, IO-APIC IRQ `0x44` Edge/ActiveLow, Reset `GPO1:0x1A`, Int `GPO2:0x03`) directly under `\_SB.IGP4`.
3. Unbinds the faulty `80860F41:03` hardware block via [`config/udev/99-baytrail-i2c-nopm.rules`](config/udev/99-baytrail-i2c-nopm.rules) and blacklists `i2c_hid` so the phantom `FTSC1000:00` BIOS entry never collides.

**Result:** `500 / 500` back-to-back `I2C_RDWR` reads in `1.50 s` (`3.01 ms/xfer`) with **0 errors**, zero freezes, and zero out-of-tree kernel modules to maintain across kernel updates.

---

## Screenshots

![Landscape desktop with touch shortcuts and Conky Battery/Wi-Fi/System widget](docs/screenshots/01-desktop-landscape.png)
*Figure 1 — Native 1280×800 landscape desktop on antiX + IceWM with touch shortcuts, taskbar battery indicator, and live Conky Battery/Wi-Fi/System widget.*

![Portrait desktop after automatic 90-degree screen rotation](docs/screenshots/02-desktop-portrait.png)
*Figure 2 — 800×1280 portrait mode after automatic accelerometer rotation: desktop icons, Conky top-right anchoring, and touch gestures remain intact with zero crashes.*

![Fullscreen animated rotation transition overlay](docs/screenshots/03-rotate-overlay.png)
*Figure 3 — Fullscreen animated rotation splash overlay (`edison-rotate-overlay.py`) that smoothly hides `xrandr` and desktop redraws during orientation changes.*

![Touch & Language settings dialog](docs/screenshots/04-touch-settings.png)
*Figure 4 — Touch & Interface Settings (`edison-touch-settings.sh`) for 1-tap switching between Natural/Normal 2-finger smooth scroll and 5 UI languages (EN, ES, FR, ZH, JA).*

![Custom dark floating touch keyboard](docs/screenshots/05-floating-keyboard.png)
*Figure 5 — Custom dark `EdisonTouch` Onboard keyboard supporting docked, transparent full-width, centered floating, and 4-corner draggable modes.*

![Animated charger connected OSD pill](docs/screenshots/06-power-osd-pill.png)
*Figure 6 — Live GTK3/Cairo animated OSD pill triggered on charger connection/disconnection with real-time AXP288 battery percentage and voltage.*

![Hardware Volume Up/Down OSD pill](docs/screenshots/07-volume-osd-pill.png)
*Figure 7 — Physical Volume Up/Down button (`gpio-keys`) OSD pill controlling PipeWire internal speakers directly.*

![Low battery voltage stability warning pill](docs/screenshots/08-low-battery-warning.png)
*Figure 8 — Automatic low-battery warning pill below 15% (≤ 3.60 V) alerting users before AXP288 LDO dropout can affect Wi-Fi or peripherals.*

![Pre-boot HD off-mode charging screen](docs/screenshots/09-charge-mode-active.png)
*Figure 9 — Optional pre-boot HD off-mode charging animation rendered on framebuffer when plugging in the charger while powered off.*

![Pre-boot charging idle standby screen](docs/screenshots/10-charge-mode-idle.png)
*Figure 10 — Dimmed idle standby screen after 14 seconds during off-mode charging, waking cleanly when pressing physical volume buttons.*

![Lightweight GNOME Web browser with native AdBlock](docs/screenshots/11-web-ligero-adblock.png)
*Figure 11 — Lightweight GNOME Web (`web-ligero`) configured with Cairo rendering for Bay Trail Gen7 graphics and native EasyList ad blocking.*

---

## Quick Installation

1. Install **antiX Linux** (recommended: 64-bit full/base with `IceWM` + `zzzFM`) or **Debian** with **IceWM** on your bq Edison 3 Mini.
2. Clone this repository and run `install.sh` as root:

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh
```

### Installer Options

```bash
# Default interactive install (English UI, Natural 2-finger scroll)
sudo ./install.sh

# Non-interactive install in Spanish with Normal scroll and optional extras
sudo ./install.sh --lang=es --scroll=normal --with-extras --yes

# Available languages: en (default), es, fr, zh, ja
sudo ./install.sh --lang=fr --yes
```

3. **Important:** After installation completes, perform a **full cold power-off (wait ~5 seconds)** and power back on so GRUB loads `/boot/acpi_goodix.cpio` and the Goodix GT9271 power rail resets cleanly.

### Verify Installation After Reboot

```bash
# Confirm i2c-gpio (LOON0005) and Goodix GT9271 loaded cleanly
dmesg | grep -iE "LOON0005|i2c-gpio|Goodix"
# Expected:
#   i2c-gpio LOON0005:00: using lines 596 (SDA) and 597 (SCL)
#   Goodix-TS i2c-GDIX1001:01: ID 9271, version: 1040
```

---

## Touch Gestures & Smooth Scroll

| Gesture | Action |
| :--- | :--- |
| **Short tap** | Left-click / select icon or menu item |
| **Double tap** | Double-click / open file, folder, or app |
| **Touch + drag (empty area)** | Rubber-band multi-selection rectangle |
| **Touch + drag (on icon/selection)** | Drag and move selected items |
| **Long press still (≥ 480 ms)** | Pure right-click (preserves selection & keeps context menu open) |
| **2-finger swipe (up/down/left/right)** | Smooth high-resolution scrolling (`REL_WHEEL_HI_RES` + `REL_WHEEL`) |
| **2-finger quick tap (≤ 300 ms)** | Instant right-click |

### Switching Scroll Direction (Natural vs. Normal)
Changes apply **immediately** without restarting:
- **GUI:** Open **Touch & Interface Settings** (`edison-touch-settings.sh`) from the IceWM toolbar or Keyboard Options menu.
- **CLI:**
  ```bash
  edison-touch-settings.sh natural   # Smartphone style (default)
  edison-touch-settings.sh normal    # Classic scrollbar direction
  ```

---

## Multi-Language Support (i18n)

All scripts, OSD pills, Conky labels, keyboard menus, and the rotation overlay default to **English (`en`)** and include full built-in translations for:

| Code | Language |
| :---: | :--- |
| `en` | **English** *(Default)* |
| `es` | Español |
| `fr` | Français |
| `zh` | 中文 (简体) |
| `ja` | 日本語 |

Language resolution order:
1. `EDISON_LANG` environment variable (e.g., `EDISON_LANG=ja edison-touch-settings.sh`)
2. `~/.config/edison-touch/lang` (user preference — switchable live via `edison-touch-settings.sh`)
3. `/etc/edison-touch/lang` (system-wide default)
4. System locale (`$LC_ALL` / `$LC_MESSAGES` / `$LANG`)
5. Fallback: **`en`**

*(For Chinese and Japanese rendering, install a CJK font such as `fonts-wqy-microhei` or `fonts-noto-cjk`.)*

---

## Repository Structure

```text
bq-edison-3-mini-linux/
├── install.sh                              # Modular post-install script (en/es/fr/zh/ja)
├── acpi/
│   └── ssdt_goodix_i2cgpio.dsl             # ACPI SSDT override (LOON0005 i2c-gpio -> GT9271)
├── config/
│   ├── conky/conkyrc                       # Localized Battery + Wi-Fi + System desktop widget
│   ├── icewm/prefoverride                  # Single-tap IceWM submenus & touch tweaks
│   ├── modprobe/blacklist-ftsc-i2c-hid.conf# Neutralize phantom BIOS FTSC1000:00 device
│   ├── onboard/EdisonTouch.{theme,colors}  # Custom dark touch keyboard theme
│   ├── udev/99-baytrail-i2c-nopm.rules     # Unbind faulty 80860F41:03 & disable I2C runtime PM
│   └── xorg/10-edison-display.conf         # Native landscape DSI-1 rotation at Xorg start
├── i18n/
│   ├── edison_i18n.py                      # Shared Python translation catalog (en/es/fr/zh/ja)
│   └── edison-i18n.sh                      # Shared Bash translation catalog (en/es/fr/zh/ja)
├── scripts/
│   ├── touch-gestures.py                   # Smooth HI_RES scroll + Windows-style touch controller
│   ├── tablet-autorotate.sh                # 4-way INVN6500 auto-rotate + zzzFM crash protection
│   ├── tablet-rotate-next.sh               # Manual 90° rotation helper
│   ├── edison-rotate-overlay.py            # Fullscreen animated rotation transition screen
│   ├── edison-power-osd.py                 # Tray %, charger, physical volume & low-battery OSD
│   ├── edison-volume.sh                    # PipeWire/ALSA internal speaker routing helper
│   ├── edison-status-info.sh               # AXP288 & RTL8723BS status probe for Conky
│   ├── edison-touch-settings.sh            # Scroll mode (Natural/Normal) & Language switcher UI
│   ├── onboard-control.sh                  # Floating / docked / transparent keyboard manager
│   └── web-ligero                          # Bay Trail Cairo + AdBlock wrapper for GNOME Web
└── docs/
    └── screenshots/                        # Sanitized single-column documentation screenshots
```

---

## Troubleshooting & Rollback

- **Touchscreen unresponsive right after install:** Remember a **cold power-off (~5 seconds)** is required the first time so GRUB loads `/boot/acpi_goodix.cpio` and resets the GT9271 power rail.
- **Unstable Wi-Fi or peripherals below 15% battery:** On aged Li-Po cells, voltage drops below `3.55 V` under load, approaching the AXP288 3.3 V LDO dropout threshold. Plug in a 5 V / 2 A charger when the amber/red battery warning pill appears.
- **Manual rollback of the ACPI override:**
  ```bash
  sudo rm -f /boot/acpi_goodix.cpio /etc/udev/rules.d/99-baytrail-i2c-nopm.rules /etc/modules-load.d/edison-touch.conf
  sudo cp /etc/default/grub.edison.bak /etc/default/grub
  sudo update-grub
  ```

---

## License

Released under the [MIT License](LICENSE).
