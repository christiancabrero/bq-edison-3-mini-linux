<p align="center">
  <strong>English</strong> |
  <a href="README.es.md">Español</a> |
  <a href="README.fr.md">Français</a> |
  <a href="README.ja.md">日本語</a> |
  <a href="README.zh.md">中文 (简体)</a>
</p>

# bq Edison 3 Mini
## Linux Post-Install Suite (antiX & Debian + IceWM)

[![Hardware](https://img.shields.io/badge/Hardware-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#verified-hardware-compatibility-matrix)
[![Distro](https://img.shields.io/badge/Distro-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#quick-installation)
[![Kernel](https://img.shields.io/badge/Modern%20Linux%20Kernel-6.x%20Rock--Solid-f59e0b?style=flat-square)](#why-a-modern-linux-6x-kernel)
[![i18n](https://img.shields.io/badge/Languages-EN%20%7C%20ES%20%7C%20FR%20%7C%20JA%20%7C%20ZH-8b5cf6?style=flat-square)](#multi-language-support-i18n)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

> **Device-specific post-installation suite built to permanently solve the notorious _touchscreen panel (Goodix GT9271)_, _gyroscope/accelerometer (INVN6500)_, and _Wi-Fi (Realtek RTL8723BS)_ issues on the _bq Edison 3 Mini_ (Intel Atom Z3735F Bay Trail, 64-bit UEFI, 1 GB RAM, 16 GB eMMC) running antiX or Debian with IceWM — powered by a modern Linux 6.x kernel for rock-solid daily stability.**

---

## Why This Project Exists

Installing standard Linux on a **bq Edison 3 Mini** almost always runs into three show-stopping hardware bugs:

1. **Frozen / Unresponsive Touchscreen (`Goodix GT9271`):** The stock BIOS exposes a phantom FocalTech (`FTSC1000:00`) device while hiding Goodix (`GDIX1001`), and Bay Trail's hardware `i2c_designware` controller (`80860F41:03`) drops communication with `-121` / `lost arbitration` / `controller timed out (-110)` after a few touches across all distros. **Fixed permanently** by routing `GDIX1001` through mainline Linux's built-in **`i2c-gpio` (`LOON0005`)** ACPI override (`500/500` stress reads, `2,600+` real touch IRQs, **0 errors**).
2. **Inverted / Broken Gyroscope & Crashes on Rotation (`INVN6500` / MPU6050):** Stock Linux boots portrait-rotated, maps accelerometer axes backwards, and causes `zzzFM` desktop crashes + ghost wallpaper flashes on `xrandr --rotate`. **Fixed permanently** with 4-way calibrated `iio-sensor-proxy` rotation, a fullscreen animated transition overlay, crash-safe `zzzFM` + `Conky` reload, and height-filling portrait wallpapers (`Zoom` / `--bg-fill`).
3. **Unstable Wi-Fi (`Realtek RTL8723BS`) & Low-Voltage Dropouts:** Bay Trail C-states and aged battery voltage sags (< 15% / < 3.60 V) trigger `r8723bs` drops and peripheral lockups, while `r8723bs` lacks full `nl80211` reporting. **Fixed permanently** with `intel_idle.max_cstate=1 processor.max_cstate=1`, ConnMan + `/proc/net/wireless` live signal telemetry, and automatic low/critical voltage on-screen warnings.

### Why a Modern Linux 6.x Kernel?

This suite is specifically engineered and verified on a **modern Linux 6.x kernel** (`6.6.139-antix.1-amd64-smp` / Debian 13 Trixie base) to achieve **rock-solid stability** with **zero out-of-tree kernel modules**:
- Native ACPI **`LOON0005`** matching in mainline `i2c-gpio.ko` (enables the software bit-banged Goodix touchscreen fix directly from GRUB ACPI initrd).
- Mature mainline **`goodix_ts`**, **`r8723bs`** SDIO Wi-Fi, **`sof-audio-acpi-intel-byt`** + `rt5640` audio, **`inv-mpu6050-i2c`** IMU, and **`axp288`** PMIC/fuel-gauge/charger drivers.
- Full **`REL_WHEEL_HI_RES`** high-resolution smooth scrolling support in `/dev/uinput` and `libinput`.

> **Ready-to-boot Live ISO available:** Want everything pre-configured out of the box (Touch theme, Bluetooth, OV2680 Front Camera, Camera App, orientation wallpapers)? See the companion distribution repository **[christiancabrero/antix-touch](https://github.com/christiancabrero/antix-touch)**!

---

## Verified Hardware Compatibility Matrix

> **Device-Specific Notice:** ACPI paths, GPIO pin numbers (`INT33FC:00/01/02`), IO-APIC IRQ `0x44`, and accelerometer orientation matrices in this repository are **specific to the bq Edison 3 Mini**. Verify your DSDT before reusing `acpi/ssdt_goodix_i2cgpio.dsl` on other Bay Trail hardware.

| Component | Hardware / Chipset | ACPI / Bus / Linux 6.x Driver | Status | Verified Details |
| :--- | :--- | :--- | :---: | :--- |
| **SoC / CPU** | Intel Atom Z3735F (Bay Trail, 4C @ 1.33–1.83 GHz) | `x86_64` 64-bit UEFI | ✅ Verified | `intel_idle.max_cstate=1 processor.max_cstate=1` prevents Bay Trail freezes |
| **RAM / Swap** | 1 GB DDR3L (867 MiB usable) | `zram` (`lz4`) | ✅ Verified | ~200–250 MiB idle RAM with IceWM + Conky + OSD |
| **GPU / Display** | Intel HD Graphics Gen7 (Bay Trail) 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ Verified | Native landscape from ms 0 (`10-edison-display.conf`); Cairo renderer for GTK4/WebKitGTK |
| **Touchscreen** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10-point) | `GDIX1001` @ `0x14` via **`i2c-gpio` (`LOON0005`)** on `GPO0` pins 84/85, `GPO1:26` RST, `GPO2:3` IRQ 68 | ✅ Verified | **Rock-solid** (`500/500` stress reads, 2,600+ touch IRQs, 0 errors); bypasses faulty `80860F41:03` |
| **Gyroscope / Accel** | InvenSense MPU6050 / `INVN6500` 6-axis IMU | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ Verified | 4-way calibrated auto-rotation + 1-tap taskbar **Rotation Lock** toggle + animated transition overlay + orientation wallpapers |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ Verified | Stable connection, custom white 4-arc segmented taskbar icon (dimmed on disconnect/no ping) & Conky signal widget |
| **Bluetooth & A2DP** | **Realtek RTL8723BS** (`OBDA8723` on `/dev/ttyS1`) | `rtk_hciattach` (`-O0`, H5) + `linux-firmware` + BlueZ + `blueman-manager` + WirePlumber A2DP | ✅ Verified | Full scanning/pairing, crisp white taskbar icon (`ᛒ` / `•ᛒ•`), and **automatic A2DP audio routing** to external BT speakers/headsets |
| **Audio** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire + WirePlumber priority rules | ✅ Verified | Stable Bay Trail SOF buffering, **Bluetooth A2DP > Internal Speakers > HDMI** auto-routing, soft warm volume feedback tone on physical & virtual controls |
| **Physical Buttons** | Volume Up (`115`), Volume Down (`114`), Power | `gpio-keys` (`INTCFD9:00`) + `axp20x-pek` | ✅ Verified | Direct `evdev` listener in `edison-power-osd.py` with animated Volume OSD pill & soft low-frequency feedback tap |
| **PMIC / Battery** | X-Powers **AXP288** (`INT33F4:00` @ `0x34`) | `axp288_fuel_gauge`, `axp288_charger`, `axp288_adc` | ✅ Verified | Clean text-only taskbar `%` matching clock font, `V`/`mA` telemetry, plug/unplug OSD & low-voltage alerts |
| **Storage / OTG** | 16 GB eMMC + MicroSD + Micro-USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ Verified | Plug-and-play automount for FAT32, exFAT, NTFS, ext4 |
| **Cameras (Dual MIPI)** | **Front `OV2680`** (2 MP @ `I2C2:0x36`, `CsiPort=0`, 1 lane) + **Rear `OV5648`** (5 MP @ `I2C3:0x36`, `CsiPort=1`, 2 lanes) + USB OTG | `staging/atomisp` + `ov2680` + GPL-2.0 `ov5648_edison.ko` + `acpi/ssdt_edison_cam.dsl` + `shisp_2400b0_v21.bin` | ✅ **Both Verified** | **Both Front 2 MP & Rear 5 MP MIPI cameras verified live** (photo, MP4 video, live camera switching in `edison-camera-app.py`, CLI `edison-cam-front.sh` / `edison-cam-rear.sh`) + USB OTG webcams |
| **Phantom Touch** | Stock BIOS `FTSC1000:00` entry | Blacklisted `i2c_hid_acpi` / `i2c_hid` | ✅ Neutralized | Prevents bus/IRQ/reset GPIO conflicts with Goodix GT9271 |

---

## Screenshots

![Landscape desktop with touch shortcuts and Conky Battery/Wi-Fi/System widget](docs/screenshots/01-desktop-landscape.png)
*Figure 1 — Native 1280×800 landscape desktop on antiX + IceWM with touch shortcuts, taskbar battery `%`, and live Conky Battery/Wi-Fi/System widget.*

![Portrait desktop after automatic 90-degree screen rotation](docs/screenshots/02-desktop-portrait.png)
*Figure 2 — 800×1280 portrait mode after automatic gyroscope rotation: desktop icons, Conky top-right alignment, and touch gestures stay intact with zero crashes.*

![Fullscreen animated rotation transition overlay](docs/screenshots/03-rotate-overlay.png)
*Figure 3 — Fullscreen animated rotation splash overlay (`edison-rotate-overlay.py`) hiding `xrandr` and desktop redraws smoothly during orientation changes.*

![Touch & Language settings dialog](docs/screenshots/04-touch-settings.png)
*Figure 4 — Touch & Interface Settings (`edison-touch-settings.sh`) for 1-tap switching between Natural/Normal smooth 2-finger scroll and 5 UI languages (EN, ES, FR, ZH, JA).*

![Custom dark floating touch keyboard](docs/screenshots/05-floating-keyboard.png)
*Figure 5 — Custom dark `EdisonTouch` Onboard keyboard with docked bottom, transparent full-width, centered floating, and 4-corner draggable modes.*

![Animated charger connected OSD pill](docs/screenshots/06-power-osd-pill.png)
*Figure 6 — Live GTK3/Cairo animated OSD pill on charger plug/unplug with real-time AXP288 battery percentage and voltage.*

![Hardware Volume Up/Down OSD pill](docs/screenshots/07-volume-osd-pill.png)
*Figure 7 — Physical Volume Up/Down button (`gpio-keys`) OSD pill controlling PipeWire internal speakers directly.*

![Low battery voltage stability warning pill](docs/screenshots/08-low-battery-warning.png)
*Figure 8 — Automatic low-battery voltage warning pill below 15% (≤ 3.60 V) alerting before AXP288 LDO dropout can destabilize touch or Wi-Fi.*

![Pre-boot HD off-mode charging screen](docs/screenshots/09-charge-mode-active.png)
*Figure 9 — Optional HD framebuffer pre-boot off-mode charging screen when connecting power while shut down.*

![Pre-boot charging idle standby screen](docs/screenshots/10-charge-mode-idle.png)
*Figure 10 — Dimmed idle standby screen during off-mode charging, waking cleanly when pressing physical volume keys.*

![Lightweight GNOME Web browser with native AdBlock](docs/screenshots/11-web-ligero-adblock.png)
*Figure 11 — Lightweight GNOME Web (`web-ligero`) configured with Cairo rendering for Bay Trail Gen7 GPU and built-in EasyList ad blocking.*

![Native Bluetooth Manager launched from white taskbar icon](docs/screenshots/12-bluetooth-manager.png)
*Figure 12 — Bluetooth Manager (`blueman-manager`) launched from the crisp white taskbar icon (`ᛒ` / `•ᛒ•`), with automatic A2DP audio routing to external Bluetooth speakers.*

![Dual MIPI Camera App with Front OV2680 and Rear 5MP OV5648](docs/screenshots/13-camera-dual-app.png)
*Figure 13 — `antiX Touch Camera` (`edison-camera-app.py`) live preview with 1-tap switching between Front 2 MP `OV2680` and Rear 5 MP `OV5648` MIPI cameras, JPEG photo capture, MP4 recording, and gallery thumbnail.*

---

## Pre-Installation Guide (Installing antiX or Debian First)

> **Shortcut:** If you prefer a ready-to-boot Live USB with everything already integrated (Touch theme, Goodix touchscreen, Bluetooth, OV2680 front camera, Camera App, and orientation wallpapers), use **[antiX Touch](https://github.com/christiancabrero/antix-touch)** directly.

To install standard **antiX Linux** (recommended) or **Debian** on the bq Edison 3 Mini first:

1. **Prepare a 64-bit UEFI Bootable USB:**
   - Download **antiX 26.x x64-full** (IceWM + Linux 6.6+ kernel) or **Debian 13 (Trixie) amd64** netinst/live ISO.
   - Flash it to a USB drive using BalenaEtcher, Rufus (DD mode), or `dd if=image.iso of=/dev/sdX bs=4M status=progress`.
2. **Connect via Micro-USB OTG Hub:**
   - Attach a **Micro-USB OTG hub** with a USB keyboard, USB mouse, and your bootable USB stick (touchscreen will not work until after step 4).
3. **Enter BIOS / UEFI Boot Menu:**
   - Power on the tablet while tapping **`Esc`** or **`F7`** on the USB keyboard.
   - In UEFI Setup, ensure **Secure Boot = Disabled** (64-bit UEFI firmware; no `bootia32.efi` hack needed).
   - Select your USB drive from the Boot Override menu.
   - *(Tip)* At the GRUB menu, press `e` and append `intel_idle.max_cstate=1 processor.max_cstate=1` to the `linux` line to prevent Bay Trail freezes during installation.
4. **Install to the 16 GB eMMC:**
   - Run the antiX/Debian installer targeting `/dev/mmcblk0` (or `/dev/mmcblk1`, the 16 GB internal eMMC).
   - Recommended layout for 16 GB eMMC: `256 MB EFI (FAT32)` + remaining space as `/` (`ext4`), using **`zram`** for swap instead of a swap partition to preserve eMMC life and space.
   - On Debian netinst, install `icewm`, `zzzfm`, `xorg`, `connman`, and `firmware-realtek` (from `non-free-firmware`) for RTL8723BS Wi-Fi.
5. **Boot into the installed system, connect to Wi-Fi, and run the post-install suite below.**

---

## Quick Installation

1. Boot your freshly installed **antiX Linux** (`IceWM` + `zzzFM`) or **Debian** (Linux 6.x + `IceWM`) on the **bq Edison 3 Mini**.
2. Clone and run `install.sh` as root:

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh
```

### Keeping Your System & Touch Scripts Up to Date

- **Official OS & security updates** continue normally via official antiX / Debian repositories (`sudo apt update && sudo apt upgrade`).
- **Touch suite script updates** can be pulled anytime directly from this GitHub repository (or from the **Update Touch Scripts** desktop shortcut / Touch Settings menu):

```bash
sudo edison-update-suite.sh
```

### Installer Options

```bash
# Default interactive install (English UI, Natural 2-finger smooth scroll)
sudo ./install.sh

# Unattended install in Spanish, Normal scroll, plus optional apps (GNOME Web, Remmina, exFAT/NTFS)
sudo ./install.sh --lang=es --scroll=normal --with-extras --yes

# Supported languages: en (default), es, fr, zh, ja
sudo ./install.sh --lang=fr --yes
```

3. **Important:** Perform a **full cold power-off (~5 seconds)** and power back on so GRUB preloads `/boot/acpi_goodix.cpio` and resets the GT9271 power rail cleanly.

### Verify After Reboot

```bash
dmesg | grep -iE "LOON0005|i2c-gpio|Goodix"
# Expected:
#   i2c-gpio LOON0005:00: using lines 596 (SDA) and 597 (SCL)
#   Goodix-TS i2c-GDIX1001:01: ID 9271, version: 1040
```

---

## Touch Gestures & Smooth Scroll

| Gesture | Action |
| :--- | :--- |
| **Short tap** | Left-click / select icon or single-tap IceWM submenu |
| **Double tap** | Double-click / open file, folder, or app |
| **Touch + drag (empty space)** | Rubber-band multi-selection rectangle |
| **Touch + drag (icon/selection)** | Smooth drag & move |
| **Long press still (≥ 480 ms)** | Pure right-click (preserves selection & keeps context menu open) |
| **2-finger swipe (V / H)** | Silky-smooth `REL_WHEEL_HI_RES` + `REL_WHEEL` scrolling (Natural or Normal) |
| **2-finger quick tap (≤ 300 ms)** | Instant right-click |

Switch scroll mode instantly without restarting:
```bash
edison-touch-settings.sh natural   # Smartphone style (default)
edison-touch-settings.sh normal    # Classic scrollbar direction
```

---

## Multi-Language Support (i18n)

All scripts, OSD pills, rotation overlay, Conky widget, keyboard options, and installer default to **English (`en`)** and ship with complete translations for **Spanish (`es`)**, **French (`fr`)**, **Japanese (`ja`)**, and **Chinese (`zh`)**.

Change language live via `edison-touch-settings.sh` (GUI or `edison-touch-settings.sh lang <en|es|fr|zh|ja>`).

---

## Troubleshooting & Rollback

- **Touchscreen unresponsive right after install:** Do a **cold power-off (~5 s)** — a warm reboot does not cycle the GT9271 `AVDD28` rail.
- **Wi-Fi or touch glitches under 15% battery:** Aged Li-Po cells sag below `3.55 V`, near the AXP288 3.3 V LDO dropout. Connect a 5 V / 2 A charger when the warning pill appears.
- **Rollback ACPI override:**
  ```bash
  sudo rm -f /boot/acpi_goodix.cpio /etc/udev/rules.d/99-baytrail-i2c-nopm.rules /etc/modules-load.d/edison-touch.conf
  sudo cp /etc/default/grub.edison.bak /etc/default/grub && sudo update-grub
  ```

---

## License

[MIT License](LICENSE)
