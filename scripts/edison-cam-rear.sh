#!/usr/bin/env bash
# ==============================================================================
# Basic Rear 5MP Camera Photo Capture Script (bq Edison 3 Mini — OV5648 / AtomISP)
# Automatically selects the Rear 5MP OV5648 MIPI sensor via VIDIOC_S_INPUT on
# /dev/video0 (or falls back to any secondary USB OTG webcam) and saves a photo.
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
VIDIOC_ENUMINPUT = 0xC050561A
VIDIOC_S_INPUT   = 0xC0045627

V4L2_CAP_VIDEO_CAPTURE = 0x00000001
V4L2_CAP_STREAMING     = 0x04000000
V4L2_CAP_DEVICE_CAPS   = 0x80000000

target = None  # (path, input_idx, desc)

# 1. Check AtomISP /dev/video0 for Rear OV5648 MIPI sensor via VIDIOC_ENUMINPUT
if os.path.exists("/dev/video0"):
    try:
        fd = os.open("/dev/video0", os.O_RDWR | os.O_NONBLOCK)
        try:
            for idx in range(8):
                ibuf = bytearray(80)
                struct.pack_into("<I", ibuf, 0, idx)
                try:
                    fcntl.ioctl(fd, VIDIOC_ENUMINPUT, ibuf)
                except OSError:
                    break
                iname = ibuf[4:36].split(b"\x00", 1)[0].decode("utf-8", "ignore").strip()
                low = iname.lower()
                if "ov5648" in low or "3-0036" in low:
                    target = ("/dev/video0", idx, f"Rear 5MP MIPI ({iname})")
                    break
        finally:
            os.close(fd)
    except OSError:
        pass

# 2. Fallback to any USB OTG secondary V4L2 camera
if target is None:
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
            if driver != "atomisp" and (caps & V4L2_CAP_VIDEO_CAPTURE) and (caps & V4L2_CAP_STREAMING):
                target = (path, None, f"{driver}: {card}")
                break
        except OSError:
            pass
        finally:
            os.close(fd)

if target is None:
    print("ERROR: Rear camera (OV5648) not detected.", file=sys.stderr)
    sys.exit(2)

dev, input_idx, desc = target
print(f"Rear camera found: {dev} input={input_idx} ({desc})")

fd = os.open(dev, os.O_RDWR)
bufs = []
try:
    if input_idx is not None:
        fcntl.ioctl(fd, VIDIOC_S_INPUT, bytearray(struct.pack("<I", input_idx)))

    chosen = None
    for pf_bytes in (b"YU12", b"YUYV", b"MJPG"):
        fmt = bytearray(208)
        struct.pack_into("<I", fmt, 0, 1)
        struct.pack_into("<II4s", fmt, 8, 1280, 720, pf_bytes)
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
    print(f"Rear camera negotiated: {w}x{h} {pf.decode('ascii', 'ignore')} bpl={bpl} sizeimage={sizeimg}")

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
    for n in range(12):
        r, _, _ = select.select([fd], [], [], 3.0)
        if not r:
            raise RuntimeError(f"Timeout waiting for frame {n}")
        b = bytearray(88)
        struct.pack_into("<I", b, 4, 1)
        struct.pack_into("<I", b, 60, 1)
        fcntl.ioctl(fd, VIDIOC_DQBUF, b)
        idx = struct.unpack_from("<I", b, 0)[0]
        used = struct.unpack_from("<I", b, 8)[0]
        if n == 10:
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

if pf == b"YU12":
    try:
        from PIL import Image
        y_img = Image.frombytes("L", (w, h), raw[: w * h])
        u_img = Image.frombytes("L", (w // 2, h // 2), raw[w * h : w * h + w * h // 4]).resize((w, h), Image.NEAREST)
        v_img = Image.frombytes("L", (w // 2, h // 2), raw[w * h + w * h // 4 : w * h * 3 // 2]).resize((w, h), Image.NEAREST)
        Image.merge("YCbCr", (y_img, u_img, v_img)).convert("RGB").save(out_path, quality=92)
    except Exception:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
             "-s", f"{w}x{h}", "-i", "pipe:0", "-frames:v", "1", "-q:v", "2", out_path],
            input=raw, check=True,
        )
elif pf == b"MJPG":
    with open(out_path, "wb") as f:
        f.write(raw)
else:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuyv422",
         "-s", f"{w}x{h}", "-i", "pipe:0", "-frames:v", "1", "-q:v", "2", out_path],
        input=raw, check=True,
    )

print(f"SAVED: {out_path}")
PY

if [ "$NO_VIEW" -eq 0 ] && [ -n "${DISPLAY:-}" ] && [ -f "$OUT_FILE" ] && command -v feh >/dev/null 2>&1; then
  nohup feh --scale-down --auto-zoom "$OUT_FILE" </dev/null >/dev/null 2>&1 &
fi
