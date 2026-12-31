#!/usr/bin/env python3
"""
Windows-style Touch Controller for bq Edison 3 Mini (Goodix GT9271) using EVIOCGRAB + /dev/uinput.
- 1 short tap on icon         -> clean BTN_LEFT click (select icon)
- 1 short tap on empty space  -> clean BTN_LEFT click (deselect all)
- Double-tap on icon          -> clean double BTN_LEFT (open file/folder/app)
- Touch + drag on empty space -> smooth BTN_LEFT drag (rubber-band multi-selection)
- Touch + drag on icon(s)     -> smooth BTN_LEFT drag (move selected icon(s)/file(s))
- Long-press still (>= 480ms) -> pure BTN_RIGHT (preserves multi-selection, menu stays open on release!)
- 2-finger swipe (V / H)      -> silky-smooth HI_RES + classic scroll (natural or normal mode, hot-reloaded!)
- 2-finger quick tap          -> pure BTN_RIGHT (instant right-click)
"""
import os
import re
import glob
import math
import time
import fcntl
import select
import struct
import signal
import atexit

# Linux input constants
EV_SYN = 0x00
EV_KEY = 0x01
EV_REL = 0x02
EV_ABS = 0x03

SYN_REPORT = 0
BTN_LEFT   = 0x110
BTN_RIGHT  = 0x111
BTN_MIDDLE = 0x112
BTN_TOUCH  = 0x14a

REL_HWHEEL        = 0x06
REL_WHEEL         = 0x08
REL_WHEEL_HI_RES  = 0x0b
REL_HWHEEL_HI_RES = 0x0c

ABS_X = 0x00
ABS_Y = 0x01
ABS_MT_SLOT = 0x2F
ABS_MT_POSITION_X = 0x35
ABS_MT_POSITION_Y = 0x36
ABS_MT_TRACKING_ID = 0x39

# ioctl constants (x86_64 Linux)
EVIOCGRAB     = 0x40044590
UI_SET_EVBIT  = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566
UI_SET_ABSBIT = 0x40045567
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502

BUS_VIRTUAL = 0x06
ABS_MAX_VAL = 4095

# Tuning (Goodix GT9271 raw range 0..4095 on 800x1280 panel)
LONG_PRESS_SEC    = 0.48   # hold still 480ms -> pure right-click
DRAG_START_DIST   = 90     # ~18-24 px drift -> start native drag / rubber-band selection
TWO_FINGER_TAP_T  = 0.30   # quick 2-finger tap <= 300ms -> instant right-click
MIN_TAP_HOVER_SEC = 0.065  # >=65ms pointer settle so IceWM submenus open & stay open on 1 tap

# Smooth high-resolution scrolling parameters
# 120 hi-res units = 1 classic wheel notch; emit smooth micro-steps of 15 units
RAW_PER_NOTCH_Y   = 82.0   # raw units per full vertical notch (smoother & more responsive)
RAW_PER_NOTCH_X   = 96.0   # raw units per full horizontal notch
HI_RES_STEP       = 15     # micro-step granularity (8 micro-steps per notch)
EMA_ALPHA         = 0.55   # exponential smoothing factor for finger delta

EV_FMT = "llHHi"
EV_SIZE = struct.calcsize(EV_FMT)

def find_touch_device():
    try:
        txt = open("/proc/bus/input/devices").read()
    except OSError:
        return None
    for block in txt.split("\n\n"):
        if re.search(r"Goodix|GT9", block, re.I):
            m = re.search(r"Handlers=.*\b(event\d+)\b", block)
            if m:
                return f"/dev/input/{m.group(1)}"
    return None

def get_rotation():
    try:
        return open("/tmp/edison_rot").read().strip()
    except OSError:
        return "normal"

def get_scroll_mode():
    """Return 'natural' or 'normal' from user/system config (hot-reloaded)."""
    candidates = sorted(glob.glob("/home/*/.config/edison-touch/touch.conf")) + [
        "/etc/edison-touch/touch.conf"
    ]
    for path in candidates:
        try:
            for line in open(path):
                line = line.strip()
                if line.startswith("scroll_mode="):
                    val = line.split("=", 1)[1].strip().lower()
                    if val in ("natural", "normal"):
                        return val
        except OSError:
            pass
    return "natural"

def map_coords(x, y, rot):
    x = max(0, min(ABS_MAX_VAL, x))
    y = max(0, min(ABS_MAX_VAL, y))
    if rot == "right":
        return y, ABS_MAX_VAL - x
    elif rot == "left":
        return ABS_MAX_VAL - y, x
    elif rot == "inverted":
        return ABS_MAX_VAL - x, ABS_MAX_VAL - y
    return x, y

def map_delta(dx, dy, rot):
    if rot == "right":
        return dy, -dx
    elif rot == "left":
        return -dy, dx
    elif rot == "inverted":
        return -dx, -dy
    return dx, dy

class VirtualPointer:
    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        for ev in (EV_SYN, EV_KEY, EV_ABS, EV_REL):
            fcntl.ioctl(self.fd, UI_SET_EVBIT, ev)
        for btn in (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, btn)
        for rel in (REL_WHEEL, REL_HWHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES):
            fcntl.ioctl(self.fd, UI_SET_RELBIT, rel)
        for ax in (ABS_X, ABS_Y):
            fcntl.ioctl(self.fd, UI_SET_ABSBIT, ax)

        absmax = [0] * 64
        absmin = [0] * 64
        absfuzz = [0] * 64
        absflat = [0] * 64
        absmax[ABS_X] = ABS_MAX_VAL
        absmax[ABS_Y] = ABS_MAX_VAL

        name = b"Edison Touch Mouse".ljust(80, b"\x00")
        udev = (
            name
            + struct.pack("HHHHI", BUS_VIRTUAL, 0x1234, 0x5678, 1, 0)
            + struct.pack("64i", *absmax)
            + struct.pack("64i", *absmin)
            + struct.pack("64i", *absfuzz)
            + struct.pack("64i", *absflat)
        )
        os.write(self.fd, udev)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)

    def _emit(self, ev_type, code, val):
        t = time.time()
        sec = int(t)
        usec = int((t - sec) * 1e6)
        os.write(self.fd, struct.pack(EV_FMT, sec, usec, ev_type, code, int(val)))

    def syn(self):
        self._emit(EV_SYN, SYN_REPORT, 0)

    def move(self, rx, ry, rot):
        mx, my = map_coords(rx, ry, rot)
        self._emit(EV_ABS, ABS_X, mx)
        self._emit(EV_ABS, ABS_Y, my)
        self.syn()

    def btn(self, code, down):
        self._emit(EV_KEY, code, 1 if down else 0)
        self.syn()

    def click(self, code, rx, ry, rot):
        self.move(rx, ry, rot)
        self.btn(code, True)
        time.sleep(0.02)
        self.btn(code, False)

    def wheel_smooth(self, hi_code, lo_code, hi_val, lo_val):
        if hi_val:
            self._emit(EV_REL, hi_code, hi_val)
        if lo_val:
            self._emit(EV_REL, lo_code, lo_val)
        if hi_val or lo_val:
            self.syn()

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        except Exception:
            pass
        try:
            os.close(self.fd)
        except Exception:
            pass

def main():
    try:
        os.nice(-10)
    except OSError:
        pass
    dev = None
    for _ in range(15):
        dev = find_touch_device()
        if dev and os.path.exists(dev):
            break
        time.sleep(1)
    if not dev:
        raise SystemExit("Goodix touchscreen not found")

    vptr = VirtualPointer()
    in_fd = os.open(dev, os.O_RDONLY)
    fcntl.ioctl(in_fd, EVIOCGRAB, 1)

    def cleanup(*_args):
        try:
            fcntl.ioctl(in_fd, EVIOCGRAB, 0)
        except Exception:
            pass
        try:
            os.close(in_fd)
        except Exception:
            pass
        vptr.close()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, cleanup)
    signal.signal(signal.SIGINT, cleanup)
    atexit.register(vptr.close)

    state = "IDLE"
    rot = get_rotation()
    scroll_mode = get_scroll_mode()

    cur_slot = 0
    slots = {}
    cur_x = cur_y = 0
    down_x = down_y = 0
    down_mono = 0.0
    just_pressed = False

    multi_start_mono = 0.0
    multi_scrolled = False
    prev_avg = None
    ema_dx = 0.0
    ema_dy = 0.0
    hires_acc_y = 0.0
    hires_acc_x = 0.0
    notch_acc_y = 0
    notch_acc_x = 0

    def reset_scroll_state():
        nonlocal prev_avg, ema_dx, ema_dy, hires_acc_y, hires_acc_x, notch_acc_y, notch_acc_x
        prev_avg = None
        ema_dx = ema_dy = 0.0
        hires_acc_y = hires_acc_x = 0.0
        notch_acc_y = notch_acc_x = 0

    while True:
        timeout = None
        if state == "PENDING":
            rem = (down_mono + LONG_PRESS_SEC) - time.monotonic()
            timeout = max(0.0, rem)

        r, _, _ = select.select([in_fd], [], [], timeout)

        if not r:
            if state == "PENDING":
                state = "LONG_DONE"
                vptr.click(BTN_RIGHT, down_x, down_y, rot)
            continue

        data = os.read(in_fd, EV_SIZE)
        if len(data) < EV_SIZE:
            break
        sec, usec, ev_type, code, val = struct.unpack(EV_FMT, data)

        if ev_type == EV_ABS:
            if code == ABS_MT_SLOT:
                cur_slot = val
            elif code == ABS_MT_TRACKING_ID:
                if val >= 0:
                    slots.setdefault(cur_slot, [cur_x, cur_y])
                    if len(slots) >= 2 and state != "MULTI":
                        if state == "DRAGGING":
                            vptr.btn(BTN_LEFT, False)
                        state = "MULTI"
                        scroll_mode = get_scroll_mode()
                        multi_start_mono = time.monotonic()
                        multi_scrolled = False
                        reset_scroll_state()
                else:
                    slots.pop(cur_slot, None)
                    if len(slots) < 2:
                        reset_scroll_state()
            elif code == ABS_MT_POSITION_X:
                slots.setdefault(cur_slot, [val, cur_y])[0] = val
                if cur_slot == 0:
                    cur_x = val
            elif code == ABS_MT_POSITION_Y:
                slots.setdefault(cur_slot, [cur_x, val])[1] = val
                if cur_slot == 0:
                    cur_y = val
            elif code == ABS_X:
                cur_x = val
            elif code == ABS_Y:
                cur_y = val

        elif ev_type == EV_KEY and code == BTN_TOUCH:
            if val == 1:
                rot = get_rotation()
                scroll_mode = get_scroll_mode()
                just_pressed = True
                down_mono = time.monotonic()
                if len(slots) >= 2:
                    state = "MULTI"
                    multi_start_mono = down_mono
                    multi_scrolled = False
                    reset_scroll_state()
                else:
                    state = "PENDING"
            elif val == 0:
                if state == "PENDING":
                    # Guarantee >= MIN_TAP_HOVER_SEC pointer settle for IceWM submenus
                    dt = time.monotonic() - down_mono
                    if dt < MIN_TAP_HOVER_SEC:
                        time.sleep(MIN_TAP_HOVER_SEC - dt)
                    vptr.click(BTN_LEFT, down_x, down_y, rot)
                elif state == "DRAGGING":
                    vptr.move(cur_x, cur_y, rot)
                    vptr.btn(BTN_LEFT, False)
                elif state == "MULTI":
                    if not multi_scrolled and (time.monotonic() - multi_start_mono) <= TWO_FINGER_TAP_T:
                        vptr.click(BTN_RIGHT, cur_x, cur_y, rot)
                state = "IDLE"
                just_pressed = False
                slots.clear()
                reset_scroll_state()

        elif ev_type == EV_SYN and code == SYN_REPORT:
            if just_pressed:
                down_x, down_y = cur_x, cur_y
                just_pressed = False
                if state == "PENDING":
                    vptr.move(down_x, down_y, rot)
            elif state == "PENDING":
                dist = math.hypot(cur_x - down_x, cur_y - down_y)
                if dist >= DRAG_START_DIST:
                    state = "DRAGGING"
                    vptr.move(down_x, down_y, rot)
                    vptr.btn(BTN_LEFT, True)
                    vptr.move(cur_x, cur_y, rot)
            elif state == "DRAGGING":
                vptr.move(cur_x, cur_y, rot)
            elif state == "MULTI" and len(slots) >= 2:
                pts = list(slots.values())
                avg_x = sum(p[0] for p in pts) / len(pts)
                avg_y = sum(p[1] for p in pts) / len(pts)
                if prev_avg is not None:
                    raw_dx = avg_x - prev_avg[0]
                    raw_dy = avg_y - prev_avg[1]
                    sdx, sdy = map_delta(raw_dx, raw_dy, rot)

                    # Exponential smoothing to eliminate capacitive micro-jitter
                    ema_dx = EMA_ALPHA * sdx + (1.0 - EMA_ALPHA) * ema_dx
                    ema_dy = EMA_ALPHA * sdy + (1.0 - EMA_ALPHA) * ema_dy

                    # Direction sign:
                    # natural: fingers UP (sdy < 0) -> scroll DOWN (REL_WHEEL < 0) -> sign = +1
                    # normal:  fingers UP (sdy < 0) -> scroll UP   (REL_WHEEL > 0) -> sign = -1
                    sign_y = 1.0 if scroll_mode == "natural" else -1.0
                    sign_x = -1.0 if scroll_mode == "natural" else 1.0

                    # Velocity curve: slight boost for quick swipes, fine control for slow reading
                    speed_y = abs(ema_dy)
                    gain_y = 1.0 + min(0.85, speed_y / 140.0)
                    hires_acc_y += (ema_dy * sign_y * gain_y) * (120.0 / RAW_PER_NOTCH_Y)

                    speed_x = abs(ema_dx)
                    gain_x = 1.0 + min(0.65, speed_x / 160.0)
                    hires_acc_x += (ema_dx * sign_x * gain_x) * (120.0 / RAW_PER_NOTCH_X)

                    if abs(hires_acc_y) >= HI_RES_STEP:
                        chunks = int(hires_acc_y / HI_RES_STEP)
                        hi_val = chunks * HI_RES_STEP
                        hires_acc_y -= hi_val
                        notch_acc_y += hi_val
                        lo_val = 0
                        if abs(notch_acc_y) >= 120:
                            lo_val = int(notch_acc_y / 120)
                            notch_acc_y -= lo_val * 120
                        vptr.wheel_smooth(REL_WHEEL_HI_RES, REL_WHEEL, hi_val, lo_val)
                        multi_scrolled = True

                    if abs(hires_acc_x) >= HI_RES_STEP:
                        chunks = int(hires_acc_x / HI_RES_STEP)
                        hi_val = chunks * HI_RES_STEP
                        hires_acc_x -= hi_val
                        notch_acc_x += hi_val
                        lo_val = 0
                        if abs(notch_acc_x) >= 120:
                            lo_val = int(notch_acc_x / 120)
                            notch_acc_x -= lo_val * 120
                        vptr.wheel_smooth(REL_HWHEEL_HI_RES, REL_HWHEEL, hi_val, lo_val)
                        multi_scrolled = True
                prev_avg = (avg_x, avg_y)

if __name__ == "__main__":
    main()
