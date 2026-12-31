# Third-Party Licenses & Attribution Notices

This repository contains original scripts, ACPI SSDT overrides, theme generators, and documentation licensed under the **MIT License** (see [`LICENSE`](LICENSE)).

When building or installing hardware support for the bq Edison 3 Mini (or the companion **[antiX Touch](https://github.com/christiancabrero/antix-touch)** Live ISO), the following upstream open-source and redistributable firmware components apply under their respective licenses:

1. **antiX Linux & Debian GNU/Linux**
   - Unofficial community derivative/post-installation suite. Not endorsed by or officially affiliated with the antiX Linux or Debian projects.
   - Base OS packages remain governed by their respective Debian/antiX licenses (primarily GPL, LGPL, MIT, BSD, Apache-2.0) and receive official updates exclusively from upstream antiX and Debian repositories.

2. **Linux Kernel `atomisp` & `ov2680` Staging Modules (`drivers/staging/media/atomisp`)**
   - **License:** GNU General Public License v2.0 (`GPL-2.0`).
   - **Source:** Official Linux kernel `v6.6.x` tree (`https://kernel.org`), compiled unmodified against the antiX `6.6.139-antix.1-amd64-smp` kernel headers.

3. **Realtek Bluetooth UART Initializer (`rtk_hciattach`)**
   - **License:** GNU General Public License v2.0 or later (`GPL-2.0-or-later`), derived from BlueZ `hciattach` and Realtek Bluetooth UART patches (Larry Finger / `lwfinger/rtl8723bs_bt`).
   - **Source:** `https://github.com/lwfinger/rtl8723bs_bt` (compiled cleanly with `-O0` for `x86_64`).

4. **Intel AtomISP2400 Firmware (`shisp_2400b0_v21.bin`)**
   - **License:** Intel Redistributable Firmware License — see [`LICENSES/LICENSE.ivsc`](LICENSES/LICENSE.ivsc).
   - **Source:** Official upstream `linux-firmware.git` (`https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git`).

5. **Realtek RTL8723BS Bluetooth Firmware (`rtl8723bs_fw.bin`, `rtl8723bs_config.bin`)**
   - **License:** Realtek Redistributable Firmware License — see [`LICENSES/LICENCE.rtlwifi_firmware.txt`](LICENSES/LICENCE.rtlwifi_firmware.txt).
   - **Source:** Official upstream `linux-firmware.git` (`https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git`).
