#!/usr/bin/env python3
"""
Edison Power, Low-Battery Warning, Volume & Rotation-Lock OSD + Clean Taskbar Indicators (GTK3 + Cairo)
- Text-only Battery percentage ("XX%") on 1:1 square canvas matching IceWM clock font size
- White 4-Arc Triangular Wi-Fi icon (dimmed on disconnect / no signal / no ping)
- White Bluetooth icon (tap launches Touch Bluetooth Manager edison-bluetooth-ui.py)
- White Gyroscope Rotation Lock toggle icon (1-tap lock/unlock with animated OSD pill)
- Multi-language (default: en; supports en, es, fr, zh, ja via edison_i18n)
"""
import os
import sys
import math
import time
import glob
import fcntl
import struct
import signal
import shutil
import threading
import subprocess

sys.path.insert(0, "/usr/local/lib/edison-i18n")
from edison_i18n import tr

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo

FG_DIR = "/sys/class/power_supply/axp288_fuel_gauge"
CH_DIR = "/sys/class/power_supply/axp288_charger"
ROT_LOCK_FILE = os.path.expanduser("~/.config/edison-touch/rot_lock")

EV_KEY = 0x01
KEY_VOLUMEDOWN = 114
KEY_VOLUMEUP   = 115
EV_FMT = "llHHi"
EV_SIZE = struct.calcsize(EV_FMT)
EVIOCGNAME_128 = 0x80804506

LOW_BAT_PCT = 15
LOW_BAT_V   = 3.60
CRIT_BAT_PCT = 10
CRIT_BAT_V   = 3.52
CRIT_REPEAT_SEC = 120.0


def read_int(path, default=0):
    try:
        return int(open(path).read().strip())
    except Exception:
        return default


def read_str(path, default=""):
    try:
        return open(path).read().strip()
    except Exception:
        return default


def is_rot_locked():
    return read_str(ROT_LOCK_FILE, "0") == "1"


def set_rot_locked(locked):
    try:
        os.makedirs(os.path.dirname(ROT_LOCK_FILE), exist_ok=True)
        with open(ROT_LOCK_FILE, "w") as f:
            f.write("1\n" if locked else "0\n")
    except OSError:
        pass


def get_power_state():
    online = read_int(f"{CH_DIR}/online", 0) == 1
    cap = max(0, min(100, read_int(f"{FG_DIR}/capacity", 0)))
    status = read_str(f"{FG_DIR}/status", "Unknown")
    uv = read_int(f"{FG_DIR}/voltage_now", 0)
    ua = abs(read_int(f"{FG_DIR}/current_now", 0))
    return online, cap, status, uv / 1e6, ua / 1e3


def get_bt_state():
    """Return (has_adapter, powered, connected_count, connected_name)."""
    if not shutil.which("bluetoothctl"):
        return False, False, 0, ""
    try:
        out = subprocess.check_output(
            ["bluetoothctl", "show"], text=True, stderr=subprocess.DEVNULL, timeout=2.5
        )
        has_ctrl = "Controller " in out
        powered = "Powered: yes" in out
        if not has_ctrl or not powered:
            return has_ctrl, False, 0, ""
        # Check connected devices
        c_out = subprocess.check_output(
            ["bluetoothctl", "devices", "Connected"], text=True, stderr=subprocess.DEVNULL, timeout=2.5
        )
        names = []
        for line in c_out.splitlines():
            line = line.strip()
            if line.startswith("Device "):
                parts = line.split(None, 2)
                names.append(parts[2] if len(parts) >= 3 else parts[1])
        return True, True, len(names), ", ".join(names[:2])
    except Exception:
        return False, False, 0, ""


def set_bt_power(enable):
    """Enable or disable Bluetooth cleanly across rfkill, ConnMan, HCI, and BlueZ."""
    try:
        if enable:
            subprocess.run(["sudo", "-n", "/usr/sbin/rfkill", "unblock", "bluetooth"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.0)
            if shutil.which("connmanctl"):
                subprocess.run(["connmanctl", "enable", "bluetooth"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5)
            if shutil.which("hciconfig"):
                subprocess.run(["sudo", "-n", "hciconfig", "hci0", "up"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5)
            if shutil.which("bluetoothctl"):
                subprocess.run(["bluetoothctl", "power", "on"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0)
        else:
            if shutil.which("bluetoothctl"):
                subprocess.run(["bluetoothctl", "power", "off"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0)
            if shutil.which("connmanctl"):
                subprocess.run(["connmanctl", "disable", "bluetooth"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5)
    except Exception:
        pass


def open_bluetooth_ui():
    # Prefer the proven native blueman-manager UI (already included in antiX)
    for cmd in (["blueman-manager"], ["blueberry"], ["desktop-defaults-run", "-t", "bluetoothctl"]):
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return


def get_wifi_state():
    """Return (connected, quality_pct, ssid, ip_addr, gw_ip)."""
    iface = "wlan0"
    try:
        with open("/proc/net/wireless") as f:
            lines = f.readlines()[2:]
        for line in lines:
            if ":" in line:
                iface = line.split(":", 1)[0].strip()
                break
    except Exception:
        pass

    qual = 0
    try:
        with open("/proc/net/wireless") as f:
            for line in f.readlines()[2:]:
                if line.strip().startswith(iface + ":"):
                    parts = line.split()
                    if len(parts) >= 3:
                        raw_q = float(parts[2].rstrip("."))
                        qual = int(round(raw_q))
                        if qual > 100:
                            qual = 100
                    break
    except Exception:
        pass

    ip_addr = ""
    gw_ip = ""
    try:
        out = subprocess.check_output(
            ["ip", "-4", "addr", "show", iface],
            text=True, stderr=subprocess.DEVNULL, timeout=1.5
        )
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("inet "):
                ip_addr = line.split()[1].split("/")[0]
                break
    except Exception:
        pass

    if ip_addr:
        try:
            r_out = subprocess.check_output(
                ["ip", "-4", "route", "show", "default"],
                text=True, stderr=subprocess.DEVNULL, timeout=1.5
            )
            for line in r_out.splitlines():
                parts = line.split()
                if "via" in parts:
                    gw_ip = parts[parts.index("via") + 1]
                    break
        except Exception:
            pass

    ssid = ""
    if ip_addr or qual > 0:
        try:
            c_out = subprocess.check_output(
                ["connmanctl", "services"],
                text=True, stderr=subprocess.DEVNULL, timeout=1.5
            )
            for line in c_out.splitlines():
                if line.startswith("*"):
                    s = line.split(None, 1)[1] if len(line.split(None, 1)) > 1 else ""
                    if "wifi_" in s:
                        ssid = s.split("wifi_")[0].strip()
                        break
        except Exception:
            pass
        if not ssid:
            try:
                iw_out = subprocess.check_output(
                    ["iw", "dev", iface, "link"],
                    text=True, stderr=subprocess.DEVNULL, timeout=1.5
                )
                for line in iw_out.splitlines():
                    if "SSID:" in line:
                        ssid = line.split("SSID:", 1)[1].strip()
                        break
            except Exception:
                pass

    connected = bool(ip_addr)
    return connected, max(0, min(100, qual)), ssid, ip_addr, gw_ip


def check_ping_ok(gw_ip):
    targets = ["1.1.1.1"]
    if gw_ip:
        targets.append(gw_ip)
    for host in targets:
        try:
            rc = subprocess.run(
                ["ping", "-c", "1", "-W", "2", host],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3.0
            ).returncode
            if rc == 0:
                return True
        except Exception:
            pass
    return False


def open_wifi_settings():
    for cmd in (
        ["connman-ui-gtk"],
        ["connman-gtk"],
        ["antix-wifi-switch"],
        ["desktop-defaults-run", "-t", "ceni"],
    ):
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return


def adjust_volume(direction):
    env = os.environ.copy()
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        subprocess.run(["/usr/local/bin/edison-volume.sh", direction], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
        out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
            env=env, text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip()
        muted = "MUTED" in out.upper()
        parts = out.split()
        val = float(parts[1]) if len(parts) >= 2 else 0.5
        return max(0, min(100, int(round(val * 100)))), muted
    except Exception:
        return 50, False


def get_volume():
    env = os.environ.copy()
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
            env=env, text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip()
        muted = "MUTED" in out.upper()
        parts = out.split()
        val = float(parts[1]) if len(parts) >= 2 else 0.5
        return max(0, min(100, int(round(val * 100)))), muted
    except Exception:
        return 50, False


def find_volume_event_fds():
    fds = []
    for path in sorted(glob.glob("/dev/input/event*")):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            buf = bytearray(128)
            fcntl.ioctl(fd, EVIOCGNAME_128, buf)
            name = buf.split(b"\x00", 1)[0].decode("utf-8", "ignore")
            if "gpio-keys" in name.lower():
                fds.append((fd, path, name))
            else:
                os.close(fd)
        except Exception:
            pass
    return fds


def draw_rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class UnifiedOSD(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_accept_focus(False)
        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        self.W, self.H = 390, 96
        self.set_default_size(self.W, self.H)
        self.set_size_request(self.W, self.H)
        self.connect("draw", self.on_draw)

        self.mode = "power"
        self.anim_start = 0.0
        self.anim_dur = 2.6
        self.is_plug = True
        self.is_crit = False
        self.rot_locked = False
        self.cap = 50
        self.volts = 3.9
        self.vol_pct = 50
        self.vol_muted = False
        self.timer_id = None

    def _present(self, dur, w=390, h=96):
        self.W, self.H = w, h
        self.set_size_request(self.W, self.H)
        self.resize(self.W, self.H)
        self.anim_start = time.monotonic()
        self.anim_dur = dur
        scr = self.get_screen()
        sw = scr.get_width()
        self.move(max(10, (sw - self.W) // 2), 26)
        self.show_all()
        self.queue_draw()
        if self.timer_id is not None:
            GLib.source_remove(self.timer_id)
        self.timer_id = GLib.timeout_add(33, self._tick)

    def show_power(self, plugged, cap, volts):
        self.mode = "power"
        self.is_plug = plugged
        self.cap = cap
        self.volts = volts
        self._present(2.9 if plugged else 2.5, 400, 96)

    def show_volume(self, pct, muted):
        self.mode = "volume"
        self.vol_pct = pct
        self.vol_muted = muted
        self._present(2.0, 380, 96)

    def show_rot_lock(self, locked):
        self.mode = "rotlock"
        self.rot_locked = locked
        self._present(2.1, 390, 88)

    def show_low_battery(self, cap, volts, critical=False):
        self.mode = "lowbat"
        self.cap = cap
        self.volts = volts
        self.is_crit = critical
        self._present(6.5 if critical else 5.5, 510, 108)

    def _tick(self):
        elapsed = time.monotonic() - self.anim_start
        if elapsed >= self.anim_dur:
            self.hide()
            self.timer_id = None
            return False
        self.queue_draw()
        return True

    def on_draw(self, widget, cr):
        elapsed = time.monotonic() - self.anim_start
        alpha = 1.0
        if elapsed < 0.16:
            alpha = elapsed / 0.16
        elif elapsed > self.anim_dur - 0.38:
            alpha = max(0.0, (self.anim_dur - elapsed) / 0.38)

        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        if self.mode == "volume":
            self._draw_volume(cr, elapsed, alpha)
        elif self.mode == "lowbat":
            self._draw_lowbat(cr, elapsed, alpha)
        elif self.mode == "rotlock":
            self._draw_rotlock(cr, elapsed, alpha)
        else:
            self._draw_power(cr, elapsed, alpha)
        return False

    def _draw_rotlock(self, cr, elapsed, alpha):
        ar, ag, ab = (0.98, 0.75, 0.14) if self.rot_locked else (0.22, 0.74, 0.97)
        draw_rounded_rect(cr, 4, 4, self.W - 8, self.H - 8, 20)
        cr.set_source_rgba(0.055, 0.09, 0.165, 0.93 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.0)
        cr.set_source_rgba(ar, ag, ab, 0.85 * alpha)
        cr.stroke()

        cx, cy = 48.0, self.H / 2.0
        cr.set_line_width(2.8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(ar, ag, ab, 0.95 * alpha)
        cr.arc(cx, cy, 17, 0.35, 2 * math.pi - 0.55)
        cr.stroke()
        if self.rot_locked:
            # Padlock body
            draw_rounded_rect(cr, cx - 7, cy - 2, 14, 11, 2.5)
            cr.set_source_rgba(1.0, 0.96, 0.88, alpha)
            cr.fill()
            cr.arc(cx, cy - 3, 4.5, math.pi, 2 * math.pi)
            cr.set_line_width(2.2)
            cr.stroke()
        else:
            # Arrowhead on rotation ring
            ang = 2 * math.pi - 0.55
            ex, ey = cx + 17 * math.cos(ang), cy + 17 * math.sin(ang)
            cr.move_to(ex - 7, ey - 2); cr.line_to(ex, ey); cr.line_to(ex - 1, ey - 8)
            cr.stroke()

        tx = 86
        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(15.5)
        cr.set_source_rgba(0.96, 0.98, 1.0, alpha)
        cr.move_to(tx, 39)
        cr.show_text(tr("rot_locked_title" if self.rot_locked else "rot_unlocked_title"))

        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12.5)
        cr.set_source_rgba(ar, ag, ab, 0.95 * alpha)
        cr.move_to(tx, 62)
        cr.show_text(tr("rot_locked_sub" if self.rot_locked else "rot_unlocked_sub"))

    def _draw_lowbat(self, cr, elapsed, alpha):
        ar, ag, ab = (0.94, 0.27, 0.27) if self.is_crit else (0.96, 0.62, 0.04)
        pulse = 0.72 + 0.28 * math.sin(elapsed * (7.0 if self.is_crit else 4.5))

        draw_rounded_rect(cr, 4, 4, self.W - 8, self.H - 8, 20)
        cr.set_source_rgba(0.09, 0.07, 0.11, 0.95 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.4)
        cr.set_source_rgba(ar, ag, ab, (0.65 + 0.35 * pulse) * alpha)
        cr.stroke()

        cx, cy = 48.0, 54.0
        cr.move_to(cx, cy - 23)
        cr.line_to(cx + 24, cy + 19)
        cr.line_to(cx - 24, cy + 19)
        cr.close_path()
        cr.set_source_rgba(ar, ag, ab, 0.22 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.8)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_source_rgba(ar, ag, ab, pulse * alpha)
        cr.stroke()

        cr.set_line_width(3.4)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(1.0, 0.97, 0.95, alpha)
        cr.move_to(cx, cy - 8); cr.line_to(cx, cy + 4); cr.stroke()
        cr.arc(cx, cy + 12, 2.2, 0, 2 * math.pi); cr.fill()

        tx = 88
        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(16.0)
        cr.set_source_rgba(1.0, 0.96, 0.96, alpha)
        title = tr("crit_bat_title" if self.is_crit else "low_bat_title", cap=self.cap, v=self.volts)
        cr.move_to(tx, 37)
        cr.show_text(title)

        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(12.8)
        cr.set_source_rgba(ar, ag, ab, 0.98 * alpha)
        cr.move_to(tx, 61)
        cr.show_text(tr("crit_bat_line1" if self.is_crit else "low_bat_line1"))

        cr.set_font_size(12.0)
        cr.set_source_rgba(0.84, 0.88, 0.94, 0.92 * alpha)
        cr.move_to(tx, 83)
        cr.show_text(tr("crit_bat_line2" if self.is_crit else "low_bat_line2"))

    def _draw_volume(self, cr, elapsed, alpha):
        muted = self.vol_muted or self.vol_pct == 0
        ar, ag, ab = (0.97, 0.44, 0.44) if muted else (0.22, 0.74, 0.97)

        draw_rounded_rect(cr, 4, 4, self.W - 8, self.H - 8, 20)
        cr.set_source_rgba(0.055, 0.09, 0.165, 0.92 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.0)
        cr.set_source_rgba(ar, ag, ab, 0.80 * alpha)
        cr.stroke()

        cy = 48.0
        cr.move_to(26, cy - 8); cr.line_to(38, cy - 8); cr.line_to(50, cy - 18)
        cr.line_to(50, cy + 18); cr.line_to(38, cy + 8); cr.line_to(26, cy + 8)
        cr.close_path()
        cr.set_source_rgba(0.95, 0.97, 1.0, 0.95 * alpha)
        cr.fill()

        cr.set_line_width(2.6)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if muted:
            cr.set_source_rgba(0.97, 0.44, 0.44, 0.95 * alpha)
            cr.move_to(58, cy - 9); cr.line_to(72, cy + 9); cr.stroke()
            cr.move_to(72, cy - 9); cr.line_to(58, cy + 9); cr.stroke()
        else:
            for rad, thr in [(10, 5), (17, 40), (24, 72)]:
                cr.set_source_rgba(ar, ag, ab, 0.95 * alpha) if self.vol_pct >= thr else cr.set_source_rgba(0.35, 0.45, 0.58, 0.40 * alpha)
                cr.arc(52, cy, rad, -0.68, 0.68); cr.stroke()

        tx = 96
        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(16.5)
        cr.set_source_rgba(0.95, 0.97, 1.0, alpha)
        cr.move_to(tx, 39)
        cr.show_text(tr("muted") if muted else tr("volume"))

        pct_txt = f"{self.vol_pct}%"
        ext = cr.text_extents(pct_txt)
        cr.set_source_rgba(ar, ag, ab, alpha)
        cr.move_to(self.W - 28 - ext.width, 39)
        cr.show_text(pct_txt)

        bx, by, bw, bh = tx, 54, self.W - tx - 28, 13
        draw_rounded_rect(cr, bx, by, bw, bh, 6.5)
        cr.set_source_rgba(0.15, 0.22, 0.34, 0.95 * alpha)
        cr.fill()

        if self.vol_pct > 0 and not muted:
            fw = max(12.0, bw * (self.vol_pct / 100.0))
            draw_rounded_rect(cr, bx, by, fw, bh, 6.5)
            pat = cairo.LinearGradient(bx, by, bx + bw, by)
            pat.add_color_stop_rgba(0.0, 0.145, 0.388, 0.922, alpha)
            pat.add_color_stop_rgba(1.0, 0.220, 0.741, 0.973, alpha)
            cr.set_source(pat)
            cr.fill()

    def _draw_power(self, cr, elapsed, alpha):
        draw_rounded_rect(cr, 4, 4, self.W - 8, self.H - 8, 20)
        cr.set_source_rgba(0.055, 0.09, 0.165, 0.92 * alpha)
        cr.fill_preserve()

        ar, ag, ab = (0.29, 0.87, 0.50) if self.is_plug else (0.98, 0.75, 0.14)
        cr.set_line_width(2.0)
        cr.set_source_rgba(ar, ag, ab, 0.78 * alpha)
        cr.stroke()

        bx, by, bw, bh = 24, 29, 64, 38
        draw_rounded_rect(cr, bx, by, bw, bh, 7)
        cr.set_line_width(2.5)
        cr.set_source_rgba(0.88, 0.93, 0.98, 0.9 * alpha)
        cr.stroke()
        draw_rounded_rect(cr, bx + bw + 2, by + 11, 5, 16, 2)
        cr.set_source_rgba(0.88, 0.93, 0.98, 0.9 * alpha)
        cr.fill()

        if self.is_plug:
            sweep = (elapsed * 0.85) % 1.0
            vis_pct = max(0.14, min(1.0, (self.cap / 100.0) * 0.65 + sweep * 0.35))
        else:
            vis_pct = max(0.08, self.cap / 100.0)

        fw = max(6, (bw - 8) * vis_pct)
        draw_rounded_rect(cr, bx + 4, by + 4, fw, bh - 8, 4)
        cr.set_source_rgba(ar, ag, ab, 0.92 * alpha)
        cr.fill()

        if self.is_plug:
            pulse = 0.75 + 0.25 * math.sin(elapsed * 9.0)
            cx, cy = bx + bw / 2.0, by + bh / 2.0
            cr.move_to(cx + 3, cy - 12); cr.line_to(cx - 7, cy + 1)
            cr.line_to(cx - 1, cy + 1);  cr.line_to(cx - 3, cy + 12)
            cr.line_to(cx + 7, cy - 1);  cr.line_to(cx + 1, cy - 1)
            cr.close_path()
            cr.set_source_rgba(1.0, 1.0, 1.0, pulse * alpha)
            cr.fill()

        tx = 110
        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(16.5)
        cr.set_source_rgba(0.95, 0.97, 1.0, alpha)
        cr.move_to(tx, 43)
        cr.show_text(tr("charger_connected" if self.is_plug else "charger_disconnected"))

        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13.2)
        cr.set_source_rgba(ar, ag, ab, 0.95 * alpha)
        sub = tr("battery_charging" if self.is_plug else "battery_discharging", cap=self.cap, v=self.volts)
        cr.move_to(tx, 68)
        cr.show_text(sub)


def make_battery_text_pixbuf(online, cap):
    """Plain text-only battery percentage ("XX%") on 1:1 square canvas matching IceWM clock."""
    size = 40
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    txt = f"{cap}%"
    cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(14.5 if cap >= 100 else 18.0)
    ext = cr.text_extents(txt)

    if online:
        cr.set_source_rgba(0.45, 0.94, 0.62, 1.0)
    elif cap <= 15:
        cr.set_source_rgba(0.98, 0.44, 0.44, 1.0)
    else:
        cr.set_source_rgba(0.886, 0.910, 0.941, 1.0)

    x = (size - ext.width) / 2.0 - ext.x_bearing
    y = (size - ext.height) / 2.0 - ext.y_bearing
    cr.move_to(x, y)
    cr.show_text(txt)
    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def make_wifi_arc_pixbuf(connected, qual, ping_ok):
    """White triangular fan of 4 signal segments on a 1:1 square canvas."""
    size = 40
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    if not connected or qual <= 0:
        active_segs = 0
        bright_alpha = 0.24
    else:
        if qual >= 75:
            active_segs = 4
        elif qual >= 50:
            active_segs = 3
        elif qual >= 25:
            active_segs = 2
        else:
            active_segs = 1
        bright_alpha = 0.98 if ping_ok else 0.34

    dim_alpha = 0.22
    cx = size / 2.0
    cy = size - 10.5
    half_angle = math.radians(40)
    a_start = -math.pi / 2.0 - half_angle
    a_end = -math.pi / 2.0 + half_angle

    cr.arc(cx, cy, 2.3, 0, 2 * math.pi)
    cr.set_source_rgba(1.0, 1.0, 1.0, bright_alpha if active_segs >= 1 else dim_alpha)
    cr.fill()

    cr.set_line_width(2.5)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for idx, radius in enumerate((7.0, 11.8, 16.6), start=2):
        alpha = bright_alpha if active_segs >= idx else dim_alpha
        cr.set_source_rgba(1.0, 1.0, 1.0, alpha)
        cr.arc(cx, cy, radius, a_start, a_end)
        cr.stroke()

    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def make_bt_pixbuf(powered, connected_count):
    """Crisp white Bluetooth rune on a 1:1 square canvas (dimmed+slash when off, bright white when on, cyan dots when connected)."""
    size = 40
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    cx, cy = size / 2.0, size / 2.0
    alpha = 1.0 if connected_count > 0 else (0.94 if powered else 0.30)

    cr.set_line_width(2.4)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgba(1.0, 1.0, 1.0, alpha)

    # Classic Bluetooth rune geometry
    cr.move_to(cx - 5.5, cy - 5.0)
    cr.line_to(cx + 5.5, cy + 5.0)
    cr.line_to(cx, cy + 10.5)
    cr.line_to(cx, cy - 10.5)
    cr.line_to(cx + 5.5, cy - 5.0)
    cr.line_to(cx - 5.5, cy + 5.0)
    cr.stroke()

    if not powered:
        # Subtle diagonal slash so OFF state is immediately unmistakable
        cr.set_line_width(2.0)
        cr.set_source_rgba(0.95, 0.45, 0.45, 0.78)
        cr.move_to(cx - 9.5, cy + 9.5)
        cr.line_to(cx + 9.5, cy - 9.5)
        cr.stroke()
    elif connected_count > 0:
        cr.set_source_rgba(0.22, 0.74, 0.97, 1.0)
        cr.arc(cx - 10.5, cy, 2.3, 0, 2 * math.pi)
        cr.fill()
        cr.arc(cx + 10.5, cy, 2.3, 0, 2 * math.pi)
        cr.fill()

    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def make_rot_lock_pixbuf(locked):
    """Crisp white auto-rotation arrow (unlocked) or padlock-in-ring (locked) on 1:1 square canvas."""
    size = 40
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()

    cx, cy = size / 2.0, size / 2.0
    r = 10.5
    cr.set_line_width(2.2)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)

    if locked:
        # Subtle amber ring + crisp white padlock
        cr.set_source_rgba(0.98, 0.75, 0.14, 0.95)
        cr.arc(cx, cy, r, 0.35, 2 * math.pi - 0.55)
        cr.stroke()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.98)
        draw_rounded_rect(cr, cx - 4.5, cy - 0.5, 9.0, 7.0, 1.6)
        cr.fill()
        cr.set_line_width(1.9)
        cr.arc(cx, cy - 1.2, 2.8, math.pi, 2 * math.pi)
        cr.stroke()
    else:
        # Crisp white dual-arc auto-rotate icon
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.88)
        for base in (0.0, math.pi):
            a0, a1 = base + 0.35, base + math.pi - 0.55
            cr.arc(cx, cy, r, a0, a1)
            cr.stroke()
            ex = cx + r * math.cos(a1)
            ey = cy + r * math.sin(a1)
            tx, ty = -math.sin(a1), math.cos(a1)
            nx, ny = math.cos(a1), math.sin(a1)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 4.2 + nx * 2.8, ey - ty * 4.2 + ny * 2.8)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 4.2 - nx * 2.8, ey - ty * 4.2 - ny * 2.8)
            cr.stroke()

    return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    osd = UnifiedOSD()

    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg in ("--demo-plug", "--demo-unplug"):
            online, cap, status, volts, ma = get_power_state()
            osd.show_power(arg == "--demo-plug", cap, volts)
            GLib.timeout_add(3100, Gtk.main_quit)
            Gtk.main()
            return
        elif arg == "--demo-vol":
            pct, muted = get_volume()
            osd.show_volume(pct, muted)
            GLib.timeout_add(2200, Gtk.main_quit)
            Gtk.main()
            return
        elif arg == "--demo-lowbat":
            osd.show_low_battery(14, 3.56, critical=False)
            GLib.timeout_add(5700, Gtk.main_quit)
            Gtk.main()
            return
        elif arg == "--demo-crit":
            osd.show_low_battery(9, 3.48, critical=True)
            GLib.timeout_add(6700, Gtk.main_quit)
            Gtk.main()
            return

    online, cap, status, volts, ma = get_power_state()
    init_vol, init_muted = get_volume()
    w_conn, w_qual, w_ssid, w_ip, w_gw = get_wifi_state()
    init_rot_lock = is_rot_locked()

    state = {
        "online": online,
        "cap": cap,
        "warned_low": False,
        "warned_crit": False,
        "last_crit_ts": 0.0,
        "vol_pct": init_vol,
        "vol_muted": init_muted,
        "last_hw_vol_ts": 0.0,
        "wifi_conn": w_conn,
        "wifi_qual": w_qual,
        "wifi_ssid": w_ssid,
        "wifi_ip": w_ip,
        "wifi_gw": w_gw,
        "wifi_ping": w_conn,
        "wifi_key": None,
        "bt_has": False,
        "bt_pow": False,
        "bt_cnt": 0,
        "bt_names": "",
        "bt_key": None,
        "rot_locked": init_rot_lock,
    }

    # Tray Icon 1: Text-only Battery %
    bat_tray = Gtk.StatusIcon()
    bat_tray.set_from_pixbuf(make_battery_text_pixbuf(online, cap))
    bat_tray.set_tooltip_text(tr("battery_tooltip", cap=cap, status=status, v=volts))
    bat_tray.set_visible(True)
    bat_tray.connect("activate", lambda _i: osd.show_power(*get_power_state()[:2], get_power_state()[3]))

    # Tray Icon 2: White 4-Arc Wi-Fi indicator
    wifi_tray = Gtk.StatusIcon()
    wifi_tray.set_from_pixbuf(make_wifi_arc_pixbuf(w_conn, w_qual, state["wifi_ping"]))
    wifi_tray.set_visible(True)
    wifi_tray.connect("activate", lambda _i: open_wifi_settings())

    # Tray Icon 3: White Bluetooth indicator (tap auto-enables if off & opens blueman-manager; right-click toggles ON/OFF)
    bt_tray = Gtk.StatusIcon()
    bt_tray.set_from_pixbuf(make_bt_pixbuf(False, 0))
    bt_tray.set_tooltip_text(tr("bt_tray_off"))
    bt_tray.set_visible(True)

    def refresh_bt_now():
        has_ctrl, powered, cnt, names = get_bt_state()
        state["bt_has"] = has_ctrl
        state["bt_pow"] = powered
        state["bt_cnt"] = cnt
        state["bt_names"] = names
        GLib.idle_add(lambda: (update_bt_tray(), False)[1])

    def on_bt_activate(_icon):
        def _worker():
            if not state["bt_pow"]:
                set_bt_power(True)
                refresh_bt_now()
            open_bluetooth_ui()
        threading.Thread(target=_worker, daemon=True).start()

    def on_bt_toggle_power(_item):
        target = not state["bt_pow"]
        def _worker():
            set_bt_power(target)
            refresh_bt_now()
        threading.Thread(target=_worker, daemon=True).start()

    def on_bt_popup(_icon, button, activate_time):
        menu = Gtk.Menu()
        mi_mgr = Gtk.MenuItem(label="Bluetooth Manager")
        mi_mgr.connect("activate", lambda _w: open_bluetooth_ui())
        menu.append(mi_mgr)
        mi_tog = Gtk.MenuItem(label="Turn Bluetooth OFF" if state["bt_pow"] else "Turn Bluetooth ON")
        mi_tog.connect("activate", on_bt_toggle_power)
        menu.append(mi_tog)
        menu.show_all()
        menu.popup(None, None, Gtk.StatusIcon.position_menu, bt_tray, button, activate_time)

    bt_tray.connect("activate", on_bt_activate)
    bt_tray.connect("popup-menu", on_bt_popup)

    # Tray Icon 4: White Auto-Rotation Lock toggle (1-tap lock/unlock + OSD pill)
    rot_tray = Gtk.StatusIcon()
    rot_tray.set_from_pixbuf(make_rot_lock_pixbuf(init_rot_lock))
    rot_tray.set_tooltip_text(tr("rot_tray_locked" if init_rot_lock else "rot_tray_unlocked"))
    rot_tray.set_visible(True)

    def on_rot_toggle(_icon):
        new_locked = not is_rot_locked()
        set_rot_locked(new_locked)
        state["rot_locked"] = new_locked
        rot_tray.set_from_pixbuf(make_rot_lock_pixbuf(new_locked))
        rot_tray.set_tooltip_text(tr("rot_tray_locked" if new_locked else "rot_tray_unlocked"))
        osd.show_rot_lock(new_locked)

    rot_tray.connect("activate", on_rot_toggle)

    def update_wifi_tray():
        conn = state["wifi_conn"]
        qual = state["wifi_qual"]
        ping_ok = state["wifi_ping"]
        ssid = state["wifi_ssid"]
        ip_addr = state["wifi_ip"]
        key = (conn, qual // 10, ping_ok, ssid, ip_addr)
        if key != state["wifi_key"]:
            state["wifi_key"] = key
            wifi_tray.set_from_pixbuf(make_wifi_arc_pixbuf(conn, qual, ping_ok))
            if not conn:
                tip = tr("wifi_tray_disconnected")
            elif not ping_ok:
                tip = tr("wifi_tray_noping", ssid=ssid or "Wi-Fi", qual=qual, ip=ip_addr)
            else:
                tip = tr("wifi_tray_connected", ssid=ssid or "Wi-Fi", qual=qual, ip=ip_addr)
            wifi_tray.set_tooltip_text(tip)

    def update_bt_tray():
        key = (state["bt_has"], state["bt_pow"], state["bt_cnt"], state["bt_names"])
        if key != state["bt_key"]:
            state["bt_key"] = key
            bt_tray.set_from_pixbuf(make_bt_pixbuf(state["bt_pow"], state["bt_cnt"]))
            if not state["bt_has"]:
                tip = tr("bt_tray_unavailable")
            elif not state["bt_pow"]:
                tip = tr("bt_tray_off")
            elif state["bt_cnt"] > 0:
                tip = tr("bt_tray_connected", names=state["bt_names"])
            else:
                tip = tr("bt_tray_on")
            bt_tray.set_tooltip_text(tip)

    update_wifi_tray()

    def wifi_ping_loop():
        while True:
            if state["wifi_conn"]:
                ok = check_ping_ok(state["wifi_gw"])
                if ok != state["wifi_ping"]:
                    state["wifi_ping"] = ok
                    GLib.idle_add(lambda: (update_wifi_tray(), False)[1])
            else:
                if state["wifi_ping"]:
                    state["wifi_ping"] = False
                    GLib.idle_add(lambda: (update_wifi_tray(), False)[1])
            time.sleep(10.0)

    def bt_poll_loop():
        while True:
            has_ctrl, powered, cnt, names = get_bt_state()
            state["bt_has"] = has_ctrl
            state["bt_pow"] = powered
            state["bt_cnt"] = cnt
            state["bt_names"] = names
            GLib.idle_add(lambda: (update_bt_tray(), False)[1])
            time.sleep(2.0)

    threading.Thread(target=wifi_ping_loop, daemon=True).start()
    threading.Thread(target=bt_poll_loop, daemon=True).start()

    vol_fds = find_volume_event_fds()

    def on_key_event(fd, cond):
        try:
            while True:
                data = os.read(fd, EV_SIZE)
                if len(data) < EV_SIZE:
                    break
                _, _, ev_type, code, val = struct.unpack(EV_FMT, data)
                if ev_type == EV_KEY and val in (1, 2):
                    if code == KEY_VOLUMEUP:
                        state["last_hw_vol_ts"] = time.monotonic()
                        pct, muted = adjust_volume("up")
                        state["vol_pct"], state["vol_muted"] = pct, muted
                        osd.show_volume(pct, muted)
                    elif code == KEY_VOLUMEDOWN:
                        state["last_hw_vol_ts"] = time.monotonic()
                        pct, muted = adjust_volume("down")
                        state["vol_pct"], state["vol_muted"] = pct, muted
                        osd.show_volume(pct, muted)
        except BlockingIOError:
            pass
        except OSError:
            return False
        return True

    for fd, path, name in vol_fds:
        GLib.io_add_watch(fd, GLib.IO_IN, on_key_event)

    def check_low_battery(o, c, v):
        now = time.monotonic()
        if o:
            state["warned_low"] = False
            state["warned_crit"] = False
            return
        if c >= 18 and v >= 3.68:
            state["warned_low"] = False
            state["warned_crit"] = False
            return
        if c <= CRIT_BAT_PCT or (v > 2.5 and v < CRIT_BAT_V):
            if not state["warned_crit"] or (now - state["last_crit_ts"] >= CRIT_REPEAT_SEC):
                state["warned_crit"] = True
                state["warned_low"] = True
                state["last_crit_ts"] = now
                osd.show_low_battery(c, v, critical=True)
        elif c <= LOW_BAT_PCT or (v > 2.5 and v < LOW_BAT_V):
            if not state["warned_low"]:
                state["warned_low"] = True
                osd.show_low_battery(c, v, critical=False)

    def poll_power():
        o, c, st, v, m = get_power_state()
        if o != state["online"]:
            state["online"] = o
            state["cap"] = c
            osd.show_power(o, c, v)
            bat_tray.set_from_pixbuf(make_battery_text_pixbuf(o, c))
            bat_tray.set_tooltip_text(tr("battery_tooltip", cap=c, status=st, v=v))
            if not o:
                GLib.timeout_add(2700, lambda: (check_low_battery(*get_power_state()[:2], get_power_state()[3]), False)[1])
            else:
                state["warned_low"] = False
                state["warned_crit"] = False
        else:
            if c != state["cap"]:
                state["cap"] = c
                bat_tray.set_from_pixbuf(make_battery_text_pixbuf(o, c))
                bat_tray.set_tooltip_text(tr("battery_tooltip", cap=c, status=st, v=v))
            check_low_battery(o, c, v)
        return True

    def poll_wifi():
        c, q, s, ip, gw = get_wifi_state()
        state["wifi_conn"] = c
        state["wifi_qual"] = q
        state["wifi_ssid"] = s
        state["wifi_ip"] = ip
        state["wifi_gw"] = gw
        if not c:
            state["wifi_ping"] = False
        update_wifi_tray()
        return True

    def poll_rot_lock():
        locked = is_rot_locked()
        if locked != state["rot_locked"]:
            state["rot_locked"] = locked
            rot_tray.set_from_pixbuf(make_rot_lock_pixbuf(locked))
            rot_tray.set_tooltip_text(tr("rot_tray_locked" if locked else "rot_tray_unlocked"))
        return True

    def poll_volume():
        if time.monotonic() - state["last_hw_vol_ts"] < 0.45:
            return True
        pct, muted = get_volume()
        if pct != state["vol_pct"] or muted != state["vol_muted"]:
            state["vol_pct"], state["vol_muted"] = pct, muted
            osd.show_volume(pct, muted)
            if not muted and pct > 0:
                subprocess.Popen(["/usr/local/bin/edison-volume.sh", "pop"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    GLib.timeout_add(300, poll_volume)
    GLib.timeout_add(800, poll_power)
    GLib.timeout_add(1500, poll_rot_lock)
    GLib.timeout_add(3000, poll_wifi)
    GLib.timeout_add(4000, lambda: (check_low_battery(*get_power_state()[:2], get_power_state()[3]), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
