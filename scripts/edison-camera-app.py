#!/usr/bin/env python3
"""
antiX Touch Camera App (GTK3 + Cairo + V4L2 MMAP + non-blocking ffmpeg pipe)
- Deadlock-free live preview (dedicated stdout reader thread + zero-copy Cairo RGB24/BGR0)
- Works with Intel AtomISP OV2680 (padded YU12) & USB UVC cameras (YUYV / MJPG)
- Instant photo capture to ~/Pictures/ (ffmpeg/GdkPixbuf.new_from_bytes) + gallery thumbnail
- Live MP4 video recording with pulsing REC timer
- Multi-camera switcher (Front / Rear / USB OTG)
- 5-language i18n support (en, es, fr, zh, ja via edison_i18n)
"""
import ctypes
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

# --- V4L2 ioctl definitions (x86_64 Linux) ---
VIDIOC_QUERYCAP  = 0x80685600
VIDIOC_S_FMT     = 0xC0D05605
VIDIOC_REQBUFS   = 0xC0145608
VIDIOC_QUERYBUF  = 0xC0585609
VIDIOC_QBUF      = 0xC058560F
VIDIOC_DQBUF     = 0xC0585611
VIDIOC_STREAMON  = 0x40045612
VIDIOC_STREAMOFF = 0x40045613
VIDIOC_S_INPUT   = 0xC0045627

V4L2_BUF_TYPE_VIDEO_CAPTURE = 1
V4L2_MEMORY_MMAP            = 1
V4L2_CAP_VIDEO_CAPTURE      = 0x00000001
V4L2_CAP_STREAMING          = 0x04000000
V4L2_CAP_DEVICE_CAPS        = 0x80000000


def fourcc(s):
    return ord(s[0]) | (ord(s[1]) << 8) | (ord(s[2]) << 16) | (ord(s[3]) << 24)


FMT_YU12 = fourcc("YU12")
FMT_NV12 = fourcc("NV12")
FMT_YUYV = fourcc("YUYV")
FMT_MJPG = fourcc("MJPG")


class v4l2_capability(ctypes.Structure):
    _fields_ = [
        ("driver", ctypes.c_char * 16),
        ("card", ctypes.c_char * 32),
        ("bus_info", ctypes.c_char * 32),
        ("version", ctypes.c_uint32),
        ("capabilities", ctypes.c_uint32),
        ("device_caps", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 3),
    ]


class v4l2_pix_format(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("pixelformat", ctypes.c_uint32),
        ("field", ctypes.c_uint32),
        ("bytesperline", ctypes.c_uint32),
        ("sizeimage", ctypes.c_uint32),
        ("colorspace", ctypes.c_uint32),
        ("priv", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("ycbcr_enc", ctypes.c_uint32),
        ("quantization", ctypes.c_uint32),
        ("xfer_func", ctypes.c_uint32),
    ]


class _fmt_union(ctypes.Union):
    _fields_ = [("pix", v4l2_pix_format), ("raw_data", ctypes.c_ubyte * 200)]


class v4l2_format(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("fmt", _fmt_union)]


class v4l2_requestbuffers(ctypes.Structure):
    _fields_ = [
        ("count", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("memory", ctypes.c_uint32),
        ("capabilities", ctypes.c_uint32),
        ("flags", ctypes.c_uint8),
        ("reserved", ctypes.c_uint8 * 3),
    ]


class timeval(ctypes.Structure):
    _fields_ = [("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_long)]


class v4l2_timecode(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("frames", ctypes.c_uint8),
        ("seconds", ctypes.c_uint8),
        ("minutes", ctypes.c_uint8),
        ("hours", ctypes.c_uint8),
        ("userbits", ctypes.c_uint8 * 4),
    ]


class _buf_m(ctypes.Union):
    _fields_ = [("offset", ctypes.c_uint32), ("userptr", ctypes.c_ulong), ("fd", ctypes.c_int32)]


class v4l2_buffer(ctypes.Structure):
    _fields_ = [
        ("index", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("bytesused", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("field", ctypes.c_uint32),
        ("timestamp", timeval),
        ("timecode", v4l2_timecode),
        ("sequence", ctypes.c_uint32),
        ("memory", ctypes.c_uint32),
        ("m", _buf_m),
        ("length", ctypes.c_uint32),
        ("reserved2", ctypes.c_uint32),
        ("request_fd", ctypes.c_int32),
    ]


def discover_cameras():
    """Return list of dicts: {path, driver, card, label} for usable capture nodes."""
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
            cap = v4l2_capability()
            fcntl.ioctl(fd, VIDIOC_QUERYCAP, cap)
            caps = cap.device_caps if (cap.capabilities & V4L2_CAP_DEVICE_CAPS) else cap.capabilities
            if not (caps & V4L2_CAP_VIDEO_CAPTURE) or not (caps & V4L2_CAP_STREAMING):
                continue
            driver = cap.driver.decode("utf-8", "ignore").strip()
            card = cap.card.decode("utf-8", "ignore").strip()
            if driver == "atomisp":
                if seen_atomisp:
                    continue
                seen_atomisp = True
                label = tr("cam_front_label")
            else:
                label = card or os.path.basename(path)
            cams.append({
                "path": path,
                "driver": driver,
                "card": card,
                "label": label,
            })
        except OSError:
            pass
        finally:
            os.close(fd)
    return cams


def read_exact(stream, n):
    """Read exactly n bytes from a binary stream, returning None on EOF."""
    buf = bytearray()
    while len(buf) < n:
        chunk = stream.read(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


class V4L2StreamWorker:
    """
    Deadlock-free V4L2 MMAP capture + decoupled ffmpeg BGRA/BGR0 converter + optional MP4 recorder.
    Writing raw V4L2 frames to ffmpeg.stdin and reading BGR0 frames from ffmpeg.stdout
    run on SEPARATE threads so pipe buffering can NEVER stall.
    """

    def __init__(self, dev_path, on_frame, on_error):
        self.dev_path = dev_path
        self.on_frame = on_frame
        self.on_error = on_error
        self.stop_evt = threading.Event()
        self.thread = None
        self.width = 640
        self.height = 480
        self.bytesperline = 640
        self.pixfmt = FMT_YU12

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
                    "-f", "rawvideo", "-pix_fmt", "bgr0",
                    "-s", f"{self.width}x{self.height}", "-r", "15",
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

    def _emit_bgr0(self, bgr0_bytes):
        with self._rec_lock:
            if self._rec_queue is not None:
                try:
                    self._rec_queue.put_nowait(bgr0_bytes)
                except queue.Full:
                    pass
        self.on_frame(bgr0_bytes, self.width, self.height)

    def _conv_reader(self, conv, frame_bytes):
        while not self.stop_evt.is_set():
            data = read_exact(conv.stdout, frame_bytes)
            if data is None:
                break
            self._emit_bgr0(data)

    def _extract_raw_frame(self, mm, bytesused):
        w, h, bpl = self.width, self.height, self.bytesperline
        mm.seek(0)
        if self.pixfmt == FMT_YU12:
            if bpl <= w:
                return mm.read(w * h * 3 // 2)
            # Strip stride padding per plane if driver padded bytesperline
            y_plane = b"".join(mm.read(bpl)[:w] for _ in range(h))
            uv_bpl = bpl // 2
            uv_w = w // 2
            u_plane = b"".join(mm.read(uv_bpl)[:uv_w] for _ in range(h // 2))
            v_plane = b"".join(mm.read(uv_bpl)[:uv_w] for _ in range(h // 2))
            return y_plane + u_plane + v_plane
        if self.pixfmt == FMT_NV12:
            if bpl <= w:
                return mm.read(w * h * 3 // 2)
            y_plane = b"".join(mm.read(bpl)[:w] for _ in range(h))
            uv_plane = b"".join(mm.read(bpl)[:w] for _ in range(h // 2))
            return y_plane + uv_plane
        if self.pixfmt == FMT_YUYV:
            row_bytes = w * 2
            if bpl <= row_bytes:
                return mm.read(row_bytes * h)
            return b"".join(mm.read(bpl)[:row_bytes] for _ in range(h))
        return mm.read(bytesused)

    def _run(self):
        fd = -1
        mmaps = []
        conv = None
        reader_t = None
        try:
            fd = os.open(self.dev_path, os.O_RDWR)
            # Select input 0 cleanly (required by AtomISP on some boots)
            try:
                inp = ctypes.c_int(0)
                fcntl.ioctl(fd, VIDIOC_S_INPUT, inp)
            except OSError:
                pass

            chosen = None
            for pf, pix_name in (
                (FMT_YU12, "yuv420p"),
                (FMT_NV12, "nv12"),
                (FMT_YUYV, "yuyv422"),
                (FMT_MJPG, "mjpeg"),
            ):
                fmt = v4l2_format()
                fmt.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
                fmt.fmt.pix.width = 640
                fmt.fmt.pix.height = 480
                fmt.fmt.pix.pixelformat = pf
                fmt.fmt.pix.field = 1
                try:
                    fcntl.ioctl(fd, VIDIOC_S_FMT, fmt)
                    if fmt.fmt.pix.pixelformat == pf and fmt.fmt.pix.width > 0 and fmt.fmt.pix.height > 0:
                        chosen = (pf, pix_name, fmt.fmt.pix.width, fmt.fmt.pix.height, fmt.fmt.pix.bytesperline)
                        break
                except OSError:
                    continue
            if chosen is None:
                raise RuntimeError("No supported pixel format (YU12/NV12/YUYV/MJPG)")

            self.pixfmt, pix_name, self.width, self.height, self.bytesperline = chosen
            bgr0_size = self.width * self.height * 4

            req = v4l2_requestbuffers()
            req.count = 4
            req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
            req.memory = V4L2_MEMORY_MMAP
            fcntl.ioctl(fd, VIDIOC_REQBUFS, req)
            if req.count < 2:
                raise RuntimeError("Insufficient V4L2 MMAP buffers")

            for i in range(req.count):
                b = v4l2_buffer()
                b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
                b.memory = V4L2_MEMORY_MMAP
                b.index = i
                fcntl.ioctl(fd, VIDIOC_QUERYBUF, b)
                mm = mmap.mmap(fd, b.length, mmap.PROT_READ | mmap.PROT_WRITE, mmap.MAP_SHARED, offset=b.m.offset)
                mmaps.append((mm, b.length))
                fcntl.ioctl(fd, VIDIOC_QBUF, b)

            btype = ctypes.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE)
            fcntl.ioctl(fd, VIDIOC_STREAMON, btype)

            # Low-latency decoupled ffmpeg converter -> BGR0 (native little-endian Cairo RGB24)
            if self.pixfmt in (FMT_YU12, FMT_NV12, FMT_YUYV):
                conv = subprocess.Popen(
                    [
                        "ffmpeg", "-loglevel", "error",
                        "-fflags", "nobuffer", "-flags", "low_delay",
                        "-probesize", "32", "-analyzeduration", "0",
                        "-f", "rawvideo", "-pix_fmt", pix_name,
                        "-s", f"{self.width}x{self.height}",
                        "-i", "pipe:0",
                        "-f", "rawvideo", "-pix_fmt", "bgr0",
                        "-flush_packets", "1",
                        "pipe:1",
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )
                reader_t = threading.Thread(target=self._conv_reader, args=(conv, bgr0_size), daemon=True)
                reader_t.start()

            frame_idx = 0
            last_emit = 0.0
            while not self.stop_evt.is_set():
                r, _, _ = select.select([fd], [], [], 0.5)
                if not r:
                    continue
                b = v4l2_buffer()
                b.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
                b.memory = V4L2_MEMORY_MMAP
                try:
                    fcntl.ioctl(fd, VIDIOC_DQBUF, b)
                except OSError:
                    continue

                mm, _ = mmaps[b.index]
                raw = self._extract_raw_frame(mm, b.bytesused)
                fcntl.ioctl(fd, VIDIOC_QBUF, b)

                frame_idx += 1
                # Discard first 3 AE/AWB warm-up frames
                if frame_idx <= 3:
                    continue

                now = time.monotonic()
                if now - last_emit < 0.064:
                    continue
                last_emit = now

                if conv is not None:
                    try:
                        conv.stdin.write(raw)
                        conv.stdin.flush()
                    except Exception:
                        break
                else:
                    p = subprocess.run(
                        [
                            "ffmpeg", "-loglevel", "error",
                            "-f", "mjpeg", "-i", "pipe:0",
                            "-f", "rawvideo", "-pix_fmt", "bgr0",
                            "-s", f"{self.width}x{self.height}", "pipe:1",
                        ],
                        input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1.5
                    )
                    if len(p.stdout) == bgr0_size:
                        self._emit_bgr0(p.stdout)

        except Exception as exc:
            if not self.stop_evt.is_set():
                self.on_error(str(exc))
        finally:
            if conv is not None:
                try:
                    conv.stdin.close()
                except Exception:
                    pass
                try:
                    conv.terminate()
                    conv.wait(timeout=1.0)
                except Exception:
                    try:
                        conv.kill()
                    except Exception:
                        pass
            if reader_t is not None and reader_t.is_alive():
                reader_t.join(timeout=1.0)
            if fd >= 0:
                try:
                    btype = ctypes.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE)
                    fcntl.ioctl(fd, VIDIOC_STREAMOFF, btype)
                except OSError:
                    pass
                for mm, _ in mmaps:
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

        self.latest_bgr0 = None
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
        self.latest_bgr0 = None
        self.latest_surface = None
        self.worker = V4L2StreamWorker(
            cam["path"],
            on_frame=self._on_worker_frame,
            on_error=self._on_worker_error,
        )
        self.worker.start()
        self._show_toast(f"{cam['label']} ({cam['path']})", 2.2)

    def _stop_camera(self):
        if self.recording:
            self._toggle_record()
        if self.worker is not None:
            self.worker.stop()
            self.worker = None

    def _on_worker_frame(self, bgr0_bytes, w, h):
        def _apply():
            try:
                buf = bytearray(bgr0_bytes)
                surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_RGB24, w, h, w * 4)
                surf._backing = buf  # Keep buffer alive while Cairo holds pointer
                self.latest_bgr0 = bgr0_bytes
                self.latest_surface = surf
                self.latest_size = (w, h)
                self.canvas.queue_draw()
            except Exception:
                pass
            return False
        GLib.idle_add(_apply)

    def _on_worker_error(self, msg):
        def _apply():
            self.error_msg = tr("cam_error", err=msg)
            self.canvas.queue_draw()
            return False
        GLib.idle_add(_apply)

    def _take_photo(self):
        if self.latest_bgr0 is None:
            self._show_toast(tr("cam_wait_preview"), 2.0)
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(self.pictures_dir, f"antiX-Touch_{ts}.jpg")
        w, h = self.latest_size
        raw = self.latest_bgr0
        try:
            res = subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "rawvideo", "-pix_fmt", "bgr0",
                    "-s", f"{w}x{h}", "-i", "pipe:0",
                    "-frames:v", "1", "-q:v", "2",
                    out_path,
                ],
                input=raw, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=4.0
            )
            if res.returncode != 0 or not os.path.exists(out_path):
                raise RuntimeError(res.stderr.decode("utf-8", "ignore").strip() or "ffmpeg save failed")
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
