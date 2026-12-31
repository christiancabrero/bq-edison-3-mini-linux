<p align="center">
  <a href="README.md">English</a> |
  <a href="README.es.md">Español</a> |
  <a href="README.fr.md">Français</a> |
  <strong>日本語</strong> |
  <a href="README.zh.md">中文 (简体)</a>
</p>

# bq Edison 3 Mini — Linux インストール後セットアップ (antiX / Debian + IceWM)

[![ハードウェア](https://img.shields.io/badge/Hardware-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#動作確認済みハードウェア互換表)
[![ディストリ](https://img.shields.io/badge/Distro-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#クイックインストール)
[![カーネル](https://img.shields.io/badge/Modern%20Linux%20Kernel-6.x%20Rock--Solid-f59e0b?style=flat-square)](#最新の-linux-6x-カーネルを採用する理由)
[![i18n](https://img.shields.io/badge/Languages-EN%20%7C%20ES%20%7C%20FR%20%7C%20JA%20%7C%20ZH-8b5cf6?style=flat-square)](#多言語対応-i18n)
[![ライセンス: MIT](https://img.shields.io/badge/License-MIT-64748b?style=flat-square)](LICENSE)

> **antiX Linux および Debian + IceWM を搭載した _bq Edison 3 Mini_ (Intel Atom Z3735F Bay Trail / 64bit UEFI / 1 GB RAM / 16 GB eMMC) 専用のポストインストール自動化スイート。この機種特有の _タッチパネル (Goodix GT9271)_・_ジャイロセンサー (INVN6500)_・_Wi-Fi (Realtek RTL8723BS)_ の不具合を、最新の Linux 6.x カーネルを活用して完全に (*rock-solid*) 解消します。**

---

## bq Edison 3 Mini で解決する主な問題

1. **タッチパネルのフリーズ (`Goodix GT9271`):** Bay Trail のハードウェア I2C (`80860F41:03` / `i2c_designware`) は数回のタッチで `-121` / `lost arbitration` / `-110` タイムアウトを起こして停止します。メインライン標準の **`i2c-gpio` (`LOON0005`)** ACPI オーバーライドへ切り替えることで **500/500 連続読取・エラー 0 件** の完全な安定動作を実現しました。
2. **ジャイロセンサーの反転と回転時クラッシュ (`INVN6500` / MPU6050):** 4方向キャリブレーション済み `iio-sensor-proxy` 自動回転、画面切替時のアニメーションオーバーレイ、`zzzFM` の安全な再起動、縦画面での壁紙高さフィット (`Zoom` / `--bg-fill`) により快適に動作します。
3. **Wi-Fi 切断 (`Realtek RTL8723BS`) と低電圧不安定:** `intel_idle.max_cstate=1 processor.max_cstate=1` による安定化、ConnMan + `/proc/net/wireless` のリアルタイム電波表示、さらにバッテリー 15% / 10% 未満での低電圧警告 OSD を実装しています。

### 最新の Linux 6.x カーネルを採用する理由

**最新の Linux 6.x カーネル (`6.6.139-antix.1-amd64-smp` / Debian 13 Trixie ベース)** を使用することで、カーネル外モジュールを一切使わず **rock-solid な安定性** を実現します（`i2c-gpio` のネイティブ ACPI `LOON0005` 対応、`goodix_ts`、`r8723bs`、SOF オーディオ `rt5640`、`axp288`、高解像度スクロール `REL_WHEEL_HI_RES`）。

---

## 動作確認済みハードウェア互換表

| コンポーネント | ハードウェア / チップセット | ACPI / バス / Linux 6.x ドライバ | 状態 | 検証結果 |
| :--- | :--- | :--- | :---: | :--- |
| **SoC / CPU** | Intel Atom Z3735F (Bay Trail, 4C @ 1.33–1.83 GHz) | `x86_64` 64bit UEFI | ✅ 確認済 | `max_cstate=1` で Bay Trail フリーズを防止 |
| **RAM / Swap** | 1 GB DDR3L (実効 867 MiB) | `zram` (`lz4`) | ✅ 確認済 | アイドル時 ~200–250 MiB |
| **GPU / 画面** | Intel HD Graphics Gen7 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ 確認済 | 起動直後から横画面表示 + Cairo レンダリング |
| **タッチパネル** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10点) | **`i2c-gpio` (`LOON0005`)** (`GPO0:84/85`, `GPO1:26`, `GPO2:3`) | ✅ 確認済 | **完全安定** (`500/500` 読取・エラー 0) |
| **ジャイロ / 加速度** | InvenSense MPU6050 / `INVN6500` 6軸 | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ 確認済 | 4方向自動回転 + 回転オーバーレイ画面 |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ 確認済 | 安定接続 + 白色4段階アーク型 Wi-Fi アイコン（切断/応答なし時は減光） |
| **Bluetooth** | **Realtek RTL8723BS** (`OBDA8723` / `/dev/ttyS1`) | `rtk_hciattach` (`-O0`, 3 Mbps H5) + `linux-firmware` + BlueZ | ✅ 確認済 | Wi-Fi 切断なしで `hci0` スキャン・ペアリング動作を確認 |
| **オーディオ** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire + WirePlumber anti-suspend | ✅ 確認済 | 内蔵スピーカー自動切替・初回再生時のポップノイズ解消 |
| **物理ボタン** | 音量 +/− (`115`/`114`)・電源 | `gpio-keys` + `axp20x-pek` | ✅ 確認済 | `evdev` 直接取得 + 音量 OSD・柔らかな低周波クリック音 |
| **PMIC / バッテリー** | X-Powers **AXP288** (`0x34`) | `axp288_fuel_gauge`, `axp288_charger` | ✅ 確認済 | 時計と同サイズのテキスト `%` 表示・電圧/電流・低電圧警告 |
| **ストレージ / OTG** | 16 GB eMMC + MicroSD + USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ 確認済 | FAT32 / exFAT / NTFS / ext4 自動マウント |
| **カメラ** | **前面 `OV2680`** (2 MP @ `I2C2:0x36`, Intel **AtomISP2400**) + 背面 (調査中) + USB OTG | `staging/atomisp` + `ov2680` + `ssdt_edison_cam.dsl` / `uvcvideo` | ✅ 前面・USB / ✅ **Dual MIPI** | **前面 OV2680 動作確認済**（写真・MP4 動画撮影・ギャラリー対応 `edison-camera-app.py`）＋ USB OTG ウェブカメラ対応 |
| **ダミータッチ定義** | BIOS 内 `FTSC1000:00` | `i2c_hid_acpi` / `i2c_hid` 無効化 | ✅ 対策済 | Goodix GT9271 との競合を完全に排除 |

---

## スクリーンショット

![横画面デスクトップと Conky ウィジェット](docs/screenshots/01-desktop-landscape.png)
*図 1 — antiX + IceWM の 1280×800 横画面デスクトップ、タッチショートカット、バッテリー・Wi-Fi・システム監視 Conky。*

![自動回転後の縦画面デスクトップ](docs/screenshots/02-desktop-portrait.png)
*図 2 — ジャイロ自動回転後の 800×1280 縦画面モード：アイコンやジェスチャーがクラッシュせず維持されます。*

![回転時のフルスクリーン遷移オーバーレイ](docs/screenshots/03-rotate-overlay.png)
*図 3 — 画面回転時の再描画を滑らかに隠すアニメーションオーバーレイ (`edison-rotate-overlay.py`)。*

![タッチ設定と言語切替ダイアログ](docs/screenshots/04-touch-settings.png)
*図 4 — 2本指スムーズスクロール（ナチュラル／通常）と 5 言語 (EN/ES/FR/ZH/JA) をワンタップで切替可能。*

![ダークテーマのフローティングキーボード](docs/screenshots/05-floating-keyboard.png)
*図 5 — `EdisonTouch` カスタム Onboard キーボード（下部固定・透過全幅・フローティング対応）。*

![充電器接続アニメーション OSD](docs/screenshots/06-power-osd-pill.png)
*図 6 — 充電器着脱時の GTK3/Cairo アニメーション OSD（AXP288 残量・電圧表示）。*

![物理音量ボタン OSD](docs/screenshots/07-volume-osd-pill.png)
*図 7 — 物理音量ボタン (`gpio-keys`) と連動する PipeWire 音量 OSD。*

![低電圧・バッテリー低下警告 OSD](docs/screenshots/08-low-battery-warning.png)
*図 8 — 残量 15% 未満 (≤ 3.60 V) でタッチや Wi-Fi の不安定化を事前に知らせる警告 OSD。*

![電源オフ時 HD 充電画面](docs/screenshots/09-charge-mode-active.png)
*図 9 — 電源オフ時に充電器を接続した際の HD フレームバッファ充電アニメーション（オプション）。*

![電源オフ充電時の省電力待機画面](docs/screenshots/10-charge-mode-idle.png)
*図 10 — 14 秒後に画面輝度を落とし、音量ボタンで復帰する省電力スタンバイ画面。*

![広告ブロック搭載軽量ブラウザ GNOME Web](docs/screenshots/11-web-ligero-adblock.png)
*図 11 — Bay Trail 向け Cairo 描画と EasyList 広告ブロックを有効化した軽量ブラウザ (`web-ligero`)。*


![Bluetooth マネージャーと A2DP 自動切替](docs/screenshots/12-bluetooth-manager.png)
*図 12 — タスクバーの白い Bluetooth アイコンから `blueman-manager` を起動し、外部スピーカー接続時に A2DP 音声へ自動切替。*

![デュアル MIPI カメラアプリ（前面 OV2680 ＋ 背面 5MP OV5648）](docs/screenshots/13-camera-dual-app.png)
*図 13 — `antiX Touch Camera` ライブプレビュー（前面 2MP `OV2680`・背面 5MP `OV5648` ワンタップ切替、JPEG 撮影、MP4 録画対応）。*

---

## クイックインストール

> **すぐ起動できる Live ISO:** タッチテーマ・Bluetooth・OV2680 カメラを統合済みの **[christiancabrero/antix-touch](https://github.com/christiancabrero/antix-touch)** も利用できます。

1. まず **antiX Linux x64** または **Debian 13 amd64** を 64-bit UEFI USB（Micro-USB OTG ハブ＋キーボードで `Esc`/`F7`、Secure Boot 無効、GRUB に `intel_idle.max_cstate=1 processor.max_cstate=1`）から 16 GB eMMC にインストールします。
2. 続いて本スイートをインストールします：

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh --lang=ja
```

OS 更新は公式 `apt` リポジトリから、タッチスクリプトの更新は `sudo edison-update-suite.sh` から行えます。

インストール完了後、ACPI オーバーライド `/boot/acpi_goodix.cpio` を有効化するため **完全シャットダウン（約 5 秒待機）後に電源を入れ直してください**。

---

## 多言語対応 (i18n)

デフォルト言語は **英語 (`en`)** で、**日本語 (`ja`)**・**スペイン語 (`es`)**・**フランス語 (`fr`)**・**中国語 (`zh`)** に完全対応しています（`edison-touch-settings.sh` から即座に切替可能）。

---

## ライセンス

[MIT License](LICENSE)
