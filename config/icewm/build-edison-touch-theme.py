#!/usr/bin/env python3
"""
Generate the EdisonTouch modern flat dark touch-friendly IceWM theme.
Usage:
  python3 build-edison-touch-theme.py [TARGET_DIR]
Default TARGET_DIR: /usr/share/icewm/themes/EdisonTouch
"""
import math
import os
import sys

tdir = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/icewm/themes/EdisonTouch"
os.makedirs(os.path.join(tdir, "taskbar"), exist_ok=True)


def write_xpm(path, width, height, palette, pixel_fn):
    lines = [
        "/* XPM */",
        "static char * img[] = {",
        f'"{width} {height} {len(palette)} 1",',
    ]
    for ch, col in palette.items():
        lines.append(f'"{ch} c {col}",')
    for y in range(height):
        row = "".join(pixel_fn(x, y) for x in range(width))
        comma = "," if y < height - 1 else ""
        lines.append(f'"{row}"{comma}')
    lines.append("};")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# 46px tall dark slate taskbar backgrounds
write_xpm(
    f"{tdir}/taskbar/taskbarbg.xpm",
    4,
    46,
    {".": "#0f172a", "t": "#1e293b"},
    lambda x, y: "t" if y == 0 else ".",
)
write_xpm(
    f"{tdir}/taskbar/taskbuttonbg.xpm",
    4,
    46,
    {".": "#1e293b", "b": "#0f172a"},
    lambda x, y: "b" if y in (0, 1, 44, 45) else ".",
)
write_xpm(
    f"{tdir}/taskbar/taskbuttonactive.xpm",
    4,
    46,
    {".": "#1e3a5f", "a": "#38bdf8", "b": "#0f172a"},
    lambda x, y: "a" if y >= 43 else ("b" if y <= 1 else "."),
)
write_xpm(
    f"{tdir}/taskbar/taskbuttonminimized.xpm",
    4,
    46,
    {".": "#131c31", "b": "#0f172a"},
    lambda x, y: "b" if y in (0, 1, 44, 45) else ".",
)
write_xpm(
    f"{tdir}/menusel.xpm",
    4,
    34,
    {".": "#2563eb"},
    lambda x, y: ".",
)


# 48x46 Start button (3x3 app-drawer grid dots inside blue rounded pill)
def start_px(x, y):
    if y < 6 or y >= 40 or x < 6 or x >= 42:
        return "."
    dx = min(x - 6, 41 - x)
    dy = min(y - 6, 39 - y)
    if dx + dy < 4:
        return "."
    for cx in (16, 24, 32):
        for cy in (15, 23, 31):
            if abs(x - cx) <= 2 and abs(y - cy) <= 2:
                return "w"
    return "p"


for name in ("start.xpm", "icewm.xpm", "linux.xpm"):
    write_xpm(
        f"{tdir}/taskbar/{name}",
        48,
        46,
        {".": "#0f172a", "p": "#2563eb", "w": "#f8fafc"},
        start_px,
    )

# 40px Titlebar tiles
for prefix, bg in [("titleA", "#1e293b"), ("titleI", "#0f172a")]:
    for suf in ("B", "S", "T", "L", "R", "M", "P", "Q"):
        write_xpm(f"{tdir}/{prefix}{suf}.xpm", 4, 40, {".": bg}, lambda x, y: ".")


# Finger-friendly 40x80 circular titlebar buttons (top=normal, bottom=pressed)
def make_title_btn(filename, bg_norm, bg_press, glyph_fn, accent_norm, accent_press):
    def px(x, y):
        pressed = y >= 40
        ly = y - 40 if pressed else y
        cx, cy = 20, 20
        dist = math.hypot(x - cx, ly - cy)
        if dist > 13.5:
            return "b" if not pressed else "B"
        if glyph_fn(x - cx, ly - cy):
            return "w"
        return "c" if not pressed else "C"

    write_xpm(
        f"{tdir}/{filename}",
        40,
        80,
        {
            "b": bg_norm,
            "B": bg_press,
            "c": accent_norm,
            "C": accent_press,
            "w": "#f8fafc",
        },
        px,
    )


def glyph_x(dx, dy):
    return (abs(abs(dx) - abs(dy)) <= 1.2) and abs(dx) <= 5 and abs(dy) <= 5


def glyph_max(dx, dy):
    return (abs(dx) <= 5 and abs(dy) <= 5) and (abs(dx) >= 4 or abs(dy) >= 4)


def glyph_res(dx, dy):
    sq1 = (dx >= -5 and dx <= 2 and dy >= -2 and dy <= 5) and (
        dx in (-5, 2) or dy in (-2, 5)
    )
    sq2 = (dx >= -2 and dx <= 5 and dy >= -5 and dy <= 2) and (
        dx in (-2, 5) or dy in (-5, 2)
    )
    return sq1 or sq2


def glyph_min(dx, dy):
    return abs(dx) <= 5 and abs(dy - 2) <= 1


def glyph_menu(dx, dy):
    return abs(dx) <= 6 and dy in (-4, 0, 4)


make_title_btn("closeA.xpm", "#1e293b", "#1e293b", glyph_x, "#dc2626", "#991b1b")
make_title_btn("closeI.xpm", "#0f172a", "#0f172a", glyph_x, "#475569", "#dc2626")
make_title_btn("closeO.xpm", "#1e293b", "#1e293b", glyph_x, "#ef4444", "#991b1b")

make_title_btn("maximizeA.xpm", "#1e293b", "#1e293b", glyph_max, "#2563eb", "#1d4ed8")
make_title_btn("maximizeI.xpm", "#0f172a", "#0f172a", glyph_max, "#334155", "#2563eb")
make_title_btn("maximizeO.xpm", "#1e293b", "#1e293b", glyph_max, "#3b82f6", "#1d4ed8")

make_title_btn("restoreA.xpm", "#1e293b", "#1e293b", glyph_res, "#2563eb", "#1d4ed8")
make_title_btn("restoreI.xpm", "#0f172a", "#0f172a", glyph_res, "#334155", "#2563eb")
make_title_btn("restoreO.xpm", "#1e293b", "#1e293b", glyph_res, "#3b82f6", "#1d4ed8")

make_title_btn("minimizeA.xpm", "#1e293b", "#1e293b", glyph_min, "#d97706", "#b45309")
make_title_btn("minimizeI.xpm", "#0f172a", "#0f172a", glyph_min, "#334155", "#d97706")
make_title_btn("minimizeO.xpm", "#1e293b", "#1e293b", glyph_min, "#f59e0b", "#b45309")

make_title_btn("menuButtonA.xpm", "#1e293b", "#1e293b", glyph_menu, "#334155", "#2563eb")
make_title_btn("menuButtonI.xpm", "#0f172a", "#0f172a", glyph_menu, "#1e293b", "#2563eb")

theme_txt = """ThemeName="EdisonTouch"
ThemeDescription="Modern flat dark touch-friendly theme for antiX Touch / bq Edison 3 Mini"
ThemeAuthor="antiX Touch Community"
Look=flat

TitleBarHeight=40
TitleBarJustify=12
TitleBarCentered=0
RolloverButtonsSupported=1
ShowMenuButtonIcon=0
TitleButtonsLeft="s"
TitleButtonsRight="xmi"
TitleButtonsSupported="xmis"

BorderSizeX=3
BorderSizeY=3
DlgBorderSizeX=3
DlgBorderSizeY=3
CornerSizeX=28
CornerSizeY=28

MenuIconSize=28
SmallIconSize=30
LargeIconSize=40
HugeIconSize=48

ColorNormalBorder="#1e293b"
ColorActiveBorder="#2563eb"

ColorNormalTitleBar="#0f172a"
ColorNormalTitleBarText="#64748b"
ColorActiveTitleBar="#1e293b"
ColorActiveTitleBarText="#f8fafc"

ColorNormalMenu="#0f172a"
ColorActiveMenuItem="#2563eb"
ColorNormalMenuItemText="#e2e8f0"
ColorActiveMenuItemText="#ffffff"
ColorDisabledMenuItemText="#475569"

ColorMoveSizeStatus="#1e293b"
ColorMoveSizeStatusText="#f8fafc"

ColorDefaultTaskBar="#0f172a"
ColorNormalTaskBarApp="#1e293b"
ColorNormalTaskBarAppText="#cbd5e1"
ColorActiveTaskBarApp="#1e3a5f"
ColorActiveTaskBarAppText="#ffffff"
ColorMinimizedTaskBarApp="#131c31"
ColorMinimizedTaskBarAppText="#64748b"

ColorNormalButton="#1e293b"
ColorNormalButtonText="#f1f5f9"
ColorActiveButton="#2563eb"
ColorActiveButtonText="#ffffff"

ColorClock="#0f172a"
ColorClockText="#e2e8f0"
ColorCPUStatusUser="#38bdf8"
ColorCPUStatusSystem="#f59e0b"
ColorCPUStatusIdle="#1e293b"
ColorMEMStatusUser="#22c55e"
ColorMEMStatusBuffers="#38bdf8"
ColorMEMStatusCached="#6366f1"
ColorMEMStatusFree="#1e293b"
ColorNetSend="#38bdf8"
ColorNetReceive="#22c55e"
ColorNetIdle="#1e293b"

ColorToolTip="#1e293b"
ColorToolTipText="#f8fafc"
ColorQuickSwitch="#0f172a"
ColorQuickSwitchText="#f8fafc"
ColorQuickSwitchActive="#2563eb"

TitleFontNameXft="Noto Sans:size=12:bold"
MenuFontNameXft="Noto Sans:size=12"
StatusFontNameXft="Noto Sans:size=11"
QuickSwitchFontNameXft="Noto Sans:size=12:bold"
NormalButtonFontNameXft="Noto Sans:size=11"
ActiveButtonFontNameXft="Noto Sans:size=11:bold"
NormalTaskBarFontNameXft="Noto Sans:size=11"
ActiveTaskBarFontNameXft="Noto Sans:size=11:bold"
ClockFontNameXft="Noto Sans:size=12:bold"
ToolTipFontNameXft="Noto Sans:size=11"
"""
with open(f"{tdir}/default.theme", "w", encoding="utf-8") as f:
    f.write(theme_txt)
print(f"EdisonTouch theme generated in {tdir}")
