#!/usr/bin/env bash
# ==============================================================================
# bq Edison 3 Mini (Intel Atom Z3735F Bay Trail) Post-Install Suite
# Compatible with antiX Linux & Debian-based distros using IceWM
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

# Parse CLI flags
for arg in "$@"; do
  case "$arg" in
    --lang=*)      INSTALL_LANG="${arg#*=}" ;;
    --scroll=*)    SCROLL_MODE="${arg#*=}" ;;
    --with-extras) INSTALL_EXTRAS=1 ;;
    -y|--yes)      AUTO_YES=1 ;;
    -h|--help)
      cat << "USAGE"
Usage: sudo ./install.sh [OPTIONS]

Post-installation hardware enablement & touch UX suite for the bq Edison 3 Mini
(Intel Atom Z3735F Bay Trail) running antiX or Debian + IceWM.

Options:
  --lang=CODE      Interface language: en (default), es, fr, zh, ja
  --scroll=MODE    2-finger scroll direction: natural (default) or normal
  --with-extras    Also install GNOME Web (AdBlock), Remmina (Win/Mac 2nd screen),
                   and exFAT/NTFS USB/SD automount support
  -y, --yes        Non-interactive mode (accept defaults)
  -h, --help       Show this help message
USAGE
      exit 0
      ;;
  esac
done

# Language helper (default: en)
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
    en:banner)   echo "=== bq Edison 3 Mini — Linux Post-Install Suite (antiX / Debian + IceWM) ===" ;;
    es:banner)   echo "=== bq Edison 3 Mini — Post-instalación Linux (antiX / Debian + IceWM) ===" ;;
    fr:banner)   echo "=== bq Edison 3 Mini — Suite Post-Installation Linux (antiX / Debian + IceWM) ===" ;;
    zh:banner)   echo "=== bq Edison 3 Mini — Linux 安装后配置套件 (antiX / Debian + IceWM) ===" ;;
    ja:banner)   echo "=== bq Edison 3 Mini — Linux インストール後セットアップ (antiX / Debian + IceWM) ===" ;;

    en:need_root) echo "Please run this script with sudo: sudo ./install.sh" ;;
    es:need_root) echo "Ejecuta este script con sudo: sudo ./install.sh" ;;
    fr:need_root) echo "Veuillez exécuter ce script avec sudo : sudo ./install.sh" ;;
    zh:need_root) echo "请使用 sudo 运行此脚本：sudo ./install.sh" ;;
    ja:need_root) echo "sudo を付けて実行してください: sudo ./install.sh" ;;

    en:step_pkgs) echo "[1/8] Installing required packages (acpica-tools, iio-sensor-proxy, onboard, yad, conky, xcompmgr, feh)..." ;;
    es:step_pkgs) echo "[1/8] Instalando paquetes necesarios (acpica-tools, iio-sensor-proxy, onboard, yad, conky, xcompmgr, feh)..." ;;
    fr:step_pkgs) echo "[1/8] Installation des paquets requis (acpica-tools, iio-sensor-proxy, onboard, yad, conky, xcompmgr, feh)..." ;;
    zh:step_pkgs) echo "[1/8] 正在安装必需软件包 (acpica-tools, iio-sensor-proxy, onboard, yad, conky, xcompmgr, feh)..." ;;
    ja:step_pkgs) echo "[1/8] 必要なパッケージをインストールしています..." ;;

    en:step_acpi) echo "[2/8] Compiling ACPI i2c-gpio SSDT override (/boot/acpi_goodix.cpio) for Goodix GT9271..." ;;
    es:step_acpi) echo "[2/8] Compilando tabla ACPI i2c-gpio (/boot/acpi_goodix.cpio) para Goodix GT9271..." ;;
    fr:step_acpi) echo "[2/8] Compilation de la table ACPI i2c-gpio (/boot/acpi_goodix.cpio) pour Goodix GT9271..." ;;
    zh:step_acpi) echo "[2/8] 正在编译 Goodix GT9271 专用 ACPI i2c-gpio 覆盖表 (/boot/acpi_goodix.cpio)..." ;;
    ja:step_acpi) echo "[2/8] Goodix GT9271 用 ACPI i2c-gpio オーバーライド (/boot/acpi_goodix.cpio) をコンパイル中..." ;;

    en:step_grub) echo "[3/8] Configuring GRUB (ACPI initrd preload + Bay Trail C-state stability)..." ;;
    es:step_grub) echo "[3/8] Configurando GRUB (precarga ACPI initrd + estabilidad C-states Bay Trail)..." ;;
    fr:step_grub) echo "[3/8] Configuration de GRUB (préchargement ACPI initrd + stabilité C-states Bay Trail)..." ;;
    zh:step_grub) echo "[3/8] 正在配置 GRUB（预加载 ACPI initrd 与 Bay Trail C-state 稳定性参数）..." ;;
    ja:step_grub) echo "[3/8] GRUB 設定を更新中 (ACPI initrd 事前読込・Bay Trail C-state 安定化)..." ;;

    en:step_sys)  echo "[4/8] Installing Xorg display config, udev rules, modprobe blacklist & kernel modules..." ;;
    es:step_sys)  echo "[4/8] Instalando configuración Xorg, reglas udev, blacklist modprobe y módulos del kernel..." ;;
    fr:step_sys)  echo "[4/8] Installation de la configuration Xorg, règles udev, blacklist modprobe et modules noyau..." ;;
    zh:step_sys)  echo "[4/8] 正在安装 Xorg 显示配置、udev 规则、modprobe 黑名单与内核模块配置..." ;;
    ja:step_sys)  echo "[4/8] Xorg 設定・udev ルール・modprobe ブラックリスト・カーネルモジュールを設定中..." ;;

    en:step_bin)  echo "[5/8] Installing touch controller, auto-rotation overlay, OSD pills & 5-language i18n..." ;;
    es:step_bin)  echo "[5/8] Instalando controlador táctil, pantalla de giro, pills OSD y traducciones (5 idiomas)..." ;;
    fr:step_bin)  echo "[5/8] Installation du contrôleur tactile, écran de rotation, OSD et traductions (5 langues)..." ;;
    zh:step_bin)  echo "[5/8] 正在安装触摸手势控制器、旋转过渡界面、OSD 提示条及 5 国语言包..." ;;
    ja:step_bin)  echo "[5/8] タッチコントローラ・回転オーバーレイ・OSD・5言語翻訳をインストール中..." ;;

    en:step_ui)   echo "[6/8] Configuring IceWM touch submenus, Onboard dark theme, Conky widget & user permissions..." ;;
    es:step_ui)   echo "[6/8] Configurando submenús táctiles IceWM, tema oscuro Onboard, widget Conky y permisos..." ;;
    fr:step_ui)   echo "[6/8] Configuration d'IceWM tactile, thème sombre Onboard, widget Conky et permissions..." ;;
    zh:step_ui)   echo "[6/8] 正在配置 IceWM 触控子菜单、Onboard 暗色主题、Conky 小部件与用户权限..." ;;
    ja:step_ui)   echo "[6/8] IceWM タッチメニュー・Onboard テーマ・Conky ウィジェット・権限を設定中..." ;;

    en:step_extra) echo "[7/8] Optional extras (GNOME Web AdBlock, Remmina 2nd screen, exFAT/NTFS automount)..." ;;
    es:step_extra) echo "[7/8] Extras opcionales (GNOME Web AdBlock, Remmina 2.ª pantalla, automontaje exFAT/NTFS)..." ;;
    fr:step_extra) echo "[7/8] Extras optionnels (GNOME Web AdBlock, Remmina 2e écran, montage auto exFAT/NTFS)..." ;;
    zh:step_extra) echo "[7/8] 可选组件（GNOME Web 广告拦截、Remmina 副屏、exFAT/NTFS 自动挂载）..." ;;
    ja:step_extra) echo "[7/8] オプション機能 (GNOME Web AdBlock・Remmina セカンド画面・exFAT/NTFS 自動マウント)..." ;;

    en:done)      echo "[8/8] Installation complete! Please perform a FULL cold power-off (5s) and power-on to activate the ACPI i2c-gpio touchscreen override." ;;
    es:done)      echo "[8/8] ¡Instalación completada! Haz un apagado completo (~5 s) y vuelve a encender para activar el driver ACPI i2c-gpio del táctil." ;;
    fr:done)      echo "[8/8] Installation terminée ! Effectuez un arrêt complet (~5 s) puis rallumez pour activer la table ACPI i2c-gpio." ;;
    zh:done)      echo "[8/8] 安装完成！请完全关机（等待约 5 秒）后重新开机，以激活触摸屏 ACPI i2c-gpio 覆盖表。" ;;
    ja:done)      echo "[8/8] インストール完了！ACPI i2c-gpio タッチパネル設定を有効化するため、完全シャットダウン（約5秒）後に再起動してください。" ;;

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

# Interactive extras prompt if not --yes and not already passed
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
  acpica-tools cpio i2c-tools iio-sensor-proxy \
  python3 python3-gi gir1.2-gtk-3.0 python3-cairo \
  onboard yad xdotool xcompmgr feh x11-xserver-utils xinput \
  conky-std libglib2.0-bin fonts-noto-core

# --- 2. Compile ACPI i2c-gpio SSDT override (/boot/acpi_goodix.cpio) ---
msg step_acpi
TMP_ACPI="$(mktemp -d)"
trap 'rm -rf "$TMP_ACPI"' EXIT
mkdir -p "${TMP_ACPI}/kernel/firmware/acpi"
iasl -p "${TMP_ACPI}/kernel/firmware/acpi/ssdt_goodix" "${REPO_DIR}/acpi/ssdt_goodix_i2cgpio.dsl"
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

# --- 4. Xorg, udev, modprobe, modules ---
msg step_sys
mkdir -p /etc/X11/xorg.conf.d /etc/udev/rules.d /etc/modprobe.d /etc/modules-load.d
install -m 644 "${REPO_DIR}/config/xorg/10-edison-display.conf" /etc/X11/xorg.conf.d/
install -m 644 "${REPO_DIR}/config/udev/99-baytrail-i2c-nopm.rules" /etc/udev/rules.d/
install -m 644 "${REPO_DIR}/config/modprobe/blacklist-ftsc-i2c-hid.conf" /etc/modprobe.d/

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

# --- 5. Scripts & i18n ---
msg step_bin
mkdir -p /usr/local/lib/edison-i18n /etc/edison-touch
install -m 644 "${REPO_DIR}/i18n/edison_i18n.py" /usr/local/lib/edison-i18n/
install -m 644 "${REPO_DIR}/i18n/edison-i18n.sh" /usr/local/lib/edison-i18n/

for f in "${REPO_DIR}/scripts/"*; do
  install -m 755 "$f" /usr/local/bin/
done

# Generate pleasant warm pop feedback WAV for volume changes (physical & touch)
mkdir -p /usr/local/share/sounds
python3 - << 'WAVEOF'
import math, struct, wave
sr = 48000
dur = 0.075
n = int(sr * dur)
with wave.open("/usr/local/share/sounds/edison-vol-pop.wav", "w") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * min(1.0, t / 0.006)) if t < 0.006 else math.exp(-(t - 0.006) / 0.018)
        f1 = 520.0 + 180.0 * math.exp(-t / 0.012)
        s = (0.72 * math.sin(2.0 * math.pi * f1 * t)
           + 0.22 * math.sin(2.0 * math.pi * (f1 * 2.0) * t)
           + 0.06 * math.sin(2.0 * math.pi * (f1 * 3.0) * t)) * env * 0.55
        frames += struct.pack("<h", max(-32767, min(32767, int(s * 32767))))
    w.writeframes(frames)
WAVEOF
chmod 644 /usr/local/share/sounds/edison-vol-pop.wav

echo "${UI_LANG}" > /etc/edison-touch/lang
echo "scroll_mode=${SCROLL_MODE}" > /etc/edison-touch/touch.conf

# Allow passwordless execution of touch-gestures.py and monitor-sensor for target user
cat << SUDOEOF > /etc/sudoers.d/90-edison-touch
${TARGET_USER} ALL=(root) NOPASSWD: /usr/local/bin/touch-gestures.py, /usr/bin/monitor-sensor, /usr/bin/stdbuf, /usr/bin/nice
SUDOEOF
chmod 440 /etc/sudoers.d/90-edison-touch

# --- 6. User desktop configs (IceWM, Onboard, Conky, input group) ---
msg step_ui
usermod -aG input "${TARGET_USER}" || true

mkdir -p "${TARGET_HOME}/.config/edison-touch" \
         "${TARGET_HOME}/.icewm" \
         "${TARGET_HOME}/.local/share/onboard/themes" \
         "${TARGET_HOME}/.desktop-session"

echo "${UI_LANG}" > "${TARGET_HOME}/.config/edison-touch/lang"
echo "scroll_mode=${SCROLL_MODE}" > "${TARGET_HOME}/.config/edison-touch/touch.conf"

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

# Wallpaper fill-height default for antiX / zzzFM
if [ -f "${TARGET_HOME}/.desktop-session/wallpaper.conf" ]; then
  sed -i 's/^STYLE=.*/STYLE=fill/' "${TARGET_HOME}/.desktop-session/wallpaper.conf"
fi
if [ -f "${TARGET_HOME}/.config/zzzfm/session" ]; then
  if grep -q '^wallpaper_mode=' "${TARGET_HOME}/.config/zzzfm/session"; then
    sed -i 's/^wallpaper_mode=.*/wallpaper_mode=4/' "${TARGET_HOME}/.config/zzzfm/session"
  else
    sed -i '/^show_wallpaper=/a wallpaper_mode=4' "${TARGET_HOME}/.config/zzzfm/session" 2>/dev/null || true
  fi
fi

# Add startup hooks (antiX ~/.desktop-session/startup or generic ~/.icewm/startup)
STARTUP_FILE="${TARGET_HOME}/.desktop-session/startup"
[ ! -f "$STARTUP_FILE" ] && STARTUP_FILE="${TARGET_HOME}/.icewm/startup"
touch "$STARTUP_FILE"
chmod +x "$STARTUP_FILE"
if ! grep -q "touch-gestures.py" "$STARTUP_FILE"; then
  cat << 'STARTEOF' >> "$STARTUP_FILE"

# === bq Edison 3 Mini Touch, Rotation & OSD Suite ===
echo "right" > /tmp/edison_rot
sudo nice -n -20 env DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority" /usr/local/bin/touch-gestures.py &
/usr/local/bin/tablet-autorotate.sh &
xcompmgr -n &
(sleep 2 && /usr/local/bin/edison-power-osd.py) &
(sleep 3 && conky) &
STARTEOF
fi

chown -R "${TARGET_USER}:${TARGET_USER}" \
  "${TARGET_HOME}/.config/edison-touch" \
  "${TARGET_HOME}/.icewm" \
  "${TARGET_HOME}/.local/share/onboard" \
  "${TARGET_HOME}/.conkyrc" \
  "${STARTUP_FILE}"

# --- 7. Optional extras ---
msg step_extra
if [ "${INSTALL_EXTRAS}" -eq 1 ]; then
  apt-get install -y --no-install-recommends \
    epiphany-browser remmina remmina-plugin-rdp remmina-plugin-vnc \
    udevil exfatprogs ntfs-3g || true
fi

# Reload udev rules
udevadm control --reload-rules 2>/dev/null || true

echo ""
msg done
echo ""
