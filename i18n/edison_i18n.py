#!/usr/bin/env python3
"""Lightweight i18n catalog for bq Edison 3 Mini Linux scripts (default: en)."""
import os

SUPPORTED = ("en", "es", "fr", "zh", "ja")

STRINGS = {
    "en": {
        "rotating": "Rotating screen...",
        "charger_connected": "Charger connected",
        "charger_disconnected": "Charger disconnected",
        "battery_charging": "Battery {cap}%  -  Charging ({v:.2f} V)",
        "battery_discharging": "Battery {cap}%  -  On battery ({v:.2f} V)",
        "battery_tooltip": "Battery: {cap}% ({status}) - {v:.2f} V",
        "volume": "Volume",
        "muted": "Muted",
        "low_bat_title": "Low battery ({cap}%)  -  {v:.2f} V",
        "low_bat_line1": "Below 15%, touchscreen or Wi-Fi may become unstable",
        "low_bat_line2": "Connect the charger to keep system voltage stable",
        "crit_bat_title": "Critical battery ({cap}%)  -  {v:.2f} V",
        "crit_bat_line1": "Very low voltage: touch, Wi-Fi drops or shutdown risk",
        "crit_bat_line2": "Connect the charger as soon as possible",
        "scroll_natural": "Natural scroll",
        "scroll_normal": "Normal scroll",
    },
    "es": {
        "rotating": "Girando pantalla...",
        "charger_connected": "Cargador conectado",
        "charger_disconnected": "Cargador desconectado",
        "battery_charging": "Batería {cap}%  -  Cargando ({v:.2f} V)",
        "battery_discharging": "Batería {cap}%  -  En batería ({v:.2f} V)",
        "battery_tooltip": "Batería: {cap}% ({status}) - {v:.2f} V",
        "volume": "Volumen",
        "muted": "Silenciado",
        "low_bat_title": "Batería baja ({cap}%)  -  {v:.2f} V",
        "low_bat_line1": "Por debajo del 15% el táctil o el Wi-Fi pueden inestabilizarse",
        "low_bat_line2": "Conecta el cargador para mantener el voltaje estable",
        "crit_bat_title": "Batería crítica ({cap}%)  -  {v:.2f} V",
        "crit_bat_line1": "Voltaje muy bajo: posibles cortes en táctil, Wi-Fi o apagado",
        "crit_bat_line2": "Conecta el cargador cuanto antes",
        "scroll_natural": "Desplazamiento natural",
        "scroll_normal": "Desplazamiento normal",
    },
    "fr": {
        "rotating": "Rotation de l'écran...",
        "charger_connected": "Chargeur connecté",
        "charger_disconnected": "Chargeur déconnecté",
        "battery_charging": "Batterie {cap}%  -  En charge ({v:.2f} V)",
        "battery_discharging": "Batterie {cap}%  -  Sur batterie ({v:.2f} V)",
        "battery_tooltip": "Batterie : {cap}% ({status}) - {v:.2f} V",
        "volume": "Volume",
        "muted": "Muet",
        "low_bat_title": "Batterie faible ({cap}%)  -  {v:.2f} V",
        "low_bat_line1": "Sous 15 %, l'écran tactile ou le Wi-Fi peut devenir instable",
        "low_bat_line2": "Branchez le chargeur pour stabiliser la tension",
        "crit_bat_title": "Batterie critique ({cap}%)  -  {v:.2f} V",
        "crit_bat_line1": "Tension très basse : risque de coupure tactile, Wi-Fi ou arrêt",
        "crit_bat_line2": "Branchez le chargeur dès que possible",
        "scroll_natural": "Défilement naturel",
        "scroll_normal": "Défilement normal",
    },
    "zh": {
        "rotating": "正在旋转屏幕...",
        "charger_connected": "已连接充电器",
        "charger_disconnected": "已断开充电器",
        "battery_charging": "电量 {cap}%  -  充电中 ({v:.2f} V)",
        "battery_discharging": "电量 {cap}%  -  使用电池 ({v:.2f} V)",
        "battery_tooltip": "电池: {cap}% ({status}) - {v:.2f} V",
        "volume": "音量",
        "muted": "已静音",
        "low_bat_title": "电量不足 ({cap}%)  -  {v:.2f} V",
        "low_bat_line1": "电量低于 15% 时触摸屏或 Wi-Fi 可能不稳定",
        "low_bat_line2": "请连接充电器以保持电压稳定",
        "crit_bat_title": "电量严重不足 ({cap}%)  -  {v:.2f} V",
        "crit_bat_line1": "电压过低：可能导致触摸、Wi-Fi 断连或自动关机",
        "crit_bat_line2": "请尽快连接充电器",
        "scroll_natural": "自然滚动",
        "scroll_normal": "传统滚动",
    },
    "ja": {
        "rotating": "画面を回転しています...",
        "charger_connected": "充電器を接続しました",
        "charger_disconnected": "充電器を取り外しました",
        "battery_charging": "バッテリー {cap}%  -  充電中 ({v:.2f} V)",
        "battery_discharging": "バッテリー {cap}%  -  バッテリー駆動 ({v:.2f} V)",
        "battery_tooltip": "バッテリー: {cap}% ({status}) - {v:.2f} V",
        "volume": "音量",
        "muted": "ミュート",
        "low_bat_title": "バッテリー残量低下 ({cap}%)  -  {v:.2f} V",
        "low_bat_line1": "15% 未満ではタッチパネルや Wi-Fi が不安定になる場合があります",
        "low_bat_line2": "電圧を安定させるため充電器を接続してください",
        "crit_bat_title": "バッテリー残量危険 ({cap}%)  -  {v:.2f} V",
        "crit_bat_line1": "電圧低下：タッチ・Wi-Fi 切断や電源断の恐れがあります",
        "crit_bat_line2": "至急、充電器を接続してください",
        "scroll_natural": "ナチュラルスクロール",
        "scroll_normal": "通常スクロール",
    },
}

def _parse_code(raw):
    if not raw:
        return None
    code = raw.strip().lower().split(".")[0].split("_")[0].split("-")[0]
    return code if code in SUPPORTED else None

def get_lang():
    c = _parse_code(os.environ.get("EDISON_LANG", ""))
    if c:
        return c
    for path in (
        os.path.expanduser("~/.config/edison-touch/lang"),
        "/etc/edison-touch/lang",
    ):
        try:
            c = _parse_code(open(path).read())
            if c:
                return c
        except OSError:
            pass
    for envk in ("LC_ALL", "LC_MESSAGES", "LANG"):
        c = _parse_code(os.environ.get(envk, ""))
        if c:
            return c
    return "en"

def tr(key, **kwargs):
    lang = get_lang()
    tbl = STRINGS.get(lang, STRINGS["en"])
    txt = tbl.get(key, STRINGS["en"].get(key, key))
    return txt.format(**kwargs) if kwargs else txt
