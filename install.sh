#!/usr/bin/env bash
# ==============================================================================
# bq Edison 3 Mini (Intel Atom Z3735F Bay Trail) Post-Install Suite
# Compatible with antiX Linux & Debian-based distros using IceWM
#
# Official OS & kernel packages continue updating via antiX / Debian apt repos.
# Update these scripts anytime via: sudo edison-update-suite.sh
#
# Default language: English (en)
# Supported languages: en, es, fr, zh, ja  (--lang=<code> or $EDISON_LANG)
# ==============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_USER="${SUDO_USER:-$(logname 2>/dev/null || id -un)}"
TARGET_HOME="$(eval echo "~${TARGET_USER}")"
INSTALL_LANG=""
AUTO_YES=0
INSTALL_EXTRAS=0
SCROLL_MODE="natural"

for arg in "$@"; do
  case "$arg" in
    --lang=*)      INSTALL_LANG="${arg#*=}" ;;
    --scroll=*)    SCROLL_MODE="${arg#*=}" ;;
    --with-extras) INSTALL_EXTRAS=1 ;;
    -y|--yes)      AUTO_YES=1 ;;
    -h|--help)
      cat << "USAGE"
Usage: sudo ./install.sh [OPTIONS]

Post-installation hardware enablement & antiX Touch UX suite for the
bq Edison 3 Mini (Intel Atom Z3735F Bay Trail) running antiX or Debian + IceWM.

Options:
  --lang=CODE      Interface language: en (default), es, fr, zh, ja
  --scroll=MODE    2-finger scroll direction: natural (default) or normal
  --with-extras    Also install GNOME Web (AdBlock), Remmina (Win/Mac 2nd screen),
                   ffmpeg (Camera video), and exFAT/NTFS USB/SD automount support
  -y, --yes        Non-interactive mode (accept defaults)
  -h, --help       Show this help message
USAGE
      exit 0
      ;;
  esac
done

detect_lang() {
  local raw="${INSTALL_LANG:-${EDISON_LANG:-${LC_ALL:-${LANG:-en}}}}"
  raw="$(printf "%s" "$raw" | tr '[:upper:]' '[:lower:]' | sed 's/[._-].*//' | tr -d ' \r\n')"
  case "$raw" in
    en|es|fr|zh|ja) echo "$raw" ;;
    *) echo "en" ;;
  esac
}
UI_LANG="$(detect_lang)"

msg() {
  local key="$1"
  case "${UI_LANG}:${key}" in
    en:banner)    echo "=== bq Edison 3 Mini — antiX Touch Post-Install Suite (antiX / Debian + IceWM) ===" ;;
    es:banner)    echo "=== bq Edison 3 Mini — Post-instalación antiX Touch (antiX / Debian + IceWM) ===" ;;
    fr:banner)    echo "=== bq Edison 3 Mini — Suite Post-Installation antiX Touch (antiX / Debian + IceWM) ===" ;;
    zh:banner)    echo "=== bq Edison 3 Mini — antiX Touch 安装后配置套件 (antiX / Debian + IceWM) ===" ;;
    ja:banner)    echo "=== bq Edison 3 Mini — antiX Touch インストール後セットアップ (antiX / Debian + IceWM) ===" ;;

    en:need_root) echo "Please run this script with sudo: sudo ./install.sh" ;;
    es:need_root) echo "Ejecuta este script con sudo: sudo ./install.sh" ;;
    fr:need_root) echo "Veuillez exécuter ce script avec sudo : sudo ./install.sh" ;;
    zh:need_root) echo "请使用 sudo 运行此脚本：sudo ./install.sh" ;;
    ja:need_root) echo "sudo を付けて実行してください: sudo ./install.sh" ;;

    en:step_pkgs) echo "[1/8] Installing required packages (acpica-tools, iio-sensor-proxy, onboard, yad, conky, ffmpeg, feh)..." ;;
    es:step_pkgs) echo "[1/8] Instalando paquetes necesarios (acpica-tools, iio-sensor-proxy, onboard, yad, conky, ffmpeg, feh)..." ;;
    fr:step_pkgs) echo "[1/8] Installation des paquets requis (acpica-tools, iio-sensor-proxy, onboard, yad, conky, ffmpeg, feh)..." ;;
    zh:step_pkgs) echo "[1/8] 正在安装必需软件包 (acpica-tools, iio-sensor-proxy, onboard, yad, conky, ffmpeg, feh)..." ;;
    ja:step_pkgs) echo "[1/8] 必要なパッケージをインストールしています..." ;;

    en:step_acpi) echo "[2/8] Compiling ACPI SSDT overrides (/boot/acpi_goodix.cpio: Goodix GT9271 + OV2680 front camera)..." ;;
    es:step_acpi) echo "[2/8] Compilando tablas ACPI SSDT (/boot/acpi_goodix.cpio: Goodix GT9271 + cámara frontal OV2680)..." ;;
    fr:step_acpi) echo "[2/8] Compilation des tables ACPI SSDT (/boot/acpi_goodix.cpio : Goodix GT9271 + caméra OV2680)..." ;;
    zh:step_acpi) echo "[2/8] 正在编译 ACPI SSDT 覆盖表 (/boot/acpi_goodix.cpio：Goodix GT9271 + OV2680 前置摄像头)..." ;;
    ja:step_acpi) echo "[2/8] ACPI SSDT オーバーライド (/boot/acpi_goodix.cpio: Goodix GT9271 + OV2680) をコンパイル中..." ;;

    en:step_grub) echo "[3/8] Configuring GRUB (ACPI initrd preload + Bay Trail C-state stability)..." ;;
    es:step_grub) echo "[3/8] Configurando GRUB (precarga ACPI initrd + estabilidad C-states Bay Trail)..." ;;
    fr:step_grub) echo "[3/8] Configuration de GRUB (préchargement ACPI initrd + stabilité C-states Bay Trail)..." ;;
    zh:step_grub) echo "[3/8] 正在配置 GRUB（预加载 ACPI initrd 与 Bay Trail C-state 稳定性参数）..." ;;
    ja:step_grub) echo "[3/8] GRUB 設定を更新中 (ACPI initrd 事前読込・Bay Trail C-state 安定化)..." ;;

    en:step_sys)  echo "[4/8] Installing Xorg display config, WirePlumber anti-pop audio rule, udev & modprobe rules..." ;;
    es:step_sys)  echo "[4/8] Instalando configuración Xorg, regla anti-pop WirePlumber, udev y modprobe..." ;;
    fr:step_sys)  echo "[4/8] Installation de Xorg, règle audio anti-pop WirePlumber, udev et modprobe..." ;;
    zh:step_sys)  echo "[4/8] 正在安装 Xorg 显示配置、WirePlumber 防爆音规则、udev 与 modprobe 配置..." ;;
    ja:step_sys)  echo "[4/8] Xorg・WirePlumber ノイズ防止設定・udev・modprobe ルールを設定中..." ;;

    en:step_bin)  echo "[5/8] Installing touch controller, Camera App, OSD/Wi-Fi tray, GitHub updater & 5-language i18n..." ;;
    es:step_bin)  echo "[5/8] Instalando controlador táctil, App de Cámara, OSD/icono Wi-Fi, actualizador GitHub y 5 idiomas..." ;;
    fr:step_bin)  echo "[5/8] Installation du contrôleur tactile, App Caméra, OSD/Wi-Fi, mise à jour GitHub et 5 langues..." ;;
    zh:step_bin)  echo "[5/8] 正在安装触摸控制器、相机应用、OSD/Wi-Fi 托盘图标、GitHub 更新器与 5 国语言包..." ;;
    ja:step_bin)  echo "[5/8] タッチ制御・カメラアプリ・OSD/Wi-Fiアイコン・GitHub更新ツール・5言語翻訳をインストール中..." ;;

    en:step_ui)   echo "[6/8] Installing EdisonTouch IceWM theme, orientation wallpapers, Onboard theme & Conky widget..." ;;
    es:step_ui)   echo "[6/8] Instalando tema IceWM EdisonTouch, wallpapers orientativos, tema Onboard y widget Conky..." ;;
    fr:step_ui)   echo "[6/8] Installation du thème IceWM EdisonTouch, fonds d'écran adaptatifs, Onboard et Conky..." ;;
    zh:step_ui)   echo "[6/8] 正在安装 EdisonTouch 主题、自适应横竖屏壁纸、Onboard 主题与 Conky 小部件..." ;;
    ja:step_ui)   echo "[6/8] EdisonTouch テーマ・縦横自動切替壁紙・Onboard・Conky を設定中..." ;;

    en:step_extra) echo "[7/8] Optional extras (GNOME Web AdBlock, Remmina 2nd screen, exFAT/NTFS automount)..." ;;
    es:step_extra) echo "[7/8] Extras opcionales (GNOME Web AdBlock, Remmina 2.ª pantalla, automontaje exFAT/NTFS)..." ;;
    fr:step_extra) echo "[7/8] Extras optionnels (GNOME Web AdBlock, Remmina 2e écran, montage auto exFAT/NTFS)..." ;;
    zh:step_extra) echo "[7/8] 可选组件（GNOME Web 广告拦截、Remmina 副屏、exFAT/NTFS 自动挂载）..." ;;
    ja:step_extra) echo "[7/8] オプション機能 (GNOME Web AdBlock・Remmina セカンド画面・exFAT/NTFS 自動マウント)..." ;;

    en:done)      echo "[8/8] Installation complete! Perform a FULL cold power-off (~5s) and power-on to activate ACPI overrides." ;;
    es:done)      echo "[8/8] ¡Instalación completada! Haz un apagado completo (~5 s) y enciende de nuevo para activar las tablas ACPI." ;;
    fr:done)      echo "[8/8] Installation terminée ! Effectuez un arrêt complet (~5 s) puis rallumez pour activer les tables ACPI." ;;
    zh:done)      echo "[8/8] 安装完成！请完全关机（等待约 5 秒）后重新开机，以激活 ACPI 硬件覆盖表。" ;;
    ja:done)      echo "[8/8] インストール完了！ACPI 設定を有効化するため、完全シャットダウン（約5秒）後に電源を入れてください。" ;;

    *)            UI_LANG="en" msg "$key" ;;
  esac
}

echo ""
msg banner
echo "Target user: ${TARGET_USER} (${TARGET_HOME}) | Language: ${UI_LANG} | Scroll: ${SCROLL_MODE}"
echo ""

if [ "${EUID}" -ne 0 ]; then
  msg need_root
  exit 1
fi

if [ ! -d "${TARGET_HOME}" ]; then
  echo "Error: target home directory '${TARGET_HOME}' not found."
  exit 1
fi

if [ "${AUTO_YES}" -eq 0 ] && [ "${INSTALL_EXTRAS}" -eq 0 ]; then
  read -r -p "Install optional extras (GNOME Web AdBlock, Remmina RDP/VNC, exFAT/NTFS automount)? [y/N]: " ans || true
  case "${ans:-n}" in
    y|Y|s|S|o|O) INSTALL_EXTRAS=1 ;;
  esac
fi

# --- 1. Packages ---
msg step_pkgs
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends \
  acpica-tools cpio i2c-tools iio-sensor-proxy curl \
  python3 python3-gi gir1.2-gtk-3.0 python3-cairo python3-pil \
  onboard yad xdotool xcompmgr feh x11-xserver-utils xinput \
  conky-std libglib2.0-bin fonts-noto-core ffmpeg rfkill bluez blueman

# --- 2. Compile ACPI SSDT overrides (/boot/acpi_goodix.cpio) ---
msg step_acpi
TMP_ACPI="$(mktemp -d)"
trap 'rm -rf "$TMP_ACPI"' EXIT
mkdir -p "${TMP_ACPI}/kernel/firmware/acpi"
iasl -p "${TMP_ACPI}/kernel/firmware/acpi/ssdt_goodix" "${REPO_DIR}/acpi/ssdt_goodix_i2cgpio.dsl"
if [ -f "${REPO_DIR}/acpi/ssdt_edison_cam.dsl" ]; then
  iasl -p "${TMP_ACPI}/kernel/firmware/acpi/ssdt_edison_cam" "${REPO_DIR}/acpi/ssdt_edison_cam.dsl" || true
fi
(cd "${TMP_ACPI}" && find kernel | cpio -H newc -o --quiet > /boot/acpi_goodix.cpio)
chmod 644 /boot/acpi_goodix.cpio

# --- 3. GRUB integration ---
msg step_grub
if [ -f /etc/default/grub ]; then
  cp -n /etc/default/grub /etc/default/grub.edison.bak || true
  for param in "intel_idle.max_cstate=1" "processor.max_cstate=1"; do
    if ! grep -q "$param" /etc/default/grub; then
      sed -i "s/^GRUB_CMDLINE_LINUX_DEFAULT=\"/GRUB_CMDLINE_LINUX_DEFAULT=\"${param} /" /etc/default/grub
    fi
  done
  if ! grep -q "GRUB_EARLY_INITRD_LINUX_CUSTOM" /etc/default/grub; then
    echo 'GRUB_EARLY_INITRD_LINUX_CUSTOM="acpi_goodix.cpio"' >> /etc/default/grub
  elif ! grep -q "acpi_goodix.cpio" /etc/default/grub; then
    sed -i 's/^GRUB_EARLY_INITRD_LINUX_CUSTOM="/GRUB_EARLY_INITRD_LINUX_CUSTOM="acpi_goodix.cpio /' /etc/default/grub
  fi
  update-grub || true
fi

# --- 4. Xorg, WirePlumber anti-pop, udev, modprobe, modules ---
msg step_sys
mkdir -p /etc/X11/xorg.conf.d /etc/udev/rules.d /etc/modprobe.d /etc/modules-load.d \
         /etc/wireplumber/wireplumber.conf.d
install -m 644 "${REPO_DIR}/config/xorg/10-edison-display.conf" /etc/X11/xorg.conf.d/
install -m 644 "${REPO_DIR}/config/udev/99-baytrail-i2c-nopm.rules" /etc/udev/rules.d/
install -m 644 "${REPO_DIR}/config/modprobe/blacklist-ftsc-i2c-hid.conf" /etc/modprobe.d/
if [ -f "${REPO_DIR}/config/modprobe/blacklist-atomisp-pm.conf" ]; then
  install -m 644 "${REPO_DIR}/config/modprobe/blacklist-atomisp-pm.conf" /etc/modprobe.d/
fi
if [ -f "${REPO_DIR}/config/modprobe/blacklist-ov5693.conf" ]; then
  install -m 644 "${REPO_DIR}/config/modprobe/blacklist-ov5693.conf" /etc/modprobe.d/
fi
if [ -f "${REPO_DIR}/config/wireplumber/51-edison-no-suspend.conf" ]; then
  install -m 644 "${REPO_DIR}/config/wireplumber/51-edison-no-suspend.conf" /etc/wireplumber/wireplumber.conf.d/
fi

cat << "MODEOF" > /etc/modules-load.d/edison-touch.conf
i2c-gpio
goodix_ts
uinput
i2c-dev
MODEOF

for mod in i2c-gpio goodix_ts uinput; do
  if [ -f /etc/modules ] && ! grep -qx "$mod" /etc/modules; then
    echo "$mod" >> /etc/modules
  fi
done

# --- 5. Scripts, i18n, soft low-freq WAV, licenses ---
msg step_bin
mkdir -p /usr/local/lib/edison-i18n /etc/edison-touch /usr/local/share/sounds \
         /usr/local/share/wallpapers/antix-touch /usr/local/share/doc/antix-touch/LICENSES
install -m 644 "${REPO_DIR}/i18n/edison_i18n.py" /usr/local/lib/edison-i18n/
install -m 644 "${REPO_DIR}/i18n/edison-i18n.sh" /usr/local/lib/edison-i18n/

for f in "${REPO_DIR}/scripts/"*; do
  [ -f "$f" ] && install -m 755 "$f" /usr/local/bin/
done

if [ -d "${REPO_DIR}/LICENSES" ]; then
  cp -a "${REPO_DIR}/LICENSES/"* /usr/local/share/doc/antix-touch/LICENSES/ 2>/dev/null || true
fi

# Generate soft, warm low-frequency WAV with 30ms silent preamble (zero DAC wake pop)
python3 /usr/local/bin/edison-gen-vol-sound.py /usr/local/share/sounds/edison-vol-pop.wav
chmod 644 /usr/local/share/sounds/edison-vol-pop.wav

echo "${UI_LANG}" > /etc/edison-touch/lang
echo "scroll_mode=${SCROLL_MODE}" > /etc/edison-touch/touch.conf

cat << SUDOEOF > /etc/sudoers.d/90-edison-touch
${TARGET_USER} ALL=(root) NOPASSWD: /usr/local/bin/touch-gestures.py, /usr/bin/monitor-sensor, /usr/bin/stdbuf, /usr/bin/nice, /usr/local/bin/edison-update-suite.sh, /usr/sbin/rfkill, /usr/bin/hciconfig
SUDOEOF
chmod 440 /etc/sudoers.d/90-edison-touch

# --- 6. EdisonTouch IceWM theme, orientation wallpapers, Onboard, Conky, Desktop shortcuts ---
msg step_ui
usermod -aG input,video,audio,bluetooth "${TARGET_USER}" 2>/dev/null || usermod -aG input "${TARGET_USER}" || true

# Build EdisonTouch IceWM theme system-wide
if [ -f "${REPO_DIR}/config/icewm/build-edison-touch-theme.py" ]; then
  python3 "${REPO_DIR}/config/icewm/build-edison-touch-theme.py" /usr/share/icewm/themes/EdisonTouch
fi

# Install orientation-aware antiX Touch wallpapers
if [ -d "${REPO_DIR}/config/wallpapers" ]; then
  for wp in "${REPO_DIR}/config/wallpapers/"*.jpg; do
    [ -f "$wp" ] && install -m 644 "$wp" /usr/local/share/wallpapers/antix-touch/
  done
fi

mkdir -p "${TARGET_HOME}/.config/edison-touch" \
         "${TARGET_HOME}/.config/zzzfm" \
         "${TARGET_HOME}/.icewm" \
         "${TARGET_HOME}/.local/share/onboard/themes" \
         "${TARGET_HOME}/.desktop-session" \
         "${TARGET_HOME}/Desktop" \
         "${TARGET_HOME}/Pictures"

echo "${UI_LANG}" > "${TARGET_HOME}/.config/edison-touch/lang"
echo "scroll_mode=${SCROLL_MODE}" > "${TARGET_HOME}/.config/edison-touch/touch.conf"

echo 'Theme="EdisonTouch/default.theme"' > "${TARGET_HOME}/.icewm/theme"

install -m 644 "${REPO_DIR}/config/conky/conkyrc" "${TARGET_HOME}/.conkyrc"
install -m 644 "${REPO_DIR}/config/onboard/EdisonTouch.theme" "${TARGET_HOME}/.local/share/onboard/themes/"
install -m 644 "${REPO_DIR}/config/onboard/EdisonTouch.colors" "${TARGET_HOME}/.local/share/onboard/themes/"

# Merge touch-friendly IceWM prefoverride settings cleanly
touch "${TARGET_HOME}/.icewm/prefoverride"
while IFS= read -r line; do
  [ -z "$line" ] && continue
  [[ "$line" == \#* ]] && continue
  key="${line%%=*}"
  if grep -q "^${key}=" "${TARGET_HOME}/.icewm/prefoverride"; then
    sed -i "s|^${key}=.*|${line}|" "${TARGET_HOME}/.icewm/prefoverride"
  else
    echo "$line" >> "${TARGET_HOME}/.icewm/prefoverride"
  fi
done < "${REPO_DIR}/config/icewm/prefoverride"

# Set default orientation-aware antiX Touch wallpaper (override wallpaper-list.conf, GRUB, and Slimski so grey antiX default never flashes)
WP_DEFAULT="/usr/local/share/wallpapers/antix-touch/antix-touch-landscape.jpg"
if [ -f "$WP_DEFAULT" ]; then
  cat << WPEOF > "${TARGET_HOME}/.desktop-session/wallpaper.conf"
TYPE=image
STYLE=fill
COLOR=#0f172a
IMAGE=${WP_DEFAULT}
WPEOF
  cat << WLEOF > "${TARGET_HOME}/.desktop-session/wallpaper-list.conf"
zzz-fluxbox=${WP_DEFAULT}
rox-fluxbox=${WP_DEFAULT}
fluxbox=${WP_DEFAULT}
space-fluxbox=${WP_DEFAULT}
zzz-icewm=${WP_DEFAULT}
rox-icewm=${WP_DEFAULT}
icewm=${WP_DEFAULT}
space-icewm=${WP_DEFAULT}
zzz-jwm=${WP_DEFAULT}
rox-jwm=${WP_DEFAULT}
jwm=${WP_DEFAULT}
space-jwm=${WP_DEFAULT}
WLEOF
  if [ -f /usr/share/desktop-session/desktop-session-wallpaper/wallpaper-list.conf ]; then
    sed -i "s|=.*|=${WP_DEFAULT}|" /usr/share/desktop-session/desktop-session-wallpaper/wallpaper-list.conf 2>/dev/null || true
  fi
  python3 - "$WP_DEFAULT" << 'PYWP' 2>/dev/null || true
import os, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
def save_cf(tw, th, dst, fmt, **kw):
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(round(im.width * scale)), int(round(im.height * scale))
    r = im.resize((nw, nh), Image.LANCZOS)
    l, t = (nw - tw) // 2, (nh - th) // 2
    r.crop((l, t, l + tw, t + th)).save(dst, fmt, **kw)
if os.path.isdir("/usr/share/wallpaper/grub"):
    save_cf(1024, 768, "/usr/share/wallpaper/grub/back.png", "PNG", optimize=True)
for st in ("default", "antiX"):
    p = f"/usr/share/slimski/themes/{st}"
    if os.path.isdir(p):
        save_cf(1280, 800, f"{p}/background.jpg", "JPEG", quality=92)
PYWP
  touch "${TARGET_HOME}/.config/zzzfm/session"
  for kv in "show_wallpaper=1" "wallpaper_mode=4" "wallpaper=${WP_DEFAULT}"; do
    k="${kv%%=*}"
    if grep -q "^${k}=" "${TARGET_HOME}/.config/zzzfm/session"; then
      sed -i "s|^${k}=.*|${kv}|" "${TARGET_HOME}/.config/zzzfm/session"
    else
      echo "${kv}" >> "${TARGET_HOME}/.config/zzzfm/session"
    fi
  done
fi

# Desktop shortcut for antiX Touch Camera App & Script Updater
cat << 'CAMEOF' > "${TARGET_HOME}/Desktop/antix-touch-camera.desktop"
[Desktop Entry]
Type=Application
Name=Camera
Name[es]=Cámara
Name[fr]=Caméra
Name[zh_CN]=相机
Name[ja]=カメラ
Exec=/usr/local/bin/edison-camera-app.py
Icon=camera-photo
Terminal=false
Categories=AudioVideo;Photography;
CAMEOF

cat << 'UPDEOF' > "${TARGET_HOME}/Desktop/antix-touch-updater.desktop"
[Desktop Entry]
Type=Application
Name=Update Touch Scripts
Name[es]=Actualizar Scripts
Name[fr]=Mettre à jour Scripts
Name[zh_CN]=更新脚本
Name[ja]=スクリプト更新
Exec=/usr/local/bin/edison-update-suite.sh --gui
Icon=system-software-update
Terminal=false
Categories=System;
UPDEOF
chmod +x "${TARGET_HOME}/Desktop/antix-touch-camera.desktop" "${TARGET_HOME}/Desktop/antix-touch-updater.desktop"

STARTUP_FILE="${TARGET_HOME}/.desktop-session/startup"
[ ! -f "$STARTUP_FILE" ] && STARTUP_FILE="${TARGET_HOME}/.icewm/startup"
touch "$STARTUP_FILE"
chmod +x "$STARTUP_FILE"
if ! grep -q "touch-gestures.py" "$STARTUP_FILE"; then
  cat << 'STARTEOF' >> "$STARTUP_FILE"

# === antiX Touch / bq Edison 3 Mini Suite ===
echo "right" > /tmp/edison_rot
sudo nice -n -20 env DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority" /usr/local/bin/touch-gestures.py &
/usr/local/bin/tablet-autorotate.sh &
xcompmgr -n &
(sleep 1 && /usr/local/bin/edison-volume.sh init) &
(sleep 2 && /usr/local/bin/edison-power-osd.py) &
(sleep 3 && conky) &
STARTEOF
fi

chown -R "${TARGET_USER}:${TARGET_USER}" \
  "${TARGET_HOME}/.config/edison-touch" \
  "${TARGET_HOME}/.config/zzzfm" \
  "${TARGET_HOME}/.icewm" \
  "${TARGET_HOME}/.local/share/onboard" \
  "${TARGET_HOME}/.desktop-session" \
  "${TARGET_HOME}/.conkyrc" \
  "${TARGET_HOME}/Desktop" \
  "${TARGET_HOME}/Pictures" \
  "${STARTUP_FILE}"

# --- 7. Optional extras ---
msg step_extra
if [ "${INSTALL_EXTRAS}" -eq 1 ]; then
  apt-get install -y --no-install-recommends \
    epiphany-browser remmina remmina-plugin-rdp remmina-plugin-vnc \
    udevil exfatprogs ntfs-3g || true
fi

udevadm control --reload-rules 2>/dev/null || true

echo ""
msg done
echo ""
