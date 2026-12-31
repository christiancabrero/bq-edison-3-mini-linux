#!/bin/bash
# Shared i18n helper for bq Edison 3 Mini Linux scripts (default: en)

edison_get_lang() {
  local raw=""
  if [ -n "${EDISON_LANG:-}" ]; then
    raw="$EDISON_LANG"
  elif [ -f "$HOME/.config/edison-touch/lang" ]; then
    raw=$(cat "$HOME/.config/edison-touch/lang" 2>/dev/null)
  elif [ -f /etc/edison-touch/lang ]; then
    raw=$(cat /etc/edison-touch/lang 2>/dev/null)
  else
    raw="${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}"
  fi
  raw=$(printf "%s" "$raw" | tr "[:upper:]" "[:lower:]" | sed "s/[._-].*//" | tr -d " \r\n")
  case "$raw" in
    en|es|fr|zh|ja) printf "%s" "$raw" ;;
    *) printf "en" ;;
  esac
}

edison_tr() {
  local key="$1"
  local lang="${EDISON_I18N_LANG:-$(edison_get_lang)}"
  case "${lang}:${key}" in
    # --- Conky / Status ---
    en:hdr_power) echo "BATTERY & POWER" ;;
    es:hdr_power) echo "BATERÍA Y ENERGÍA" ;;
    fr:hdr_power) echo "BATTERIE ET ÉNERGIE" ;;
    zh:hdr_power) echo "电池与电源" ;;
    ja:hdr_power) echo "バッテリー・電源" ;;

    en:hdr_wifi) echo "WI-FI NETWORK (wlan0)" ;;
    es:hdr_wifi) echo "RED WI-FI (wlan0)" ;;
    fr:hdr_wifi) echo "RÉSEAU WI-FI (wlan0)" ;;
    zh:hdr_wifi) echo "无线网络 (wlan0)" ;;
    ja:hdr_wifi) echo "Wi-Fi ネットワーク (wlan0)" ;;

    en:hdr_sys) echo "SYSTEM" ;;
    es:hdr_sys) echo "SISTEMA" ;;
    fr:hdr_sys) echo "SYSTÈME" ;;
    zh:hdr_sys) echo "系统状态" ;;
    ja:hdr_sys) echo "システム" ;;

    en:lbl_state) echo "State:" ;;
    es:lbl_state) echo "Estado:" ;;
    fr:lbl_state) echo "État:" ;;
    zh:lbl_state) echo "状态:" ;;
    ja:lbl_state) echo "状態:" ;;

    en:lbl_level) echo "Level:" ;;
    es:lbl_level) echo "Nivel:" ;;
    fr:lbl_level) echo "Niveau:" ;;
    zh:lbl_level) echo "电量:" ;;
    ja:lbl_level) echo "残量:" ;;

    en:lbl_net) echo "Network:" ;;
    es:lbl_net) echo "Red:" ;;
    fr:lbl_net) echo "Réseau:" ;;
    zh:lbl_net) echo "网络:" ;;
    ja:lbl_net) echo "接続先:" ;;

    en:lbl_signal) echo "Signal:" ;;
    es:lbl_signal) echo "Señal:" ;;
    fr:lbl_signal) echo "Signal:" ;;
    zh:lbl_signal) echo "信号:" ;;
    ja:lbl_signal) echo "電波:" ;;

    en:lbl_up) echo "Up:" ;;
    es:lbl_up) echo "Subida:" ;;
    fr:lbl_up) echo "Envoi:" ;;
    zh:lbl_up) echo "上传:" ;;
    ja:lbl_up) echo "送信:" ;;

    en:lbl_down) echo "Down:" ;;
    es:lbl_down) echo "Bajada:" ;;
    fr:lbl_down) echo "Récep.:" ;;
    zh:lbl_down) echo "下载:" ;;
    ja:lbl_down) echo "受信:" ;;

    en:lbl_disk) echo "Disk /:" ;;
    es:lbl_disk) echo "Disco /:" ;;
    fr:lbl_disk) echo "Disque /:" ;;
    zh:lbl_disk) echo "磁盘 /:" ;;
    ja:lbl_disk) echo "ディスク /:" ;;

    en:bat_full) echo "Full" ;;
    es:bat_full) echo "Completa" ;;
    fr:bat_full) echo "Pleine" ;;
    zh:bat_full) echo "已充满" ;;
    ja:bat_full) echo "満充電" ;;

    en:bat_chg) echo "Charging +" ;;
    es:bat_chg) echo "Cargando +" ;;
    fr:bat_chg) echo "Charge +" ;;
    zh:bat_chg) echo "充电中 +" ;;
    ja:bat_chg) echo "充電中 +" ;;

    en:bat_dis) echo "Battery" ;;
    es:bat_dis) echo "Batería" ;;
    fr:bat_dis) echo "Batterie" ;;
    zh:bat_dis) echo "电池供电" ;;
    ja:bat_dis) echo "バッテリー" ;;

    en:wifi_off) echo "Disconnected" ;;
    es:wifi_off) echo "Desconectada" ;;
    fr:wifi_off) echo "Déconnecté" ;;
    zh:wifi_off) echo "未连接" ;;
    ja:wifi_off) echo "未接続" ;;

    en:no_ip) echo "No IP" ;;
    es:no_ip) echo "Sin IP" ;;
    fr:no_ip) echo "Sans IP" ;;
    zh:no_ip) echo "无 IP" ;;
    ja:no_ip) echo "IP なし" ;;

    # --- Onboard Keyboard Menu ---
    en:kbd_title) echo "Touch Keyboard Options" ;;
    es:kbd_title) echo "Opciones del Teclado Táctil" ;;
    fr:kbd_title) echo "Options du clavier tactile" ;;
    zh:kbd_title) echo "触摸键盘选项" ;;
    ja:kbd_title) echo "タッチキーボード設定" ;;

    en:kbd_action) echo "Action" ;;
    es:kbd_action) echo "Acción" ;;
    fr:kbd_action) echo "Action" ;;
    zh:kbd_action) echo "操作" ;;
    ja:kbd_action) echo "操作" ;;

    en:kbd_toggle) echo "[K]  Show / Hide keyboard" ;;
    es:kbd_toggle) echo "[K]  Mostrar / Ocultar teclado" ;;
    fr:kbd_toggle) echo "[K]  Afficher / Masquer le clavier" ;;
    zh:kbd_toggle) echo "[K]  显示 / 隐藏键盘" ;;
    ja:kbd_toggle) echo "[K]  キーボードを表示 / 非表示" ;;

    en:kbd_dock) echo "▼    Dock bottom (full width)" ;;
    es:kbd_dock) echo "▼    Fijar abajo (ancho completo)" ;;
    fr:kbd_dock) echo "▼    Ancrer en bas (pleine largeur)" ;;
    zh:kbd_dock) echo "▼    固定在底部（全宽）" ;;
    ja:kbd_dock) echo "▼    下部に固定（全幅）" ;;

    en:kbd_dock_tr) echo "◌    Dock bottom transparent (full width)" ;;
    es:kbd_dock_tr) echo "◌    Fijar abajo transparente (ancho completo)" ;;
    fr:kbd_dock_tr) echo "◌    Ancrer en bas transparent (pleine largeur)" ;;
    zh:kbd_dock_tr) echo "◌    底部透明固定（全宽）" ;;
    ja:kbd_dock_tr) echo "◌    下部に透過固定（全幅）" ;;

    en:kbd_float) echo "▣    Floating mode (centered & draggable)" ;;
    es:kbd_float) echo "▣    Modo flotante (centrado y arrastrable)" ;;
    fr:kbd_float) echo "▣    Mode flottant (centré et déplaçable)" ;;
    zh:kbd_float) echo "▣    悬浮模式（居中可拖动）" ;;
    ja:kbd_float) echo "▣    フローティング（中央・移動可）" ;;

    en:kbd_bl) echo "↙    Bottom-left corner (floating)" ;;
    es:kbd_bl) echo "↙    Esquina inferior izquierda (flotante)" ;;
    fr:kbd_bl) echo "↙    Coin inférieur gauche (flottant)" ;;
    zh:kbd_bl) echo "↙    左下角（悬浮）" ;;
    ja:kbd_bl) echo "↙    左下隅（フローティング）" ;;

    en:kbd_br) echo "↘    Bottom-right corner (floating)" ;;
    es:kbd_br) echo "↘    Esquina inferior derecha (flotante)" ;;
    fr:kbd_br) echo "↘    Coin inférieur droit (flottant)" ;;
    zh:kbd_br) echo "↘    右下角（悬浮）" ;;
    ja:kbd_br) echo "↘    右下隅（フローティング）" ;;

    en:kbd_tl) echo "↖    Top-left corner (floating)" ;;
    es:kbd_tl) echo "↖    Esquina superior izquierda (flotante)" ;;
    fr:kbd_tl) echo "↖    Coin supérieur gauche (flottant)" ;;
    zh:kbd_tl) echo "↖    左上角（悬浮）" ;;
    ja:kbd_tl) echo "↖    左上隅（フローティング）" ;;

    en:kbd_tr) echo "↗    Top-right corner (floating)" ;;
    es:kbd_tr) echo "↗    Esquina superior derecha (flotante)" ;;
    fr:kbd_tr) echo "↗    Coin supérieur droit (flottant)" ;;
    zh:kbd_tr) echo "↗    右上角（悬浮）" ;;
    ja:kbd_tr) echo "↗    右上隅（フローティング）" ;;

    en:kbd_lay_compact) echo "≡    Layout: Compact (recommended)" ;;
    es:kbd_lay_compact) echo "≡    Distribución: Compacto (recomendado)" ;;
    fr:kbd_lay_compact) echo "≡    Disposition : Compact (recommandé)" ;;
    zh:kbd_lay_compact) echo "≡    布局：紧凑（推荐）" ;;
    ja:kbd_lay_compact) echo "≡    配列：コンパクト（推奨）" ;;

    en:kbd_lay_full) echo "≡    Layout: Full Keyboard" ;;
    es:kbd_lay_full) echo "≡    Distribución: Teclado completo (Full)" ;;
    fr:kbd_lay_full) echo "≡    Disposition : Clavier complet (Full)" ;;
    zh:kbd_lay_full) echo "≡    布局：完整键盘 (Full)" ;;
    ja:kbd_lay_full) echo "≡    配列：フルキーボード (Full)" ;;

    en:kbd_lay_small) echo "≡    Layout: Small + Symbols" ;;
    es:kbd_lay_small) echo "≡    Distribución: Pequeño + Símbolos (Small)" ;;
    fr:kbd_lay_small) echo "≡    Disposition : Petit + Symboles (Small)" ;;
    zh:kbd_lay_small) echo "≡    布局：精简 + 符号 (Small)" ;;
    ja:kbd_lay_small) echo "≡    配列：スモール + 記号 (Small)" ;;

    en:kbd_lay_phone) echo "≡    Layout: Phone style" ;;
    es:kbd_lay_phone) echo "≡    Distribución: Tipo móvil (Phone)" ;;
    fr:kbd_lay_phone) echo "≡    Disposition : Style mobile (Phone)" ;;
    zh:kbd_lay_phone) echo "≡    布局：手机风格 (Phone)" ;;
    ja:kbd_lay_phone) echo "≡    配列：スマホ風 (Phone)" ;;

    en:kbd_lang_us) echo "US   Keymap: English (US)" ;;
    es:kbd_lang_us) echo "US   Teclado: Inglés (US)" ;;
    fr:kbd_lang_us) echo "US   Clavier : Anglais (US)" ;;
    zh:kbd_lang_us) echo "US   键位：英语 (US)" ;;
    ja:kbd_lang_us) echo "US   キー配列：英語 (US)" ;;

    en:kbd_lang_es) echo "ES   Keymap: Spanish (ñ / accents)" ;;
    es:kbd_lang_es) echo "ES   Teclado: Español (ñ / tildes)" ;;
    fr:kbd_lang_es) echo "ES   Clavier : Espagnol (ñ / accents)" ;;
    zh:kbd_lang_es) echo "ES   键位：西班牙语 (ES)" ;;
    ja:kbd_lang_es) echo "ES   キー配列：スペイン語 (ES)" ;;

    en:kbd_lang_fr) echo "FR   Keymap: French (AZERTY)" ;;
    es:kbd_lang_fr) echo "FR   Teclado: Francés (AZERTY)" ;;
    fr:kbd_lang_fr) echo "FR   Clavier : Français (AZERTY)" ;;
    zh:kbd_lang_fr) echo "FR   键位：法语 (AZERTY)" ;;
    ja:kbd_lang_fr) echo "FR   キー配列：フランス語 (AZERTY)" ;;

    en:kbd_touch_cfg) echo "⇅    Touch Scroll & UI Language Settings..." ;;
    es:kbd_touch_cfg) echo "⇅    Ajustes de Scroll Táctil e Idioma..." ;;
    fr:kbd_touch_cfg) echo "⇅    Défilement tactile et langue..." ;;
    zh:kbd_touch_cfg) echo "⇅    触摸滚动与界面语言设置..." ;;
    ja:kbd_touch_cfg) echo "⇅    タッチスクロール・言語設定..." ;;

    en:kbd_prefs) echo "⚙    Advanced Onboard settings" ;;
    es:kbd_prefs) echo "⚙    Ajustes avanzados de Onboard" ;;
    fr:kbd_prefs) echo "⚙    Paramètres avancés d'Onboard" ;;
    zh:kbd_prefs) echo "⚙    Onboard 高级设置" ;;
    ja:kbd_prefs) echo "⚙    Onboard 詳細設定" ;;

    en:kbd_quit) echo "✕    Close keyboard (free RAM)" ;;
    es:kbd_quit) echo "✕    Cerrar teclado (liberar RAM)" ;;
    fr:kbd_quit) echo "✕    Fermer le clavier (libérer RAM)" ;;
    zh:kbd_quit) echo "✕    关闭键盘（释放内存）" ;;
    ja:kbd_quit) echo "✕    キーボードを閉じる（RAM 解放）" ;;

    en:btn_close) echo "Close" ;;
    es:btn_close) echo "Cerrar" ;;
    fr:btn_close) echo "Fermer" ;;
    zh:btn_close) echo "关闭" ;;
    ja:btn_close) echo "閉じる" ;;

    en:btn_apply) echo "Apply" ;;
    es:btn_apply) echo "Aplicar" ;;
    fr:btn_apply) echo "Appliquer" ;;
    zh:btn_apply) echo "应用" ;;
    ja:btn_apply) echo "適用" ;;

    # --- Touch Settings Menu ---
    en:tcfg_title) echo "Touch & Interface Settings" ;;
    es:tcfg_title) echo "Ajustes Táctiles e Idioma" ;;
    fr:tcfg_title) echo "Paramètres tactiles et langue" ;;
    zh:tcfg_title) echo "触摸与界面设置" ;;
    ja:tcfg_title) echo "タッチ・表示言語設定" ;;

    en:tcfg_scroll_nat) echo "⇅  2-Finger Scroll: Natural (smartphone style)" ;;
    es:tcfg_scroll_nat) echo "⇅  Scroll 2 dedos: Natural (estilo móvil)" ;;
    fr:tcfg_scroll_nat) echo "⇅  Défilement 2 doigts : Naturel (style mobile)" ;;
    zh:tcfg_scroll_nat) echo "⇅  双指滚动：自然模式（手机习惯）" ;;
    ja:tcfg_scroll_nat) echo "⇅  2本指スクロール：ナチュラル（スマホ方式）" ;;

    en:tcfg_scroll_nor) echo "⇅  2-Finger Scroll: Normal (classic scrollbar)" ;;
    es:tcfg_scroll_nor) echo "⇅  Scroll 2 dedos: Normal (barra clásica)" ;;
    fr:tcfg_scroll_nor) echo "⇅  Défilement 2 doigts : Normal (classique)" ;;
    zh:tcfg_scroll_nor) echo "⇅  双指滚动：传统模式（经典滚动条）" ;;
    ja:tcfg_scroll_nor) echo "⇅  2本指スクロール：通常（従来方式）" ;;

    en:tcfg_rotate) echo "↻  Rotate screen 90°" ;;
    es:tcfg_rotate) echo "↻  Girar pantalla 90°" ;;
    fr:tcfg_rotate) echo "↻  Pivoter l'écran de 90°" ;;
    zh:tcfg_rotate) echo "↻  旋转屏幕 90°" ;;
    ja:tcfg_rotate) echo "↻  画面を 90° 回転" ;;

    en:tcfg_rot_unlocked) echo "🔓  Auto-rotation: ON (tap to lock)" ;;
    es:tcfg_rot_unlocked) echo "🔓  Giro automático: ACTIVO (toca para bloquear)" ;;
    fr:tcfg_rot_unlocked) echo "🔓  Rotation auto : ACTIVE (verrouiller)" ;;
    zh:tcfg_rot_unlocked) echo "🔓  自动旋转：已开启（点击锁定）" ;;
    ja:tcfg_rot_unlocked) echo "🔓  自動回転：ON（タップでロック）" ;;

    en:tcfg_rot_locked) echo "🔒  Auto-rotation: LOCKED (tap to unlock)" ;;
    es:tcfg_rot_locked) echo "🔒  Giro automático: BLOQUEADO (toca para desbloquear)" ;;
    fr:tcfg_rot_locked) echo "🔒  Rotation auto : VERROUILLÉE (déverrouiller)" ;;
    zh:tcfg_rot_locked) echo "🔒  自动旋转：已锁定（点击解锁）" ;;
    ja:tcfg_rot_locked) echo "🔒  自動回転：ロック中（タップで解除）" ;;

    en:tcfg_bluetooth) echo "ᛒ  Bluetooth devices..." ;;
    es:tcfg_bluetooth) echo "ᛒ  Dispositivos Bluetooth..." ;;
    fr:tcfg_bluetooth) echo "ᛒ  Appareils Bluetooth..." ;;
    zh:tcfg_bluetooth) echo "ᛒ  蓝牙设备管理..." ;;
    ja:tcfg_bluetooth) echo "ᛒ  Bluetooth デバイス..." ;;

    en:tcfg_active) echo "[Active]" ;;
    es:tcfg_active) echo "[Activo]" ;;
    fr:tcfg_active) echo "[Actif]" ;;
    zh:tcfg_active) echo "[当前]" ;;
    ja:tcfg_active) echo "[有効]" ;;

    en:tcfg_update_suite) echo "⬇  Update antiX Touch scripts from GitHub" ;;
    es:tcfg_update_suite) echo "⬇  Actualizar scripts antiX Touch desde GitHub" ;;
    fr:tcfg_update_suite) echo "⬇  Mettre à jour les scripts antiX Touch (GitHub)" ;;
    zh:tcfg_update_suite) echo "⬇  从 GitHub 更新 antiX Touch 脚本" ;;
    ja:tcfg_update_suite) echo "⬇  GitHub から antiX Touch スクリプトを更新" ;;

    # --- Script Suite Updater ---
    en:upd_title) echo "antiX Touch Script Updater" ;;
    es:upd_title) echo "Actualizador de Scripts antiX Touch" ;;
    fr:upd_title) echo "Mise à jour des scripts antiX Touch" ;;
    zh:upd_title) echo "antiX Touch 脚本更新器" ;;
    ja:upd_title) echo "antiX Touch スクリプト更新" ;;

    en:upd_downloading) echo "Downloading latest antiX Touch scripts from GitHub..." ;;
    es:upd_downloading) echo "Descargando los últimos scripts antiX Touch desde GitHub..." ;;
    fr:upd_downloading) echo "Téléchargement des derniers scripts antiX Touch depuis GitHub..." ;;
    zh:upd_downloading) echo "正在从 GitHub 下载最新的 antiX Touch 脚本..." ;;
    ja:upd_downloading) echo "GitHub から最新の antiX Touch スクリプトをダウンロード中..." ;;

    en:upd_installing) echo "Installing updated scripts, translations, and theme..." ;;
    es:upd_installing) echo "Instalando scripts, traducciones y tema actualizados..." ;;
    fr:upd_installing) echo "Installation des scripts, traductions et thème mis à jour..." ;;
    zh:upd_installing) echo "正在安装更新后的脚本、语言包与主题..." ;;
    ja:upd_installing) echo "更新されたスクリプト・翻訳・テーマをインストール中..." ;;

    en:upd_done) echo "antiX Touch scripts updated! Official OS updates continue via apt." ;;
    es:upd_done) echo "¡Scripts antiX Touch actualizados! Las actualizaciones del SO siguen vía apt oficial." ;;
    fr:upd_done) echo "Scripts antiX Touch mis à jour ! Le système continue de se mettre à jour via apt." ;;
    zh:upd_done) echo "antiX Touch 脚本已更新！系统组件仍通过官方 apt 仓库更新。" ;;
    ja:upd_done) echo "antiX Touch スクリプトを更新しました！OS本体は公式 apt 経由で更新されます。" ;;

    en:upd_err_net) echo "Could not reach GitHub. Check your Wi-Fi connection and try again." ;;
    es:upd_err_net) echo "No se pudo conectar con GitHub. Revisa tu conexión Wi-Fi e inténtalo de nuevo." ;;
    fr:upd_err_net) echo "Impossible de joindre GitHub. Vérifiez votre Wi-Fi et réessayez." ;;
    zh:upd_err_net) echo "无法连接 GitHub，请检查 Wi-Fi 网络后重试。" ;;
    ja:upd_err_net) echo "GitHub に接続できませんでした。Wi-Fi 接続を確認して再試行してください。" ;;

    en:upd_err_root) echo "Administrator (sudo) privileges are required to update scripts." ;;
    es:upd_err_root) echo "Se requieren permisos de administrador (sudo) para actualizar los scripts." ;;
    fr:upd_err_root) echo "Les droits administrateur (sudo) sont requis pour la mise à jour." ;;
    zh:upd_err_root) echo "更新脚本需要管理员 (sudo) 权限。" ;;
    ja:upd_err_root) echo "スクリプトの更新には管理者 (sudo) 権限が必要です。" ;;

    *)
      # Fallback to English if missing
      if [ "$lang" != "en" ]; then
        EDISON_I18N_LANG="en" edison_tr "$key"
      else
        echo "$key"
      fi
      ;;
  esac
}
