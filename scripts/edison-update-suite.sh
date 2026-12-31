#!/usr/bin/env bash
# ==============================================================================
# antiX Touch — GitHub Script Suite Updater
# Official OS & kernel updates come directly from antiX / Debian repositories.
# This tool updates ONLY the antiX Touch / bq Edison 3 Mini userland scripts,
# i18n translations, EdisonTouch IceWM theme, and default wallpapers from GitHub.
# ==============================================================================
set -euo pipefail

[ -f /usr/local/lib/edison-i18n/edison-i18n.sh ] && . /usr/local/lib/edison-i18n/edison-i18n.sh

REPO_OWNER="christiancabrero"
REPO_NAME="bq-edison-3-mini-linux"
BRANCH="${EDISON_UPDATE_BRANCH:-main}"
TARBALL_URL="https://github.com/${REPO_OWNER}/${REPO_NAME}/archive/refs/heads/${BRANCH}.tar.gz"
API_URL="https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/commits/${BRANCH}"
VERSION_FILE="/etc/edison-touch/suite-version"

CHECK_ONLY=0
GUI_MODE=0
for arg in "$@"; do
  case "$arg" in
    --check) CHECK_ONLY=1 ;;
    --gui)   GUI_MODE=1 ;;
  esac
done

tr_or() {
  if declare -f edison_tr >/dev/null 2>&1; then
    edison_tr "$1"
  else
    echo "$2"
  fi
}

notify_msg() {
  local text="$1"
  echo "$text"
  if [ "$GUI_MODE" -eq 1 ] && [ -n "${DISPLAY:-}" ] && command -v yad >/dev/null 2>&1; then
    yad --info --title="$(tr_or upd_title "antiX Touch Script Updater")" \
      --width=440 --center --text="$text" --button="OK:0" 2>/dev/null || true
  fi
}

if [ "$CHECK_ONLY" -eq 1 ]; then
  LOCAL_SHA="$(cat "$VERSION_FILE" 2>/dev/null || echo "unknown")"
  REMOTE_SHA="$(curl -fsSL --max-time 8 "$API_URL" 2>/dev/null | sed -n 's/.*"sha": "\([0-9a-f]\{12\}\).*/\1/p' | head -n1 || echo "unreachable")"
  echo "Installed: ${LOCAL_SHA}"
  echo "Latest (${BRANCH}): ${REMOTE_SHA}"
  exit 0
fi

if [ "${EUID}" -ne 0 ]; then
  if command -v sudo >/dev/null 2>&1; then
    exec sudo -E "$0" "$@"
  else
    notify_msg "$(tr_or upd_err_root "Root privileges required. Run with sudo.")"
    exit 1
  fi
fi

echo "$(tr_or upd_downloading "Downloading latest antiX Touch scripts from GitHub...")"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

if ! curl -fsSL --max-time 30 "$TARBALL_URL" -o "${TMP_DIR}/suite.tar.gz"; then
  notify_msg "$(tr_or upd_err_net "Could not reach GitHub. Check your Wi-Fi connection and try again.")"
  exit 1
fi

tar -xzf "${TMP_DIR}/suite.tar.gz" -C "${TMP_DIR}"
SRC_DIR="$(find "${TMP_DIR}" -maxdepth 1 -mindepth 1 -type d | head -n1)"
if [ -z "$SRC_DIR" ] || [ ! -d "${SRC_DIR}/scripts" ]; then
  notify_msg "$(tr_or upd_err_net "Downloaded archive was invalid.")"
  exit 1
fi

echo "$(tr_or upd_installing "Installing updated scripts, translations, and theme...")"

mkdir -p /usr/local/bin /usr/local/lib/edison-i18n /usr/local/share/wallpapers/antix-touch /etc/edison-touch

for f in "${SRC_DIR}/scripts/"*; do
  [ -f "$f" ] && install -m 755 "$f" /usr/local/bin/
done

for f in "${SRC_DIR}/i18n/"*; do
  [ -f "$f" ] && install -m 644 "$f" /usr/local/lib/edison-i18n/
done

if [ -d "${SRC_DIR}/config/wallpapers" ]; then
  for wp in "${SRC_DIR}/config/wallpapers/"*.jpg; do
    [ -f "$wp" ] && install -m 644 "$wp" /usr/local/share/wallpapers/antix-touch/
  done
fi

if [ -f "${SRC_DIR}/config/wireplumber/51-edison-no-suspend.conf" ]; then
  mkdir -p /etc/wireplumber/wireplumber.conf.d
  install -m 644 "${SRC_DIR}/config/wireplumber/51-edison-no-suspend.conf" /etc/wireplumber/wireplumber.conf.d/
fi

if [ -f "${SRC_DIR}/config/icewm/build-edison-touch-theme.py" ]; then
  python3 "${SRC_DIR}/config/icewm/build-edison-touch-theme.py" /usr/share/icewm/themes/EdisonTouch >/dev/null 2>&1 || true
fi

if [ -x /usr/local/bin/edison-gen-vol-sound.py ]; then
  python3 /usr/local/bin/edison-gen-vol-sound.py /usr/local/share/sounds/edison-vol-pop.wav >/dev/null 2>&1 || true
fi

REMOTE_SHA="$(curl -fsSL --max-time 6 "$API_URL" 2>/dev/null | sed -n 's/.*"sha": "\([0-9a-f]\{12\}\).*/\1/p' | head -n1 || date +%Y%m%d)"
echo "${REMOTE_SHA}" > "$VERSION_FILE"

notify_msg "$(tr_or upd_done "antiX Touch scripts updated successfully! Official OS packages continue updating via apt.")"
