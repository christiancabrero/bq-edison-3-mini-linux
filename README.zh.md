<p align="center">
  <a href="README.md">English</a> |
  <a href="README.es.md">Español</a> |
  <a href="README.fr.md">Français</a> |
  <a href="README.ja.md">日本語</a> |
  <strong>中文 (简体)</strong>
</p>

# bq Edison 3 Mini — Linux 安装后配置套件 (antiX / Debian + IceWM)

[![硬件](https://img.shields.io/badge/硬件-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#已验证硬件兼容性检查表)
[![系统](https://img.shields.io/badge/系统-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#快速安装)
[![内核](https://img.shields.io/badge/现代%20Linux%20内核-6.x%20磐石稳定-f59e0b?style=flat-square)](#为何基于现代-linux-6x-内核)
[![多语言](https://img.shields.io/badge/语言-EN%20%7C%20ES%20%7C%20FR%20%7C%20JA%20%7C%20ZH-8b5cf6?style=flat-square)](#多语言支持-i18n)
[![许可证: MIT](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

> **专为 _bq Edison 3 Mini_ 平板（Intel Atom Z3735F Bay Trail、64 位 UEFI、1 GB 内存、16 GB eMMC）在 antiX 及 Debian + IceWM 环境下打造的安装后优化脚本。核心目标是在现代 Linux 6.x 内核上实现磐石级（*rock-solid*）稳定性，彻底修复 _触摸屏 (Goodix GT9271)_、_陀螺仪/重力感应 (INVN6500)_ 与 _Wi-Fi (Realtek RTL8723BS)_ 顽疾。**

---

## 针对 bq Edison 3 Mini 解决的核心问题

1. **触摸屏无响应与卡死（`Goodix GT9271`）：** Intel Bay Trail 硬件 I2C 控制器（`80860F41:03` / `i2c_designware`）在触摸数次后即报 `-121` / `lost arbitration` / `-110` 超时锁死。本项目通过 ACPI SSDT 覆盖表将 `GDIX1001` 切换至主线内核自带的 **`i2c-gpio` (`LOON0005`)** 软总线（`500/500` 压力测试、2,600+ 次真实触控中断 **0 报错**），从根本上根治卡死。
2. **陀螺仪方向错误与旋转崩溃（`INVN6500` / MPU6050）：** 内置 4 方向校准、`iio-sensor-proxy` 自动旋转、全屏旋转过渡动画遮罩、`zzzFM` 防崩溃重启与竖屏壁纸高度自适应填充（`Zoom` / `--bg-fill`）。
3. **Wi-Fi 断连（`Realtek RTL8723BS`）与低电压波动：** 通过 `intel_idle.max_cstate=1 processor.max_cstate=1` 稳定总线，结合 ConnMan + `/proc/net/wireless` 实时信号监控，并在电量低于 15% / 10% 时自动弹出低电压风险提示。

### 为何基于现代 Linux 6.x 内核？

本套件在 **现代 Linux 6.x 内核**（`6.6.139-antix.1-amd64-smp` / Debian 13 Trixie 基础）上完整验证，无需任何第三方内核外驱动即可获得 **rock-solid 稳定性**：`i2c-gpio.ko` 原生 ACPI `LOON0005` 支持、成熟主线 `goodix_ts` / `r8723bs` / SOF `rt5640` / `inv-mpu6050-i2c` / `axp288` 驱动以及 `REL_WHEEL_HI_RES` 高精度平滑双指滚动。

---

## 已验证硬件兼容性检查表

| 硬件模块 | 芯片 / 型号 | ACPI / 总线 / Linux 6.x 驱动 | 状态 | 验证详情 |
| :--- | :--- | :--- | :---: | :--- |
| **处理器 / SoC** | Intel Atom Z3735F (Bay Trail, 4C @ 1.33–1.83 GHz) | `x86_64` 64 位 UEFI | ✅ 已验证 | `max_cstate=1` 防止 Bay Trail 死机 |
| **内存 / 交换** | 1 GB DDR3L (可用 867 MiB) | `zram` (`lz4`) | ✅ 已验证 | 桌面待机仅占 ~200–250 MiB |
| **显卡 / 屏幕** | Intel HD Graphics Gen7 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ 已验证 | 启动即原生横屏 + GTK4/WebKit Cairo 渲染 |
| **触摸屏** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10 点) | **`i2c-gpio` (`LOON0005`)** (`GPO0:84/85`, `GPO1:26`, `GPO2:3`) | ✅ 已验证 | **磐石稳定**（`500/500` 压测 0 错误） |
| **陀螺仪 / 加速度** | InvenSense MPU6050 / `INVN6500` 六轴 | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ 已验证 | 四向自动旋转 + 全屏旋转过渡动画 |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ 已验证 | 稳定联网 + 任务栏白色四段扇形信号图标（断网/无 ping 自动变暗）+ Conky 部件 |
| **蓝牙** | **Realtek RTL8723BS** (`OBDA8723` / `/dev/ttyS1`) | `rtk_hciattach` (`-O0`, 3 Mbps H5) + 官方 `linux-firmware` + BlueZ | ✅ 已验证 | `hci0` 扫描与配对正常，且 **Wi-Fi 零掉线** |
| **音频** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire + WirePlumber 防休眠 | ✅ 已验证 | 自动路由至内置扬声器，消除首次按键爆音 |
| **物理按键** | 音量加/减 (`115`/`114`)、电源键 | `gpio-keys` + `axp20x-pek` | ✅ 已验证 | `evdev` 直接监听 + 音量动画提示条与柔和低频提示音 |
| **电源管理 PMIC** | X-Powers **AXP288** (`0x34`) | `axp288_fuel_gauge`, `axp288_charger` | ✅ 已验证 | 任务栏纯文字百分比（与时钟同字号）、电压/电流、插拔与低电量提示 |
| **存储与 OTG** | 16 GB eMMC + MicroSD + Micro-USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ 已验证 | FAT32 / exFAT / NTFS / ext4 即插即用 |
| **摄像头** | **前置 `OV2680`** (200 万像素 @ `I2C2:0x36`, Intel **AtomISP2400**) + 后置 (开发中) + USB OTG | `staging/atomisp` + `ov2680` + `ssdt_edison_cam.dsl` / `uvcvideo` | ✅ 前置与 USB / ✅ **Dual MIPI** | **前置 OV2680 已验证**（内置 `edison-camera-app.py` 支持拍照、MP4 录像、相册缩略图与切换）+ USB OTG 摄像头即插即用 |
| **无效 BIOS 节点** | BIOS 残留 `FTSC1000:00` | 屏蔽 `i2c_hid_acpi` / `i2c_hid` | ✅ 已隔离 | 避免与 Goodix GT9271 总线/复位冲突 |

---

## 效果截图

![横屏桌面与 Conky 电池 Wi-Fi 系统监控部件](docs/screenshots/01-desktop-landscape.png)
*图 1 — antiX + IceWM 原生 1280×800 横屏桌面、触控快捷方式与实时电池/Wi-Fi/系统监控小部件。*

![自动旋转后的竖屏桌面](docs/screenshots/02-desktop-portrait.png)
*图 2 — 陀螺仪自动旋转后的 800×1280 竖屏桌面：图标、小部件与触控手势完整保留且零崩溃。*

![旋转过渡全屏动画遮罩](docs/screenshots/03-rotate-overlay.png)
*图 3 — 旋转屏幕时的全屏过渡动画界面（`edison-rotate-overlay.py`），彻底隐藏重绘闪烁。*

![触摸滚动与多语言设置窗口](docs/screenshots/04-touch-settings.png)
*图 4 — 触摸与界面设置（`edison-touch-settings.sh`）：一键切换自然/传统平滑双指滚动及 5 国语言。*

![暗色悬浮触摸键盘](docs/screenshots/05-floating-keyboard.png)
*图 5 — `EdisonTouch` 暗色 Onboard 触控键盘，支持底部固定、全宽透明、居中悬浮及四角停靠。*

![充电器连接动画提示条](docs/screenshots/06-power-osd-pill.png)
*图 6 — 插拔充电器时的 GTK3/Cairo 动态提示条，实时显示 AXP288 电量与电压。*

![物理音量键提示条](docs/screenshots/07-volume-osd-pill.png)
*图 7 — 实体音量加减键（`gpio-keys`）实时控制 PipeWire 扬声器并弹出音量条。*

![低电量低电压稳定性警示条](docs/screenshots/08-low-battery-warning.png)
*图 8 — 电量低于 15%（≤ 3.60 V）自动提醒，预防低电压引发的触控或 Wi-Fi 不稳。*

![关机充电高清画面](docs/screenshots/09-charge-mode-active.png)
*图 9 — 可选的关机充电帧缓冲高清动画界面。*

![关机充电熄屏待机提示](docs/screenshots/10-charge-mode-idle.png)
*图 10 — 14 秒无操作后自动降低背光，按音量键即可唤醒。*

![内置广告拦截的轻量浏览器](docs/screenshots/11-web-ligero-adblock.png)
*图 11 — 适配 Bay Trail Cairo 渲染与 EasyList 原生去广告的 GNOME Web 轻量浏览器（`web-ligero`）。*


![蓝牙管理器与自动 A2DP 音频切换](docs/screenshots/12-bluetooth-manager.png)
*图 12 — 从任务栏白色蓝牙图标启动 `blueman-manager`，连接外置蓝牙音箱自动切换 A2DP 音频输出。*

![双摄像头应用（前置 OV2680 + 后置 5MP OV5648）](docs/screenshots/13-camera-dual-app.png)
*图 13 — `antiX Touch Camera` 实时预览，一键切换前置 2MP `OV2680` 与后置 5MP `OV5648` MIPI 摄像头，支持拍照与 MP4 录像。*

---

## 快速安装

> **开箱即用 Live ISO：** 如需直接体验已集成触控主题、蓝牙、OV2680 前置摄像头与自适应壁纸的 Live 镜像，请访问配套仓库 **[christiancabrero/antix-touch](https://github.com/christiancabrero/antix-touch)**。

1. 先通过 Micro-USB OTG 扩展坞连接键盘与 64 位 UEFI 启动 U 盘（开机按 `Esc`/`F7` 进入 BIOS，关闭 Secure Boot，GRUB 启动项加入 `intel_idle.max_cstate=1 processor.max_cstate=1`）在 16 GB eMMC 上安装 **antiX Linux x64** 或 **Debian 13 amd64**。
2. 联网后运行安装脚本：

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh --lang=zh
```

系统与内核更新继续使用官方 `apt` 仓库；触控套件脚本可通过 `sudo edison-update-suite.sh` 随时从 GitHub 更新。

安装完成后请 **完全关机等待约 5 秒再开机**，使 GRUB 加载 `/boot/acpi_goodix.cpio` 并完成 GT9271 硬件复位。

---

## 多语言支持 (i18n)

所有脚本默认使用 **英语 (`en`)**，完整内置 **简体中文 (`zh`)**、**西班牙语 (`es`)**、**法语 (`fr`)** 与 **日语 (`ja`)**，可通过 `edison-touch-settings.sh` 随时实时切换。

---

## 许可证

[MIT License](LICENSE)
