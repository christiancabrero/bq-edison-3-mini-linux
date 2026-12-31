<p align="center">
  <a href="README.md">English</a> |
  <a href="README.es.md">Español</a> |
  <strong>Français</strong> |
  <a href="README.ja.md">日本語</a> |
  <a href="README.zh.md">中文 (简体)</a>
</p>

# bq Edison 3 Mini — Suite Post-Installation Linux (antiX & Debian + IceWM)

[![Matériel](https://img.shields.io/badge/Matériel-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#matrice-de-compatibilité-matérielle-vérifiée)
[![Distro](https://img.shields.io/badge/Distro-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#installation-rapide)
[![Noyau](https://img.shields.io/badge/Noyau%20Linux%20Moderne-6.x%20Rock--Solid-f59e0b?style=flat-square)](#pourquoi-un-noyau-linux-6x-moderne)
[![i18n](https://img.shields.io/badge/Langues-EN%20%7C%20ES%20%7C%20FR%20%7C%20JA%20%7C%20ZH-8b5cf6?style=flat-square)](#support-multilingue-i18n)
[![Licence: MIT](https://img.shields.io/badge/Licence-MIT-64748b?style=flat-square)](LICENSE)

> **Script de post-installation conçu spécifiquement pour résoudre définitivement les problèmes d'_écran tactile (Goodix GT9271)_, de _gyroscope/accéléromètre (INVN6500)_ et de _Wi-Fi (Realtek RTL8723BS)_ sur la tablette _bq Edison 3 Mini_ (Intel Atom Z3735F Bay Trail, UEFI 64 bits, 1 Go RAM, 16 Go eMMC) sous antiX ou Debian avec IceWM — basé sur un noyau Linux 6.x moderne pour une stabilité à toute épreuve (*rock-solid*).**

---

## Problèmes matériels corrigés sur la bq Edison 3 Mini

1. **Écran tactile figé (`Goodix GT9271`) :** Le contrôleur matériel Intel Bay Trail `i2c_designware` (`80860F41:03`) provoque des blocages `-121` / `lost arbitration` / `-110` après quelques touches. **Corrigé définitivement** en routant `GDIX1001` via le pilote officiel **`i2c-gpio` (`LOON0005`)** par table ACPI SSDT (`500/500` lectures en test de charge, **0 erreur**).
2. **Gyroscope inversé et plantages lors de la rotation (`INVN6500` / MPU6050) :** Calibration complète sur 4 orientations via `iio-sensor-proxy`, écran animé de transition masquant les rafraîchissements, redémarrage propre de `zzzFM` + `Conky` et adaptation plein-hauteur du fond d'écran en portrait (`Zoom` / `--bg-fill`).
3. **Instabilité Wi-Fi (`Realtek RTL8723BS`) et chutes de tension :** Fixation des C-states Bay Trail (`intel_idle.max_cstate=1 processor.max_cstate=1`), suivi signal via ConnMan + `/proc/net/wireless` et alertes visuelles sous 15 % / 10 % de batterie.

### Pourquoi un noyau Linux 6.x moderne ?

Testé sur **Linux `6.6.139-antix.1-amd64-smp` (base Debian 13 Trixie)** pour une **stabilité *rock-solid*** sans aucun module hors-noyau : support ACPI natif **`LOON0005`** dans `i2c-gpio.ko`, pilotes matures `goodix_ts`, `r8723bs`, `sof-audio-acpi-intel-byt`, `inv-mpu6050-i2c`, `axp288` et défilement haute résolution `REL_WHEEL_HI_RES`.

---

## Matrice de compatibilité matérielle vérifiée

| Composant | Matériel / Chipset | ACPI / Bus / Pilote Linux 6.x | Statut | Détails vérifiés |
| :--- | :--- | :--- | :---: | :--- |
| **SoC / CPU** | Intel Atom Z3735F (Bay Trail, 4C @ 1,33–1,83 GHz) | `x86_64` UEFI 64 bits | ✅ Vérifié | `max_cstate=1` élimine les gels Bay Trail |
| **RAM / Swap** | 1 Go DDR3L (867 Mio utiles) | `zram` (`lz4`) | ✅ Vérifié | ~200–250 Mio au repos (IceWM + Conky + OSD) |
| **GPU / Écran** | Intel HD Graphics Gen7 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ Vérifié | Paysage natif dès le démarrage + rendu Cairo GTK4/WebKit |
| **Écran tactile** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10 pts) | `GDIX1001` @ `0x14` via **`i2c-gpio` (`LOON0005`)** (`GPO0:84/85`) | ✅ Vérifié | **Rock-solid** (`500/500` lectures, 0 erreur) |
| **Gyroscope** | InvenSense MPU6050 / `INVN6500` 6 axes | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ Vérifié | Rotation auto 4 axes + écran animé de transition |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ Vérifié | Connexion stable + icône blanche 4 arcs (atténuée sans signal/ping) + widget Conky |
| **Bluetooth** | **Realtek RTL8723BS** (`OBDA8723` sur `/dev/ttyS1`) | `rtk_hciattach` (`-O0`, 3 Mbps H5) + `linux-firmware` + BlueZ | ✅ Vérifié | Scan & appairage `hci0` avec **0 coupure Wi-Fi** |
| **Audio** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire + WirePlumber anti-suspend | ✅ Vérifié | Haut-parleurs internes auto-routés, zéro claquement DAC |
| **Boutons physiques** | Volume + / − (`115`/`114`), Power | `gpio-keys` + `axp20x-pek` | ✅ Vérifié | Écoute `evdev` directe + pill OSD + son doux basse fréquence |
| **PMIC / Batterie** | X-Powers **AXP288** (`0x34`) | `axp288_fuel_gauge`, `axp288_charger` | ✅ Vérifié | `%` texte seul (taille horloge), `V`/`mA`, alertes chargeur & basse tension |
| **Stockage / OTG** | 16 Go eMMC + MicroSD + USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ Vérifié | Montage automatique FAT32 / exFAT / NTFS / ext4 |
| **Caméras** | **Avant `OV2680`** (2 MP @ `I2C2:0x36`, Intel **AtomISP2400**) + Arrière (WIP) + USB OTG | `staging/atomisp` + `ov2680` + `ssdt_edison_cam.dsl` / `uvcvideo` | ✅ Avant & USB / ✅ **Dual MIPI** | **OV2680 avant vérifiée** (App Caméra photo + vidéo MP4 + galerie) + webcams USB OTG ; capteur arrière MIPI en cours |
| **Tactile fantôme** | Entrée BIOS `FTSC1000:00` | Blacklist `i2c_hid_acpi` / `i2c_hid` | ✅ Neutralisé | Supprime les conflits bus/IRQ/reset |

---

## Captures d'écran

![Bureau paysage avec raccourcis tactiles et widget Conky](docs/screenshots/01-desktop-landscape.png)
*Figure 1 — Bureau paysage natif 1280×800 sous antiX + IceWM avec raccourcis tactiles et widget Conky Batterie/Wi-Fi/Système.*

![Bureau portrait après rotation automatique](docs/screenshots/02-desktop-portrait.png)
*Figure 2 — Mode portrait 800×1280 après rotation automatique : icônes, Conky et gestes tactiles préservés sans plantage.*

![Écran animé de transition de rotation](docs/screenshots/03-rotate-overlay.png)
*Figure 3 — Écran de transition animé (`edison-rotate-overlay.py`) masquant proprement les redessins pendant la rotation.*

![Paramètres tactiles et langue](docs/screenshots/04-touch-settings.png)
*Figure 4 — Menu Paramètres tactiles et langue (`edison-touch-settings.sh`) : défilement fluide Naturel/Normal et 5 langues (EN, ES, FR, ZH, JA).*

![Clavier tactile flottant EdisonTouch](docs/screenshots/05-floating-keyboard.png)
*Figure 5 — Clavier tactile sombre `EdisonTouch` (ancré, transparent pleine largeur, flottant centré ou aux 4 coins).*

![Notification OSD chargeur connecté](docs/screenshots/06-power-osd-pill.png)
*Figure 6 — Notification animée GTK3/Cairo lors du branchement/débranchement du chargeur (AXP288).*

![Notification OSD volume physique](docs/screenshots/07-volume-osd-pill.png)
*Figure 7 — Notification de volume pilotée par les boutons matériels Volume +/− (`gpio-keys`).*

![Alerte batterie faible et tension basse](docs/screenshots/08-low-battery-warning.png)
*Figure 8 — Alerte automatique sous 15 % (≤ 3,60 V) prévenant des coupures potentielles du tactile ou du Wi-Fi.*

![Écran HD de charge hors-tension](docs/screenshots/09-charge-mode-active.png)
*Figure 9 — Écran de charge HD pré-démarrage (optionnel) lorsque la tablette éteinte est branchée.*

![Écran de veille de charge](docs/screenshots/10-charge-mode-idle.png)
*Figure 10 — Veille atténuée pendant la charge hors-tension, réveil via les boutons de volume.*

![Navigateur léger GNOME Web avec AdBlock](docs/screenshots/11-web-ligero-adblock.png)
*Figure 11 — Navigateur léger GNOME Web (`web-ligero`) avec rendu Cairo et bloqueur de publicités EasyList.*


![Gestionnaire Bluetooth natif](docs/screenshots/12-bluetooth-manager.png)
*Figure 12 — Gestionnaire Bluetooth (`blueman-manager`) avec bascule audio A2DP automatique vers les enceintes externes.*

![Application Caméra double OV2680 + OV5648 5 MP](docs/screenshots/13-camera-dual-app.png)
*Figure 13 — `antiX Touch Camera` avec aperçu temps réel et bascule entre caméra avant 2 MP `OV2680` et arrière 5 MP `OV5648`, capture JPEG et vidéo MP4.*

---

## Installation rapide

> **ISO Live prête à l'emploi :** Découvrez le dépôt compagnon **[christiancabrero/antix-touch](https://github.com/christiancabrero/antix-touch)** (thème `EdisonTouch`, Bluetooth, caméra OV2680 et fonds d'écran adaptatifs inclus).

1. Installez d'abord **antiX Linux x64** ou **Debian 13 amd64** (UEFI 64 bits, Secure Boot désactivé, `Esc`/`F7` via hub Micro-USB OTG + clavier, ajoutez `intel_idle.max_cstate=1 processor.max_cstate=1` dans GRUB).
2. Exécutez ensuite :

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh --lang=fr
```

Mises à jour du système via `apt` officiel ; mise à jour des scripts tactiles via `sudo edison-update-suite.sh`.

Après l'installation, effectuez un **arrêt complet (~5 secondes)** puis rallumez la tablette pour charger `/boot/acpi_goodix.cpio`.

---

## Support multilingue (i18n)

Langue par défaut : **Anglais (`en`)**, avec traductions complètes en **Français (`fr`)**, **Espagnol (`es`)**, **Japonais (`ja`)** et **Chinois (`zh`)**, commutables à chaud via `edison-touch-settings.sh`.

---

## Licence

[Licence MIT](LICENSE)
