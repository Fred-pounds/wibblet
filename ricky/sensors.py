"""What Ricky can sense about the desktop, on any desktop.

GNOME: the Wibblet GNOME Shell extension (exact, works on Wayland too).
Elsewhere (KDE, XFCE, Cinnamon, MATE, i3...): plain X11. The active window from _NET_ACTIVE_WINDOW,
its app class from WM_CLASS, and idle time from org.freedesktop.ScreenSaver or the X screensaver
extension. Like the extension, these never read window titles or contents.
"""
import ctypes
import ctypes.util
import os

import gi
try:
    gi.require_version("GdkX11", "3.0")
except ValueError:
    pass
from gi.repository import Gdk, Gio, GLib  # noqa: E402

WIDGET_CLASS = "Wibblet-widget"


def session():
    """'gnome', 'kde', 'xfce', ... and whether it's Wayland."""
    desk = (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()
    name = next((n for n in ("gnome", "kde", "xfce", "cinnamon", "mate", "lxqt", "budgie", "pantheon", "unity")
                 if n in desk), desk.split(":")[-1] or "unknown")
    if name == "unity" or "ubuntu" in desk and "gnome" in desk:
        name = "gnome"
    return name, os.environ.get("XDG_SESSION_TYPE") == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))


# ---------------------------------------------------------------- active window (X11)
class _ClassHint(ctypes.Structure):
    _fields_ = [("res_name", ctypes.c_void_p), ("res_class", ctypes.c_void_p)]  # raw: Xlib owns them


class _Xlib:
    """The few Xlib calls Ricky needs, through ctypes (no extra packages)."""

    def __init__(self):
        path = ctypes.util.find_library("X11")
        if not (path and os.environ.get("DISPLAY")):
            raise OSError("no X11")
        x = self.x = ctypes.cdll.LoadLibrary(path)
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = ctypes.c_ulong
        x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x.XInternAtom.restype = ctypes.c_ulong
        x.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x.XGetWindowProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
                                         ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
                                         ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
                                         ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                                         ctypes.POINTER(ctypes.c_void_p)]
        x.XFree.argtypes = [ctypes.c_void_p]
        x.XGetClassHint.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_ClassHint)]
        x.XSetErrorHandler.restype = ctypes.c_void_p
        # a window can vanish between two calls: ignore X errors instead of exiting
        self._handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda d, e: 0)
        x.XSetErrorHandler(self._handler)
        self.dpy = x.XOpenDisplay(None)
        if not self.dpy:
            raise OSError("can't open X display")
        self.root = x.XDefaultRootWindow(self.dpy)
        self.atoms = {}

    def atom(self, name):
        if name not in self.atoms:
            self.atoms[name] = self.x.XInternAtom(self.dpy, name.encode(), 0)
        return self.atoms[name]

    def longs(self, win, prop):
        """A 32-bit property as a list of ints (any type: WINDOW, ATOM, CARDINAL)."""
        t, fmt, n, after, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        if self.x.XGetWindowProperty(self.dpy, win, self.atom(prop), 0, 64, 0, 0, ctypes.byref(t), ctypes.byref(fmt),
                                     ctypes.byref(n), ctypes.byref(after), ctypes.byref(data)) != 0:
            return []
        try:
            if not data.value or fmt.value != 32:
                return []
            return list(ctypes.cast(data, ctypes.POINTER(ctypes.c_ulong))[:n.value])
        finally:
            if data.value:
                self.x.XFree(data)

    def wm_class(self, win):
        h = _ClassHint()
        if not self.x.XGetClassHint(self.dpy, win, ctypes.byref(h)):
            return ""
        out = ctypes.string_at(h.res_class).decode("utf-8", "replace") if h.res_class else ""
        for p in (h.res_name, h.res_class):
            if p:
                self.x.XFree(p)
        return out


class X11Focus:
    """The window in front, from the window manager's _NET_ACTIVE_WINDOW. Same shape as the
    GNOME extension's GetFocus: {id, x, y, w, h, fullscreen, minimized, app} or {} or {"skip": True}."""

    def __init__(self):
        self.ok = None
        try:
            self.xl = _Xlib()
        except OSError:
            self.xl = None

    def get(self):
        if not self.xl:
            self.ok = False
            return {}
        act = self.xl.longs(self.xl.root, "_NET_ACTIVE_WINDOW")
        if not act or not act[0]:
            # no EWMH window manager, nothing focused, or (on Wayland) a native Wayland app is in front
            self.ok = bool(self.ok)
            return {}
        self.ok = True
        xid = act[0]
        app = self.xl.wm_class(xid)
        if app == WIDGET_CLASS:
            return {"skip": True}
        try:
            from gi.repository import GdkX11
            win = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), xid)
            r = win.get_frame_extents()
        except Exception:
            return {}
        state = set(self.xl.longs(xid, "_NET_WM_STATE"))
        full = self.xl.atom("_NET_WM_STATE_FULLSCREEN") in state
        hidden = self.xl.atom("_NET_WM_STATE_HIDDEN") in state
        return {"id": xid, "x": r.x, "y": r.y, "w": r.width, "h": r.height, "fullscreen": full,
                "minimized": hidden, "app": app}


# ---------------------------------------------------------------- idle time
class _XSSInfo(ctypes.Structure):
    _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("eventMask", ctypes.c_ulong)]


class Idle:
    """Milliseconds since the last key/mouse input. Tries GNOME (Mutter), then the freedesktop
    screensaver (KDE and others), then the X screensaver extension (any X11 desktop)."""

    def __init__(self):
        self.how = None
        self.bus = None
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            pass
        self._xss = None

    def _dbus(self, name, path, iface, method, scale):
        res = self.bus.call_sync(name, path, iface, method, None, None, Gio.DBusCallFlags.NONE, 500, None)
        return int(res.unpack()[0] * scale)

    def _x11(self):
        if self._xss is None:
            x11 = ctypes.util.find_library("X11")
            xss = ctypes.util.find_library("Xss")
            if not (x11 and xss and os.environ.get("DISPLAY")):
                self._xss = False
                return None
            lx, ls = ctypes.cdll.LoadLibrary(x11), ctypes.cdll.LoadLibrary(xss)
            lx.XOpenDisplay.restype = ctypes.c_void_p
            lx.XDefaultRootWindow.restype = ctypes.c_ulong
            lx.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            ls.XScreenSaverAllocInfo.restype = ctypes.POINTER(_XSSInfo)
            ls.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_XSSInfo)]
            dpy = lx.XOpenDisplay(None)
            if not dpy:
                self._xss = False
                return None
            self._xss = (ls, dpy, lx.XDefaultRootWindow(dpy), ls.XScreenSaverAllocInfo())
        if not self._xss:
            return None
        ls, dpy, root, info = self._xss
        if not ls.XScreenSaverQueryInfo(dpy, root, info):
            return None
        return int(info.contents.idle)

    def ms(self):
        ways = [("gnome", lambda: self._dbus("org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
                                             "org.gnome.Mutter.IdleMonitor", "GetIdletime", 1)),
                ("freedesktop", lambda: self._dbus("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
                                                   "org.freedesktop.ScreenSaver", "GetSessionIdleTime", 1)),
                ("x11", self._x11)]
        if self.how:  # stick with what worked
            ways = [w for w in ways if w[0] == self.how] + [w for w in ways if w[0] != self.how]
        for name, fn in ways:
            if name != "x11" and not self.bus:
                continue
            try:
                v = fn()
            except (GLib.Error, OSError, ValueError, TypeError):
                continue
            if v is not None:
                self.how = name
                return v
        return None


# ---------------------------------------------------------------- opening a terminal
TERMINALS = [["gnome-terminal", "--"], ["kgx", "--"], ["ptyxis", "--"], ["konsole", "-e"], ["xfce4-terminal", "-x"],
             ["mate-terminal", "--"], ["tilix", "-e"], ["kitty"], ["alacritty", "-e"], ["wezterm", "start", "--"],
             ["foot"], ["xterm", "-e"], ["x-terminal-emulator", "-e"]]


def terminal(cmd):
    """A command line that runs `cmd` (a list) in whichever terminal app this computer has."""
    import shutil
    for t in TERMINALS:
        if shutil.which(t[0]):
            return t + cmd
    return None


def gnome_setting(schema):
    """Gio.Settings for a schema, or None when this desktop doesn't have it (Gio.Settings.new would crash)."""
    src = Gio.SettingsSchemaSource.get_default()
    if src and src.lookup(schema, True):
        return Gio.Settings.new(schema)
    return None


def need_x11():
    """Ricky and the widgets float above (or below) other windows and let clicks through, which needs
    X11 or XWayland. Explain clearly instead of a GTK error when neither is there."""
    if os.environ.get("GDK_BACKEND", "x11") != "x11" or os.environ.get("DISPLAY"):
        return
    import sys
    if os.environ.get("WAYLAND_DISPLAY"):
        sys.exit("Ricky needs XWayland to float on your desktop, and it isn't running.\n"
                 "Install it (Ubuntu/Debian: sudo apt install xwayland, Fedora: sudo dnf install "
                 "xorg-x11-server-Xwayland, Arch: sudo pacman -S xorg-xwayland), then log out and in.")
    sys.exit("No desktop found (DISPLAY isn't set). Start Ricky from your desktop session.")
