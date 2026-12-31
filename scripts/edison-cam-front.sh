#!/usr/bin/env bash
# ==============================================================================
# Basic Front Camera Photo Capture Script (bq Edison 3 Mini — OV2680 / AtomISP)
# Uses the hardware-verified x86_64 V4L2 MMAP struct offsets (208B fmt, 88B buf)
# and handles AtomISP's 4 KB page-padded YU12 buffers cleanly.
# Usage:
#   edison-cam-front.sh [OUTPUT_FILE] [--no-view]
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

[ -z "$OUT_FILE" ] && OUT_FILE="${PIC_DIR}/front_$(date +%Y%m%d_%H%M%S).jpg"

python3 - "$OUT_FILE" << 'PY'
import fcntl, mmap, os, select, struct, subprocess, sys

out_path = sys.argv[1]
dev = "/dev/video0"
if not os.path.exists(dev):
    print("ERROR: Front camera device /dev/video0 not found.", file=sys.stderr)
    sys.exit(1)

VIDIOC_S_FMT     = 0xC0D05605
VIDIOC_REQBUFS   = 0xC0145608
VIDIOC_QUERYBUF  = 0xC0585609
VIDIOC_QBUF      = 0xC058560F
VIDIOC_DQBUF     = 0xC0585611
VIDIOC_STREAMON  = 0x40045612
VIDIOC_STREAMOFF = 0x40045613

fd = os.open(dev, os.O_RDWR)
bufs = []
try:
    # x86_64 v4l2_format: 208 bytes, fmt.pix starts at byte offset 8
    fmt = bytearray(208)
    struct.pack_into("<I", fmt, 0, 1)  # V4L2_BUF_TYPE_VIDEO_CAPTURE
    struct.pack_into("<II4s", fmt, 8, 640, 480, b"YU12")
    fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)
    w, h, pf, fld, bpl, sizeimg = struct.unpack_from("<II4sIII", fmt, 8)
    print(f"Front camera negotiated: {w}x{h} {pf.decode('ascii', 'ignore')} bpl={bpl} sizeimage={sizeimg}")

    req = bytearray(20)
    struct.pack_into("<III", req, 0, 4, 1, 1)  # count=4, CAPTURE, MMAP
    fcntl.ioctl(fd, VIDIOC_REQBUFS, req)
    cnt = struct.unpack_from("<I", req, 0)[0]

    for i in range(cnt):
        b = bytearray(88)
        struct.pack_into("<III", b, 0, i, 1, 0)
        struct.pack_into("<I", b, 60, 1)  # memory=MMAP at offset 60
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
        r, _, _ = select.select([fd], [], [], 2.5)
        if not r:
            raise RuntimeError(f"Timeout waiting for frame {n}")
        b = bytearray(88)
        struct.pack_into("<I", b, 4, 1)   # type=CAPTURE
        struct.pack_into("<I", b, 60, 1)  # memory=MMAP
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

if not raw:
    print("ERROR: No frame captured.", file=sys.stderr)
    sys.exit(1)

if pf == b"YU12":
    try:
        import numpy as np
        from PIL import Image
        Y = np.frombuffer(raw[: w * h], dtype=np.uint8).reshape((h, w)).astype(np.float32)
        U = np.frombuffer(raw[w * h : w * h + w * h // 4], dtype=np.uint8).reshape((h // 2, w // 2)).repeat(2, 0).repeat(2, 1).astype(np.float32) - 128.0
        V = np.frombuffer(raw[w * h + w * h // 4 : w * h * 3 // 2], dtype=np.uint8).reshape((h // 2, w // 2)).repeat(2, 0).repeat(2, 1).astype(np.float32) - 128.0
        R = np.clip(Y + 1.402 * V, 0, 255).astype(np.uint8)
        G = np.clip(Y - 0.344136 * U - 0.714136 * V, 0, 255).astype(np.uint8)
        B = np.clip(Y + 1.772 * U, 0, 255).astype(np.uint8)
        Image.fromarray(np.stack([R, G, B], axis=-1)).save(out_path, quality=92)
    except Exception:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
             "-s", f"{w}x{h}", "-i", "pipe:0", "-frames:v", "1", "-q:v", "2", out_path],
            input=raw, check=True,
        )
else:
    pix = "yuyv422" if pf == b"YUYV" else "mjpeg"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo" if pix != "mjpeg" else "mjpeg"]
    if pix != "mjpeg":
        cmd += ["-pix_fmt", pix, "-s", f"{w}x{h}"]
    cmd += ["-i", "pipe:0", "-frames:v", "1", "-q:v", "2", out_path]
    subprocess.run(cmd, input=raw, check=True)

print(f"SAVED: {out_path}")
PY

if [ "$NO_VIEW" -eq 0 ] && [ -n "${DISPLAY:-}" ] && [ -f "$OUT_FILE" ] && command -v feh >/dev/null 2>&1; then
  nohup feh --scale-down --auto-zoom "$OUT_FILE" </dev/null >/dev/null 2>&1 &
fi
