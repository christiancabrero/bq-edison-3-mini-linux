#!/usr/bin/env bash
# ==============================================================================
# Basic Rear / Secondary Camera Capture & Diagnostic Script (bq Edison 3 Mini)
# Automatically detects any secondary V4L2 capture camera (rear MIPI or USB OTG)
# and captures a photo using verified x86_64 V4L2 MMAP offsets.
# Usage:
#   edison-cam-rear.sh [OUTPUT_FILE] [--no-view]
# ==============================================================================
set -euo pipefail

PIC_DIR="${HOME}/Pictures"
mkdir -p "$PIC_DIR"
OUT_FILE=""
NO_VIEW=0

for arg in "$@"; do
  case "$arg" in
    --no-view) NO_VIEW=1 ;;
    *) [ -z "$OUT_FILE" ] && OUT_FILE="$arg" ;;
  esac
done

[ -z "$OUT_FILE" ] && OUT_FILE="${PIC_DIR}/rear_$(date +%Y%m%d_%H%M%S).jpg"

python3 - "$OUT_FILE" << 'PY'
import fcntl, glob, mmap, os, select, struct, subprocess, sys

out_path = sys.argv[1]

VIDIOC_QUERYCAP  = 0x80685600
VIDIOC_S_FMT     = 0xC0D05605
VIDIOC_REQBUFS   = 0xC0145608
VIDIOC_QUERYBUF  = 0xC0585609
VIDIOC_QBUF      = 0xC058560F
VIDIOC_DQBUF     = 0xC0585611
VIDIOC_STREAMON  = 0x40045612
VIDIOC_STREAMOFF = 0x40045613

V4L2_CAP_VIDEO_CAPTURE = 0x00000001
V4L2_CAP_STREAMING     = 0x04000000
V4L2_CAP_DEVICE_CAPS   = 0x80000000

# Find any secondary capture device (excluding primary atomisp front /dev/video0)
target = None
seen_atomisp = False
for path in sorted(glob.glob("/dev/video*"), key=lambda p: int(p.replace("/dev/video", "")) if p.replace("/dev/video", "").isdigit() else 999):
    try:
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        continue
    try:
        cap = bytearray(104)
        fcntl.ioctl(fd, VIDIOC_QUERYCAP, cap)
        driver = cap[0:16].split(b"\x00", 1)[0].decode("utf-8", "ignore").strip()
        card = cap[16:48].split(b"\x00", 1)[0].decode("utf-8", "ignore").strip()
        capabilities, device_caps = struct.unpack_from("<II", cap, 84)
        caps = device_caps if (capabilities & V4L2_CAP_DEVICE_CAPS) else capabilities
        if not (caps & V4L2_CAP_VIDEO_CAPTURE) or not (caps & V4L2_CAP_STREAMING):
            continue
        if driver == "atomisp" and not seen_atomisp:
            seen_atomisp = True
            continue  # Skip primary front OV2680 node
        if driver == "atomisp" and path in ("/dev/video1", "/dev/video2", "/dev/video3"):
            # On AtomISP without a second sensor bound, extra nodes are helper pipelines
            continue
        target = (path, driver, card)
        break
    except OSError:
        pass
    finally:
        os.close(fd)

if target is None:
    print("No rear or secondary camera detected (/dev/video*).", file=sys.stderr)
    print("Note: Front OV2680 works on /dev/video0 (use edison-cam-front.sh).", file=sys.stderr)
    print("The internal rear 5MP MIPI sensor on bq Edison 3 Mini is currently non-responsive on I2C2;", file=sys.stderr)
    print("plugging in any USB OTG webcam (uvcvideo) will be captured automatically by this script.", file=sys.stderr)
    sys.exit(2)

dev, driver, card = target
print(f"Secondary camera found: {dev} ({driver}: {card})")

fd = os.open(dev, os.O_RDWR)
bufs = []
try:
    chosen = None
    for pf_bytes in (b"YU12", b"YUYV", b"MJPG"):
        fmt = bytearray(208)
        struct.pack_into("<I", fmt, 0, 1)
        struct.pack_into("<II4s", fmt, 8, 640, 480, pf_bytes)
        try:
            fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)
            w, h, pf, fld, bpl, sizeimg = struct.unpack_from("<II4sIII", fmt, 8)
            if w > 0 and h > 0:
                chosen = (w, h, pf, bpl, sizeimg)
                break
        except OSError:
            continue
    if not chosen:
        raise RuntimeError("Could not negotiate capture format")
    w, h, pf, bpl, sizeimg = chosen
    print(f"Negotiated: {w}x{h} {pf.decode('ascii', 'ignore')} bpl={bpl}")

    req = bytearray(20)
    struct.pack_into("<III", req, 0, 4, 1, 1)
    fcntl.ioctl(fd, VIDIOC_REQBUFS, req)
    cnt = struct.unpack_from("<I", req, 0)[0]

    for i in range(cnt):
        b = bytearray(88)
        struct.pack_into("<III", b, 0, i, 1, 0)
        struct.pack_into("<I", b, 60, 1)
        fcntl.ioctl(fd, VIDIOC_QUERYBUF, b)
        off = struct.unpack_from("<I", b, 64)[0]
        length = struct.unpack_from("<I", b, 72)[0]
        mm = mmap.mmap(fd, length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=off)
        bufs.append((mm, length))
        fcntl.ioctl(fd, VIDIOC_QBUF, b)

    btype = struct.pack("<I", 1)
    fcntl.ioctl(fd, VIDIOC_STREAMON, btype)
    raw = None
    for n in range(10):
        r, _, _ = select.select([fd], [], [], 2.5)
        if not r:
            raise RuntimeError(f"Timeout waiting for frame {n}")
        b = bytearray(88)
        struct.pack_into("<I", b, 4, 1)
        struct.pack_into("<I", b, 60, 1)
        fcntl.ioctl(fd, VIDIOC_DQBUF, b)
        idx = struct.unpack_from("<I", b, 0)[0]
        used = struct.unpack_from("<I", b, 8)[0]
        if n == 8:
            raw = bytes(bufs[idx][0][: w * h * 3 // 2]) if pf == b"YU12" else bytes(bufs[idx][0][:used])
        fcntl.ioctl(fd, VIDIOC_QBUF, b)

    fcntl.ioctl(fd, VIDIOC_STREAMOFF, btype)
finally:
    for mm, _ in bufs:
        try:
            mm.close()
        except Exception:
            pass
    os.close(fd)

if pf == b"MJPG":
    with open(out_path, "wb") as f:
        f.write(raw)
else:
    pix = "yuv420p" if pf == b"YU12" else "yuyv422"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", pix,
         "-s", f"{w}x{h}", "-i", "pipe:0", "-frames:v", "1", "-q:v", "2", out_path],
        input=raw, check=True,
    )

print(f"SAVED: {out_path}")
PY

if [ "$NO_VIEW" -eq 0 ] && [ -n "${DISPLAY:-}" ] && [ -f "$OUT_FILE" ] && command -v feh >/dev/null 2>&1; then
  nohup feh --scale-down --auto-zoom "$OUT_FILE" </dev/null >/dev/null 2>&1 &
fi
