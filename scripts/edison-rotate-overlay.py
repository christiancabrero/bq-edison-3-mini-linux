#!/usr/bin/env python3
"""
Fullscreen Rotation Transition Overlay (GTK3 + Cairo):
Covers screen cleanly during xrandr --rotate + zzzfm/conky redraw so no
flicker or stale root wallpaper ever appears. Fades out smoothly on SIGUSR1.
"""
import os
import sys
import math
import time
import signal

sys.path.insert(0, "/usr/local/lib/edison-i18n")
try:
    from edison_i18n import tr
except Exception:
    tr = lambda k, **kw: "Rotating screen..."

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo

PID_FILE = "/tmp/edison_rot_overlay.pid"
READY_FILE = "/tmp/edison_rot_overlay.ready"

class RotateOverlay(Gtk.Window):
    def __init__(self, demo_sec=None):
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
        screen.connect("size-changed", self._on_screen_resized)

        self.start_ts = time.monotonic()
        self.fade_start = None
        self.fade_dur = 0.24
        self.max_dur = demo_sec if demo_sec is not None else 2.8
        self.caption = tr("rotating")
        self.ready_emitted = False

        self._fit_screen()
        self.connect("draw", self.on_draw)
        self.show_all()
        GLib.timeout_add(25, self._tick)

    def _fit_screen(self):
        scr = self.get_screen()
        w, h = scr.get_width(), scr.get_height()
        self.set_default_size(w, h)
        self.set_size_request(w, h)
        self.resize(w, h)
        self.move(0, 0)

    def _on_screen_resized(self, _scr):
        self._fit_screen()
        self.queue_draw()

    def begin_fade_out(self):
        if self.fade_start is None:
            self.fade_start = time.monotonic()

    def _tick(self):
        now = time.monotonic()
        if self.fade_start is None and (now - self.start_ts) >= self.max_dur:
            self.fade_start = now
        if self.fade_start is not None and (now - self.fade_start) >= self.fade_dur:
            Gtk.main_quit()
            return False
        self.queue_draw()
        return True

    def on_draw(self, widget, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        now = time.monotonic()
        elapsed = now - self.start_ts

        alpha = 1.0
        if self.fade_start is not None:
            alpha = max(0.0, 1.0 - (now - self.fade_start) / self.fade_dur)

        # Solid dark-slate backdrop (#0f172a) completely masks redraws
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.059, 0.090, 0.165, alpha)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        cx, cy = w / 2.0, h / 2.0 - 16.0

        # Subtle glowing halo behind rotation badge
        rad_glow = cairo.RadialGradient(cx, cy, 12, cx, cy, 110)
        rad_glow.add_color_stop_rgba(0.0, 0.220, 0.741, 0.973, 0.22 * alpha)
        rad_glow.add_color_stop_rgba(1.0, 0.059, 0.090, 0.165, 0.0)
        cr.set_source(rad_glow)
        cr.arc(cx, cy, 110, 0, 2 * math.pi)
        cr.fill()

        # Frosted circular badge
        cr.arc(cx, cy, 58, 0, 2 * math.pi)
        cr.set_source_rgba(0.10, 0.15, 0.25, 0.92 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.0)
        cr.set_source_rgba(0.220, 0.741, 0.973, 0.45 * alpha)
        cr.stroke()

        # Smoothly spinning dual rotation arrows
        angle = elapsed * 3.4
        cr.save()
        cr.translate(cx, cy)
        cr.rotate(angle)
        r = 36.0
        cr.set_line_width(4.2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for base in (0.0, math.pi):
            a0 = base + 0.35
            a1 = base + math.pi - 0.55
            cr.set_source_rgba(0.220, 0.741, 0.973, 0.96 * alpha)
            cr.arc(0, 0, r, a0, a1)
            cr.stroke()
            # Arrowhead at end of arc
            ex = r * math.cos(a1)
            ey = r * math.sin(a1)
            tx = -math.sin(a1)
            ty = math.cos(a1)
            nx = math.cos(a1)
            ny = math.sin(a1)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 10 + nx * 6, ey - ty * 10 + ny * 6)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 10 - nx * 6, ey - ty * 10 - ny * 6)
            cr.stroke()
        cr.restore()

        # Inner stylized tablet icon tilting gently
        tilt = 0.22 * math.sin(elapsed * 4.2)
        cr.save()
        cr.translate(cx, cy)
        cr.rotate(tilt)
        tw, th = 26.0, 34.0
        cr.rectangle(-tw / 2, -th / 2, tw, th)
        cr.set_source_rgba(0.06, 0.09, 0.16, 0.95 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.4)
        cr.set_source_rgba(0.92, 0.96, 1.0, 0.95 * alpha)
        cr.stroke()
        # Home dot
        cr.arc(0, th / 2 - 4.5, 1.7, 0, 2 * math.pi)
        cr.set_source_rgba(0.220, 0.741, 0.973, 0.95 * alpha)
        cr.fill()
        cr.restore()

        # Localized caption below icon
        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(16.0)
        ext = cr.text_extents(self.caption)
        cr.set_source_rgba(0.93, 0.96, 1.0, 0.95 * alpha)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + 92)
        cr.show_text(self.caption)
        if not self.ready_emitted:
            self.ready_emitted = True
            try:
                open(READY_FILE, "w").write("1")
            except OSError:
                pass
        return False

def main():
    demo = None
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        demo = 1.1
    try:
        open(PID_FILE, "w").write(str(os.getpid()))
    except OSError:
        pass

    ov = RotateOverlay(demo_sec=demo)
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR1, lambda: (ov.begin_fade_out(), False)[1])
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda: (ov.begin_fade_out(), False)[1])
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    try:
        Gtk.main()
    finally:
        try:
            if os.path.exists(PID_FILE) and open(PID_FILE).read().strip() == str(os.getpid()):
                os.remove(PID_FILE)
        except OSError:
            pass

if __name__ == "__main__":
    main()
