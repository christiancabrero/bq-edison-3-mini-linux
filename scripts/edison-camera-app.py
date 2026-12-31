#!/usr/bin/env python3
"""
antiX Touch Camera App (GTK3 + Cairo + Verified x86_64 V4L2 MMAP + NumPy/PIL)
- Uses the exact hardware-verified x86_64 V4L2 struct layouts (208B v4l2_format @ offset 8,
  88B v4l2_buffer @ offsets 60/64/72) proven on Intel AtomISP2400 + OV2680.
- Instant live preview via vectorized NumPy YU12/YUYV -> BGR0 (zero-copy Cairo RGB24)
  with zero ffmpeg pipe deadlocks.
- Instant photo capture to ~/Pictures/ (PIL/ffmpeg) + shutter flash + live gallery thumbnail.
- Live MP4 video recording with pulsing REC timer.
- Multi-camera switching (Front OV2680 + any rear / USB OTG camera).
- 5-language i18n (en, es, fr, zh, ja via edison_i18n).
"""
import fcntl
import glob
import math
import mmap
import os
import queue
import select
import signal
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime

sys.path.insert(0, "/usr/local/lib/edison-i18n")
try:
    from edison_i18n import tr
except Exception:
    def tr(k, **kw):
        return k.format(**kw) if kw else k

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
import cairo

try:
    import numpy as np
except Exception:
    np = None

try:
    from PIL import Image
except Exception:
    Image = None

# --- Exact x86_64 Linux V4L2 ioctl numbers ---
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


def discover_cameras():
    """Return list of dicts: {path, input_idx, driver, card, label} for usable capture sensors."""
    cams = []
    seen_atomisp = False
    for path in sorted(
        glob.glob("/dev/video*"),
        key=lambda p: int(p.replace("/dev/video", "")) if p.replace("/dev/video", "").isdigit() else 999,
    ):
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
            if driver == "atomisp":
                if seen_atomisp:
                    continue
                seen_atomisp = True
                # Enumerate all physical MIPI sensors attached to AtomISP (ignoring test pattern generator)
                found_inputs = []
                for idx in range(8):
                    ibuf = bytearray(80)
                    struct.pack_into("<I", ibuf, 0, idx)
                    try:
                        fcntl.ioctl(fd, VIDIOC_ENUMINPUT, ibuf)
                    except OSError:
                        break
                    iname = ibuf[4:36].split(b"\x00", 1)[0].decode("utf-8", "ignore").strip()
                    low = iname.lower()
                    if "tpg" in low:
                        continue
                    if "ov5648" in low or "3-0036" in low:
                        label = tr("cam_rear_label")
                    elif "ov2680" in low or "2-0036" in low:
                        label = tr("cam_front_label")
                    else:
                        label = iname or f"MIPI #{idx}"
                    found_inputs.append({"path": path, "input_idx": idx, "driver": driver, "card": iname, "label": label})
                if found_inputs:
                    cams.extend(found_inputs)
                else:
                    cams.append({"path": path, "input_idx": 0, "driver": driver, "card": card, "label": tr("cam_front_label")})
            else:
                label = card or os.path.basename(path)
                cams.append({"path": path, "input_idx": None, "driver": driver, "card": card, "label": label})
        except OSError:
            pass
        finally:
            os.close(fd)
    return cams


def convert_frame_to_rgb_and_bgr0(raw, pf, w, h):
    """
    Convert a raw V4L2 frame (YU12 / YUYV / MJPG) to (rgb_bytes, bgr0_bytes).
    Uses fast vectorized NumPy when available (zero subprocess overhead / zero deadlock),
    falling back to single-frame ffmpeg only if NumPy is unavailable or format is MJPG.
    """
    if pf == b"YU12" and np is not None and len(raw) >= w * h * 3 // 2:
        Y = np.frombuffer(raw[: w * h], dtype=np.uint8).reshape((h, w)).astype(np.float32)
        U = (
            np.frombuffer(raw[w * h : w * h + w * h // 4], dtype=np.uint8)
            .reshape((h // 2, w // 2))
            .repeat(2, 0)
            .repeat(2, 1)
            .astype(np.float32)
            - 128.0
        )
        V = (
            np.frombuffer(raw[w * h + w * h // 4 : w * h * 3 // 2], dtype=np.uint8)
            .reshape((h // 2, w // 2))
            .repeat(2, 0)
            .repeat(2, 1)
            .astype(np.float32)
            - 128.0
        )
        R = np.clip(Y + 1.402 * V, 0, 255).astype(np.uint8)
        G = np.clip(Y - 0.344136 * U - 0.714136 * V, 0, 255).astype(np.uint8)
        B = np.clip(Y + 1.772 * U, 0, 255).astype(np.uint8)
        rgb = np.stack([R, G, B], axis=-1)
        bgr0 = np.empty((h, w, 4), dtype=np.uint8)
        bgr0[:, :, 0] = B
        bgr0[:, :, 1] = G
        bgr0[:, :, 2] = R
        bgr0[:, :, 3] = 255
        return rgb.tobytes(), bgr0.tobytes()

    if pf == b"YUYV" and np is not None and len(raw) >= w * h * 2:
        arr = np.frombuffer(raw[: w * h * 2], dtype=np.uint8).reshape((h, w // 2, 4)).astype(np.float32)
        y0, u, y1, v = arr[:, :, 0], arr[:, :, 1] - 128.0, arr[:, :, 2], arr[:, :, 3] - 128.0
        Y = np.empty((h, w), dtype=np.float32)
        Y[:, 0::2] = y0
        Y[:, 1::2] = y1
        U = np.repeat(u, 2, axis=1)
        V = np.repeat(v, 2, axis=1)
        R = np.clip(Y + 1.402 * V, 0, 255).astype(np.uint8)
        G = np.clip(Y - 0.344136 * U - 0.714136 * V, 0, 255).astype(np.uint8)
        B = np.clip(Y + 1.772 * U, 0, 255).astype(np.uint8)
        rgb = np.stack([R, G, B], axis=-1)
        bgr0 = np.empty((h, w, 4), dtype=np.uint8)
        bgr0[:, :, 0] = B
        bgr0[:, :, 1] = G
        bgr0[:, :, 2] = R
        bgr0[:, :, 3] = 255
        return rgb.tobytes(), bgr0.tobytes()

    if pf == b"YU12" and Image is not None and len(raw) >= w * h * 3 // 2:
        # Native C-speed Pillow YCbCr -> RGB -> BGRX (zero numpy or ffmpeg dependency!)
        y_img = Image.frombytes("L", (w, h), raw[: w * h])
        u_img = Image.frombytes("L", (w // 2, h // 2), raw[w * h : w * h + w * h // 4]).resize((w, h), Image.NEAREST)
        v_img = Image.frombytes("L", (w // 2, h // 2), raw[w * h + w * h // 4 : w * h * 3 // 2]).resize((w, h), Image.NEAREST)
        rgb_img = Image.merge("YCbCr", (y_img, u_img, v_img)).convert("RGB")
        return rgb_img.tobytes(), rgb_img.tobytes("raw", "BGRX")

    if pf == b"MJPG" and Image is not None:
        import io
        rgb_img = Image.open(io.BytesIO(raw)).convert("RGB")
        if rgb_img.size != (w, h):
            rgb_img = rgb_img.resize((w, h), Image.BILINEAR)
        return rgb_img.tobytes(), rgb_img.tobytes("raw", "BGRX")

    # Fallback via single-frame ffmpeg decode (YUYV without numpy, NV12, etc.)
    if pf == b"MJPG":
        cmd = ["ffmpeg", "-loglevel", "error", "-f", "mjpeg", "-i", "pipe:0",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "pipe:1"]
    else:
        pix = "yuv420p" if pf == b"YU12" else ("nv12" if pf == b"NV12" else "yuyv422")
        cmd = ["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", pix,
               "-s", f"{w}x{h}", "-i", "pipe:0", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    p = subprocess.run(cmd, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1.5)
    if len(p.stdout) != w * h * 3:
        return None, None
    rgb_b = p.stdout
    if np is not None:
        arr = np.frombuffer(rgb_b, dtype=np.uint8).reshape((h, w, 3))
        bgr0 = np.empty((h, w, 4), dtype=np.uint8)
        bgr0[:, :, 0] = arr[:, :, 2]
        bgr0[:, :, 1] = arr[:, :, 1]
        bgr0[:, :, 2] = arr[:, :, 0]
        bgr0[:, :, 3] = 255
        return rgb_b, bgr0.tobytes()
    # Pure Python RGB24 -> BGR0 fallback
    out = bytearray(w * h * 4)
    out[0::4] = rgb_b[2::3]
    out[1::4] = rgb_b[1::3]
    out[2::4] = rgb_b[0::3]
    out[3::4] = b"\xff" * (w * h)
    return rgb_b, bytes(out)


class V4L2StreamWorker:
    """Verified x86_64 V4L2 MMAP capture + direct Pillow/NumPy preview + optional MP4 recorder."""

    def __init__(self, dev_path, on_frame, on_error, input_idx=None):
        self.dev_path = dev_path
        self.input_idx = input_idx
        self.on_frame = on_frame
        self.on_error = on_error
        self.stop_evt = threading.Event()
        self.thread = None
        self.width = 640
        self.height = 480
        self.pixfmt = b"YU12"

        self._rec_lock = threading.Lock()
        self._rec_proc = None
        self._rec_queue = None
        self._rec_thread = None
        self._rec_path = None

    def start(self):
        self.stop_evt.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_evt.set()
        self.stop_recording()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.5)

    def start_recording(self, out_path):
        with self._rec_lock:
            if self._rec_proc is not None:
                return False
            self._rec_path = out_path
            encoders = [
                ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
                ["-c:v", "mpeg4", "-q:v", "4", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
            ]
            proc = None
            for enc in encoders:
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", f"{self.width}x{self.height}", "-r", "12",
                    "-i", "pipe:0",
                    *enc,
                    out_path,
                ]
                try:
                    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    time.sleep(0.08)
                    if p.poll() is None:
                        proc = p
                        break
                except Exception:
                    pass
            if proc is None:
                self._rec_path = None
                return False
            self._rec_proc = proc
            self._rec_queue = queue.Queue(maxsize=24)
            self._rec_thread = threading.Thread(target=self._rec_writer, daemon=True)
            self._rec_thread.start()
            return True

    def _rec_writer(self):
        q = self._rec_queue
        proc = self._rec_proc
        while True:
            item = q.get()
            if item is None:
                break
            try:
                proc.stdin.write(item)
            except Exception:
                break
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=5.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def stop_recording(self):
        with self._rec_lock:
            if self._rec_proc is None:
                return None
            out_path = self._rec_path
            q = self._rec_queue
            t = self._rec_thread
            self._rec_proc = None
            self._rec_queue = None
            self._rec_thread = None
            self._rec_path = None
        if q is not None:
            try:
                q.put(None, timeout=0.5)
            except Exception:
                pass
        if t is not None and t.is_alive():
            t.join(timeout=5.0)
        return out_path

    def _run(self):
        fd = -1
        bufs = []
        try:
            fd = os.open(self.dev_path, os.O_RDWR)

            if self.input_idx is not None:
                try:
                    fcntl.ioctl(fd, VIDIOC_S_INPUT, bytearray(struct.pack("<I", self.input_idx)))
                except OSError:
                    pass

            chosen = None
            for pf_try in (b"YU12", b"YUYV", b"MJPG"):
                fmt = bytearray(208)
                struct.pack_into("<I", fmt, 0, 1)  # V4L2_BUF_TYPE_VIDEO_CAPTURE
                struct.pack_into("<II4s", fmt, 8, 640, 480, pf_try)  # Exact x86_64 offset 8!
                try:
                    fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)
                    w, h, pf, fld, bpl, sizeimg = struct.unpack_from("<II4sIII", fmt, 8)
                    if w > 0 and h > 0:
                        chosen = (w, h, pf, bpl, sizeimg)
                        break
                except OSError:
                    continue
            if chosen is None:
                raise RuntimeError("Could not negotiate V4L2 format (YU12/YUYV/MJPG)")

            self.width, self.height, self.pixfmt, bpl, sizeimg = chosen

            req = bytearray(20)
            struct.pack_into("<III", req, 0, 4, 1, 1)  # count=4, CAPTURE, MMAP
            fcntl.ioctl(fd, VIDIOC_REQBUFS, req)
            cnt = struct.unpack_from("<I", req, 0)[0]
            if cnt < 2:
                raise RuntimeError("Insufficient V4L2 MMAP buffers")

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

            frame_idx = 0
            last_emit = 0.0
            while not self.stop_evt.is_set():
                r, _, _ = select.select([fd], [], [], 0.5)
                if not r:
                    continue
                b = bytearray(88)
                struct.pack_into("<I", b, 4, 1)   # type=CAPTURE
                struct.pack_into("<I", b, 60, 1)  # memory=MMAP
                try:
                    fcntl.ioctl(fd, VIDIOC_DQBUF, b)
                except OSError:
                    continue
                idx = struct.unpack_from("<I", b, 0)[0]
                used = struct.unpack_from("<I", b, 8)[0]

                if self.pixfmt == b"YU12":
                    raw = bytes(bufs[idx][0][: self.width * self.height * 3 // 2])
                elif self.pixfmt == b"YUYV":
                    raw = bytes(bufs[idx][0][: self.width * self.height * 2])
                else:
                    raw = bytes(bufs[idx][0][:used])

                fcntl.ioctl(fd, VIDIOC_QBUF, b)
                frame_idx += 1
                if frame_idx <= 3:
                    continue

                now = time.monotonic()
                if now - last_emit < 0.080:
                    continue
                last_emit = now

                rgb_b, bgr0_b = convert_frame_to_rgb_and_bgr0(raw, self.pixfmt, self.width, self.height)
                if rgb_b is not None and bgr0_b is not None:
                    with self._rec_lock:
                        if self._rec_queue is not None:
                            try:
                                self._rec_queue.put_nowait(rgb_b)
                            except queue.Full:
                                pass
                    self.on_frame(rgb_b, bgr0_b, self.width, self.height)

        except Exception as exc:
            if not self.stop_evt.is_set():
                self.on_error(str(exc))
        finally:
            if fd >= 0:
                try:
                    fcntl.ioctl(fd, VIDIOC_STREAMOFF, struct.pack("<I", 1))
                except OSError:
                    pass
                for mm, _ in bufs:
                    try:
                        mm.close()
                    except Exception:
                        pass
                try:
                    os.close(fd)
                except OSError:
                    pass


def draw_rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class CameraApp(Gtk.Window):
    def __init__(self):
        super().__init__(title=tr("cam_title"))
        self.set_default_size(960, 640)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("camera-photo")

        self.pictures_dir = os.path.expanduser("~/Pictures")
        os.makedirs(self.pictures_dir, exist_ok=True)

        self.cameras = discover_cameras()
        self.cam_idx = 0
        self.worker = None

        self.latest_rgb = None
        self.latest_surface = None
        self.latest_size = (640, 480)
        self.gallery_thumb = None
        self.latest_photo_path = None

        self.recording = False
        self.rec_start_ts = 0.0
        self.flash_until = 0.0
        self.toast_msg = ""
        self.toast_until = 0.0
        self.error_msg = ""

        self.btn_gallery = (0, 0, 0, 0)
        self.btn_shutter = (0, 0, 0, 0)
        self.btn_record = (0, 0, 0, 0)
        self.btn_switch = (0, 0, 0, 0)

        self.canvas = Gtk.DrawingArea()
        self.canvas.set_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.canvas.connect("draw", self.on_draw)
        self.canvas.connect("button-press-event", self.on_click)
        self.add(self.canvas)

        self.connect("destroy", self.on_destroy)
        self.connect("key-press-event", self.on_key)

        self._refresh_gallery_thumb()
        self.show_all()

        if self.cameras:
            self._start_camera(0)
        else:
            self.error_msg = tr("cam_no_device")

        GLib.timeout_add(66, self._ui_tick)

    def _show_toast(self, text, dur=2.6):
        self.toast_msg = text
        self.toast_until = time.monotonic() + dur
        self.canvas.queue_draw()

    def _refresh_gallery_thumb(self):
        files = []
        for ext in ("*.jpg", "*.jpeg", "*.png"):
            files.extend(glob.glob(os.path.join(self.pictures_dir, ext)))
        if not files:
            self.latest_photo_path = None
            self.gallery_thumb = None
            return
        files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        self.latest_photo_path = files[0]
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(self.latest_photo_path, 68, 68, True)
            self.gallery_thumb = pb
        except Exception:
            self.gallery_thumb = None

    def _start_camera(self, idx):
        self._stop_camera()
        self.cam_idx = idx % len(self.cameras)
        cam = self.cameras[self.cam_idx]
        self.error_msg = ""
        self.latest_rgb = None
        self.latest_surface = None
        self.worker = V4L2StreamWorker(
            cam["path"],
            on_frame=self._on_worker_frame,
            on_error=self._on_worker_error,
            input_idx=cam.get("input_idx"),
        )
        self.worker.start()
        self._show_toast(f"{cam['label']}", 2.2)

    def _stop_camera(self):
        if self.recording:
            self._toggle_record()
        if self.worker is not None:
            self.worker.stop()
            self.worker = None

    def _on_worker_frame(self, rgb_bytes, bgr0_bytes, w, h):
        def _apply():
            try:
                buf = bytearray(bgr0_bytes)
                surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_RGB24, w, h, w * 4)
                self._latest_buf = buf
                self.latest_rgb = rgb_bytes
                self.latest_surface = surf
                self.latest_size = (w, h)
                self.error_msg = ""
                self.canvas.queue_draw()
            except Exception as exc:
                self.error_msg = tr("cam_error", err=str(exc))
                print(f"[camera-app] frame render error: {exc}", file=sys.stderr, flush=True)
                self.canvas.queue_draw()
            return False
        GLib.idle_add(_apply)

    def _on_worker_error(self, msg):
        def _apply():
            self.error_msg = tr("cam_error", err=msg)
            self.canvas.queue_draw()
            return False
        GLib.idle_add(_apply)

    def _take_photo(self):
        if self.latest_rgb is None:
            self._show_toast(tr("cam_wait_preview"), 2.0)
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(self.pictures_dir, f"antiX-Touch_{ts}.jpg")
        w, h = self.latest_size
        rgb = self.latest_rgb
        try:
            if Image is not None:
                Image.frombytes("RGB", (w, h), rgb).save(out_path, quality=92)
            else:
                res = subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", f"{w}x{h}", "-i", "pipe:0",
                        "-frames:v", "1", "-q:v", "2",
                        out_path,
                    ],
                    input=rgb, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=4.0
                )
                if res.returncode != 0 or not os.path.exists(out_path):
                    raise RuntimeError(res.stderr.decode("utf-8", "ignore").strip() or "save failed")
            self.flash_until = time.monotonic() + 0.22
            self._refresh_gallery_thumb()
            self._show_toast(tr("cam_photo_saved", name=os.path.basename(out_path)), 2.5)
            if os.path.exists("/usr/local/bin/edison-volume.sh"):
                subprocess.Popen(["/usr/local/bin/edison-volume.sh", "pop"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as exc:
            self._show_toast(tr("cam_error", err=str(exc)), 3.0)

    def _toggle_record(self):
        if self.worker is None:
            return
        if not self.recording:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join(self.pictures_dir, f"antiX-Touch_{ts}.mp4")
            if self.worker.start_recording(out_path):
                self.recording = True
                self.rec_start_ts = time.monotonic()
                self._show_toast(tr("cam_rec_started"), 1.8)
            else:
                self._show_toast(tr("cam_rec_failed"), 3.0)
        else:
            out_path = self.worker.stop_recording()
            self.recording = False
            if out_path and os.path.exists(out_path):
                self._show_toast(tr("cam_video_saved", name=os.path.basename(out_path)), 3.0)
            else:
                self._show_toast(tr("cam_rec_stopped"), 2.0)

    def _switch_camera(self):
        fresh = discover_cameras()
        if fresh:
            self.cameras = fresh
        if len(self.cameras) <= 1:
            self._show_toast(tr("cam_only_one"), 3.0)
            return
        self._start_camera((self.cam_idx + 1) % len(self.cameras))

    def _open_gallery(self):
        if self.latest_photo_path and os.path.exists(self.latest_photo_path):
            for viewer in (
                ["feh", "--scale-down", "--auto-zoom", "--borderless", "--start-at", self.latest_photo_path, self.pictures_dir],
                ["gpicview", self.latest_photo_path],
                ["xdg-open", self.latest_photo_path],
            ):
                if subprocess.run(["which", viewer[0]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                    subprocess.Popen(viewer, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
        subprocess.Popen(["zzzfm", self.pictures_dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _ui_tick(self):
        now = time.monotonic()
        if self.recording or now < self.flash_until or now < self.toast_until:
            self.canvas.queue_draw()
        return True

    def on_key(self, _w, ev):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return):
            self._take_photo()
        elif ev.keyval in (Gdk.KEY_r, Gdk.KEY_R):
            self._toggle_record()
        elif ev.keyval in (Gdk.KEY_s, Gdk.KEY_S):
            self._switch_camera()
        elif ev.keyval == Gdk.KEY_Escape:
            self.close()
        return False

    def on_click(self, _w, ev):
        if ev.button != 1:
            return False
        x, y = ev.x, ev.y

        def hit(box):
            bx, by, bw, bh = box
            return bx <= x <= bx + bw and by <= y <= by + bh

        if hit(self.btn_shutter):
            self._take_photo()
        elif hit(self.btn_record):
            self._toggle_record()
        elif hit(self.btn_switch):
            self._switch_camera()
        elif hit(self.btn_gallery):
            self._open_gallery()
        return True

    def on_draw(self, widget, cr):
        alloc = widget.get_allocation()
        W, H = alloc.width, alloc.height
        now = time.monotonic()

        cr.set_source_rgb(0.04, 0.06, 0.11)
        cr.paint()

        bar_h = 104
        vp_h = max(120, H - bar_h)

        if self.latest_surface is not None:
            pw, ph = self.latest_size
            scale = min((W - 16) / pw, (vp_h - 16) / ph)
            dw, dh = pw * scale, ph * scale
            dx, dy = (W - dw) / 2.0, (vp_h - dh) / 2.0

            cr.save()
            draw_rounded_rect(cr, dx, dy, dw, dh, 14)
            cr.clip()
            cr.translate(dx, dy)
            cr.scale(scale, scale)
            cr.set_source_surface(self.latest_surface, 0, 0)
            cr.paint()
            cr.restore()

            draw_rounded_rect(cr, dx, dy, dw, dh, 14)
            cr.set_line_width(1.6)
            cr.set_source_rgba(0.22, 0.74, 0.97, 0.35)
            cr.stroke()
        else:
            msg = self.error_msg if self.error_msg else tr("cam_starting")
            cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(18)
            ext = cr.text_extents(msg)
            cr.set_source_rgba(0.78, 0.85, 0.94, 0.92)
            cr.move_to((W - ext.width) / 2 - ext.x_bearing, vp_h / 2)
            cr.show_text(msg)

        if self.cameras:
            cam = self.cameras[self.cam_idx]
            pill_txt = f"{cam['label']}  •  {self.latest_size[0]}×{self.latest_size[1]}"
            cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(13)
            ext = cr.text_extents(pill_txt)
            pw_pill = ext.width + 28
            draw_rounded_rect(cr, 18, 16, pw_pill, 34, 17)
            cr.set_source_rgba(0.06, 0.09, 0.16, 0.80)
            cr.fill_preserve()
            cr.set_line_width(1.2)
            cr.set_source_rgba(0.22, 0.74, 0.97, 0.55)
            cr.stroke()
            cr.set_source_rgba(0.95, 0.97, 1.0, 0.96)
            cr.move_to(32, 38)
            cr.show_text(pill_txt)

        if self.recording:
            elapsed = int(now - self.rec_start_ts)
            rec_txt = f"REC  {elapsed // 60:02d}:{elapsed % 60:02d}"
            cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(14)
            ext = cr.text_extents(rec_txt)
            rw = ext.width + 44
            rx = W - rw - 18
            draw_rounded_rect(cr, rx, 16, rw, 34, 17)
            cr.set_source_rgba(0.45, 0.06, 0.08, 0.88)
            cr.fill_preserve()
            cr.set_line_width(1.4)
            cr.set_source_rgba(0.97, 0.32, 0.32, 0.9)
            cr.stroke()
            pulse = 0.45 + 0.55 * abs(math.sin(now * 4.5))
            cr.arc(rx + 18, 33, 5.5, 0, 2 * math.pi)
            cr.set_source_rgba(1.0, 0.25, 0.25, pulse)
            cr.fill()
            cr.set_source_rgba(1.0, 0.96, 0.96, 0.98)
            cr.move_to(rx + 30, 38)
            cr.show_text(rec_txt)

        if now < self.flash_until:
            fa = (self.flash_until - now) / 0.22
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.72 * fa)
            cr.rectangle(0, 0, W, vp_h)
            cr.fill()

        if now < self.toast_until and self.toast_msg:
            alpha = min(1.0, (self.toast_until - now) / 0.35)
            cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(13.5)
            ext = cr.text_extents(self.toast_msg)
            tw = min(W - 40, ext.width + 36)
            tx = (W - tw) / 2.0
            ty = vp_h - 48
            draw_rounded_rect(cr, tx, ty, tw, 36, 18)
            cr.set_source_rgba(0.06, 0.10, 0.18, 0.90 * alpha)
            cr.fill_preserve()
            cr.set_line_width(1.4)
            cr.set_source_rgba(0.22, 0.74, 0.97, 0.80 * alpha)
            cr.stroke()
            cr.set_source_rgba(0.95, 0.98, 1.0, alpha)
            cr.move_to(tx + (tw - ext.width) / 2 - ext.x_bearing, ty + 23)
            cr.show_text(self.toast_msg)

        cr.set_source_rgb(0.06, 0.09, 0.165)
        cr.rectangle(0, vp_h, W, bar_h)
        cr.fill()
        cr.set_source_rgba(0.22, 0.74, 0.97, 0.25)
        cr.rectangle(0, vp_h, W, 1.5)
        cr.fill()

        cy = vp_h + bar_h / 2.0 - 4
        cx = W / 2.0
        span = min(155, max(82, W * 0.20))

        # 1. Gallery thumbnail shortcut
        gx = cx - span * 1.45
        gs = 58
        self.btn_gallery = (gx - gs / 2, cy - gs / 2, gs, gs)
        draw_rounded_rect(cr, gx - gs / 2, cy - gs / 2, gs, gs, 12)
        cr.set_source_rgb(0.12, 0.17, 0.27)
        cr.fill_preserve()
        if self.gallery_thumb is not None:
            cr.save()
            draw_rounded_rect(cr, gx - gs / 2 + 2, cy - gs / 2 + 2, gs - 4, gs - 4, 10)
            cr.clip()
            tw = self.gallery_thumb.get_width()
            th = self.gallery_thumb.get_height()
            sc = max((gs - 4) / tw, (gs - 4) / th)
            cr.translate(gx - (tw * sc) / 2, cy - (th * sc) / 2)
            cr.scale(sc, sc)
            Gdk.cairo_set_source_pixbuf(cr, self.gallery_thumb, 0, 0)
            cr.paint()
            cr.restore()
        else:
            cr.set_source_rgba(0.65, 0.75, 0.88, 0.85)
            cr.set_line_width(2.0)
            cr.rectangle(gx - 14, cy - 11, 28, 22)
            cr.stroke()
            cr.arc(gx - 5, cy - 4, 3, 0, 2 * math.pi)
            cr.fill()
            cr.move_to(gx - 12, cy + 9)
            cr.line_to(gx - 2, cy)
            cr.line_to(gx + 5, cy + 6)
            cr.line_to(gx + 9, cy + 2)
            cr.line_to(gx + 13, cy + 9)
            cr.stroke()
        draw_rounded_rect(cr, gx - gs / 2, cy - gs / 2, gs, gs, 12)
        cr.set_line_width(2.0)
        cr.set_source_rgba(0.88, 0.94, 1.0, 0.75)
        cr.stroke()

        # 2. Photo shutter button
        sx = cx - span * 0.42
        sr = 34
        self.btn_shutter = (sx - sr, cy - sr, sr * 2, sr * 2)
        cr.arc(sx, cy, sr, 0, 2 * math.pi)
        cr.set_line_width(3.6)
        cr.set_source_rgba(0.95, 0.97, 1.0, 0.95)
        cr.stroke()
        cr.arc(sx, cy, sr - 7, 0, 2 * math.pi)
        cr.set_source_rgba(0.97, 0.98, 1.0, 0.98)
        cr.fill()

        # 3. Video record button
        vx = cx + span * 0.48
        vr = 30
        self.btn_record = (vx - vr, cy - vr, vr * 2, vr * 2)
        cr.arc(vx, cy, vr, 0, 2 * math.pi)
        cr.set_line_width(3.2)
        cr.set_source_rgba(0.95, 0.97, 1.0, 0.85)
        cr.stroke()
        if self.recording:
            draw_rounded_rect(cr, vx - 12, cy - 12, 24, 24, 5)
            cr.set_source_rgb(0.95, 0.24, 0.24)
            cr.fill()
        else:
            cr.arc(vx, cy, vr - 8, 0, 2 * math.pi)
            cr.set_source_rgb(0.92, 0.22, 0.24)
            cr.fill()

        # 4. Switch camera button
        kx = cx + span * 1.45
        kr = 28
        self.btn_switch = (kx - kr, cy - kr, kr * 2, kr * 2)
        cr.arc(kx, cy, kr, 0, 2 * math.pi)
        cr.set_source_rgba(0.14, 0.20, 0.32, 0.95)
        cr.fill_preserve()
        cr.set_line_width(2.0)
        cr.set_source_rgba(0.22, 0.74, 0.97, 0.80)
        cr.stroke()
        cr.set_line_width(2.5)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(0.95, 0.97, 1.0, 0.95)
        for base in (0.0, math.pi):
            a0, a1 = base + 0.35, base + math.pi - 0.55
            cr.arc(kx, cy, 13.0, a0, a1)
            cr.stroke()
            ex = kx + 13.0 * math.cos(a1)
            ey = cy + 13.0 * math.sin(a1)
            tx, ty = -math.sin(a1), math.cos(a1)
            nx, ny = math.cos(a1), math.sin(a1)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 5 + nx * 3.5, ey - ty * 5 + ny * 3.5)
            cr.move_to(ex, ey)
            cr.line_to(ex - tx * 5 - nx * 3.5, ey - ty * 5 - ny * 3.5)
            cr.stroke()

        cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)
        cr.set_source_rgba(0.75, 0.82, 0.92, 0.92)
        for bx_c, lbl in (
            (gx, tr("cam_btn_gallery")),
            (sx, tr("cam_btn_photo")),
            (vx, tr("cam_btn_stop") if self.recording else tr("cam_btn_video")),
            (kx, tr("cam_btn_switch")),
        ):
            ext = cr.text_extents(lbl)
            cr.move_to(bx_c - ext.width / 2 - ext.x_bearing, vp_h + bar_h - 8)
            cr.show_text(lbl)

        return False

    def on_destroy(self, _w):
        self._stop_camera()
        Gtk.main_quit()


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    CameraApp()
    Gtk.main()


if __name__ == "__main__":
    main()
