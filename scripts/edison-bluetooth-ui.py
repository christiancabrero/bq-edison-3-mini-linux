#!/usr/bin/env python3
"""
antiX Touch Bluetooth Manager (GTK3 + BlueZ bluetoothctl)
- Lightweight touch-friendly UI matching EdisonTouch dark slate theme
- Works out of the box without blueman or extra apt packages
- Toggle Bluetooth power, scan nearby devices, pair/trust/connect/disconnect/remove
- Full 5-language i18n (en, es, fr, zh, ja via edison_i18n)
"""
import os
import re
import signal
import subprocess
import sys
import threading

sys.path.insert(0, "/usr/local/lib/edison-i18n")
try:
    from edison_i18n import tr
except Exception:
    def tr(k, **kw):
        return k.format(**kw) if kw else k

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CSS = b"""
window { background-color: #0f172a; color: #f1f5f9; }
label { color: #f1f5f9; }
.title-lbl { font-size: 17px; font-weight: bold; color: #f8fafc; }
.status-lbl { font-size: 13px; color: #38bdf8; }
button {
  background-image: none;
  background-color: #1e293b;
  color: #f8fafc;
  border: 1px solid #334155;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: bold;
}
button:hover, button:active { background-color: #2563eb; border-color: #38bdf8; }
button.primary { background-color: #2563eb; border-color: #38bdf8; }
button.danger { background-color: #7f1d1d; border-color: #ef4444; }
treeview {
  background-color: #131c31;
  color: #f1f5f9;
  font-size: 14px;
}
treeview:selected { background-color: #2563eb; color: #ffffff; }
"""


def run_bt(*args, timeout=6):
    try:
        p = subprocess.run(
            ["bluetoothctl", *args],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout
        )
        return p.returncode, p.stdout
    except Exception as exc:
        return 1, str(exc)


def parse_bt_state():
    rc, out = run_bt("show", timeout=3)
    has_ctrl = "Controller " in out
    powered = "Powered: yes" in out
    return has_ctrl, powered


def list_bt_devices():
    """Return list of dicts: {mac, name, paired, connected}."""
    rc, out = run_bt("devices", timeout=4)
    devs = []
    seen = set()
    for line in out.splitlines():
        m = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line.strip())
        if not m:
            continue
        mac, name = m.group(1).upper(), m.group(2).strip()
        if mac in seen:
            continue
        seen.add(mac)
        _, info = run_bt("info", mac, timeout=2)
        paired = "Paired: yes" in info
        connected = "Connected: yes" in info
        devs.append({"mac": mac, "name": name or mac, "paired": paired, "connected": connected})
    devs.sort(key=lambda d: (not d["connected"], not d["paired"], d["name"].lower()))
    return devs


class BluetoothManager(Gtk.Window):
    def __init__(self):
        super().__init__(title=tr("bt_title"))
        self.set_default_size(620, 460)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(14)
        self.set_icon_name("bluetooth")

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.scanning = False
        self.busy = False

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(vbox)

        # Header row
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_lbl = Gtk.Label(label=tr("bt_title"))
        title_lbl.get_style_context().add_class("title-lbl")
        title_lbl.set_xalign(0)
        hdr.pack_start(title_lbl, True, True, 0)

        self.btn_power = Gtk.Button(label=tr("bt_power_on"))
        self.btn_power.connect("clicked", self.on_toggle_power)
        hdr.pack_end(self.btn_power, False, False, 0)

        self.btn_scan = Gtk.Button(label=tr("bt_scan"))
        self.btn_scan.get_style_context().add_class("primary")
        self.btn_scan.connect("clicked", self.on_scan)
        hdr.pack_end(self.btn_scan, False, False, 0)
        vbox.pack_start(hdr, False, False, 0)

        self.status_lbl = Gtk.Label(label=tr("bt_loading"))
        self.status_lbl.get_style_context().add_class("status-lbl")
        self.status_lbl.set_xalign(0)
        vbox.pack_start(self.status_lbl, False, False, 0)

        # Device list: (mac, name, status_text)
        self.store = Gtk.ListStore(str, str, str)
        self.tree = Gtk.TreeView(model=self.store)
        self.tree.set_headers_visible(True)
        for col_idx, col_title, expand in (
            (1, tr("bt_col_device"), True),
            (0, "MAC", False),
            (2, tr("bt_col_status"), False),
        ):
            r = Gtk.CellRendererText()
            r.set_padding(8, 10)
            col = Gtk.TreeViewColumn(col_title, r, text=col_idx)
            col.set_expand(expand)
            self.tree.append_column(col)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.tree)
        vbox.pack_start(scroll, True, True, 0)

        # Action button row
        act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_conn = Gtk.Button(label=tr("bt_connect"))
        self.btn_conn.get_style_context().add_class("primary")
        self.btn_conn.connect("clicked", self.on_connect)
        act.pack_start(self.btn_conn, True, True, 0)

        self.btn_disc = Gtk.Button(label=tr("bt_disconnect"))
        self.btn_disc.connect("clicked", self.on_disconnect)
        act.pack_start(self.btn_disc, True, True, 0)

        self.btn_rm = Gtk.Button(label=tr("bt_remove"))
        self.btn_rm.get_style_context().add_class("danger")
        self.btn_rm.connect("clicked", self.on_remove)
        act.pack_start(self.btn_rm, True, True, 0)

        btn_close = Gtk.Button(label=tr("bt_close"))
        btn_close.connect("clicked", lambda _b: self.close())
        act.pack_end(btn_close, False, False, 0)
        vbox.pack_start(act, False, False, 0)

        self.connect("destroy", Gtk.main_quit)
        self.show_all()
        self.refresh_async()

    def _selected_mac(self):
        sel = self.tree.get_selection()
        model, it = sel.get_selected()
        return (model[it][0], model[it][1]) if it else (None, None)

    def _set_status(self, txt):
        GLib.idle_add(lambda: (self.status_lbl.set_text(txt), False)[1])

    def refresh_async(self, status_after=None):
        def _job():
            has_ctrl, powered = parse_bt_state()
            devs = list_bt_devices() if has_ctrl else []

            def _apply():
                self.store.clear()
                for d in devs:
                    if d["connected"]:
                        st = tr("bt_st_connected")
                    elif d["paired"]:
                        st = tr("bt_st_paired")
                    else:
                        st = tr("bt_st_available")
                    self.store.append([d["mac"], d["name"], st])
                if not has_ctrl:
                    self.btn_power.set_label(tr("bt_no_adapter"))
                    self.btn_power.set_sensitive(False)
                    self.btn_scan.set_sensitive(False)
                    self.status_lbl.set_text(tr("bt_no_adapter"))
                else:
                    self.btn_power.set_sensitive(True)
                    self.btn_scan.set_sensitive(powered and not self.scanning)
                    self.btn_power.set_label(tr("bt_power_off") if powered else tr("bt_power_on"))
                    if status_after:
                        self.status_lbl.set_text(status_after)
                    else:
                        self.status_lbl.set_text(
                            tr("bt_ready", count=len(devs)) if powered else tr("bt_is_off")
                        )
                return False

            GLib.idle_add(_apply)

        threading.Thread(target=_job, daemon=True).start()

    def on_toggle_power(self, _b):
        def _job():
            _, powered = parse_bt_state()
            run_bt("power", "off" if powered else "on", timeout=4)
            self.refresh_async()

        threading.Thread(target=_job, daemon=True).start()

    def on_scan(self, _b):
        if self.scanning:
            return
        self.scanning = True
        self.btn_scan.set_sensitive(False)
        self._set_status(tr("bt_scanning"))

        def _job():
            run_bt("power", "on", timeout=3)
            run_bt("--timeout", "8", "scan", "on", timeout=11)
            self.scanning = False
            self.refresh_async(tr("bt_scan_done"))

        threading.Thread(target=_job, daemon=True).start()

    def on_connect(self, _b):
        mac, name = self._selected_mac()
        if not mac or self.busy:
            return
        self.busy = True
        self._set_status(tr("bt_connecting", name=name))

        def _job():
            try:
                run_bt("power", "on", timeout=3)
                run_bt("agent", "on", timeout=3)
                run_bt("default-agent", timeout=3)
                run_bt("trust", mac, timeout=4)
                run_bt("pair", mac, timeout=14)
                rc, out = run_bt("connect", mac, timeout=14)
                ok = rc == 0 or "Connection successful" in out
                msg = tr("bt_connected_ok", name=name) if ok else tr("bt_connect_fail", name=name)
            finally:
                self.busy = False
            self.refresh_async(msg)

        threading.Thread(target=_job, daemon=True).start()

    def on_disconnect(self, _b):
        mac, name = self._selected_mac()
        if not mac or self.busy:
            return
        self.busy = True
        self._set_status(tr("bt_disconnecting", name=name))

        def _job():
            try:
                run_bt("disconnect", mac, timeout=6)
            finally:
                self.busy = False
            self.refresh_async()

        threading.Thread(target=_job, daemon=True).start()

    def on_remove(self, _b):
        mac, name = self._selected_mac()
        if not mac or self.busy:
            return
        self.busy = True

        def _job():
            try:
                run_bt("remove", mac, timeout=6)
            finally:
                self.busy = False
            self.refresh_async()

        threading.Thread(target=_job, daemon=True).start()


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    BluetoothManager()
    Gtk.main()


if __name__ == "__main__":
    main()
