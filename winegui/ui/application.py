"""Starting the interface."""
import sys
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from .. import APP_ID, paths
from .window import Window

ACCENT = {False: ("#8c2344", "#8c2344"), True: ("#a83259", "#f29ab8")}      # dark: (background, text)


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.window = None
        self.colours = Gtk.CssProvider()

    def do_startup(self):
        Adw.Application.do_startup(self)
        display = Gdk.Display.get_default()
        Gtk.IconTheme.get_for_display(display).add_search_path(str(paths.DATA / "icons"))
        Gtk.Window.set_default_icon_name(APP_ID)
        style = Gtk.CssProvider()
        style.load_from_path(str(Path(__file__).with_name("style.css")))
        for provider in (style, self.colours):
            Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        manager = Adw.StyleManager.get_default()
        manager.connect("notify::dark", lambda *_: self._colour())
        self._colour()

    def _colour(self):
        background, text = ACCENT[Adw.StyleManager.get_default().get_dark()]
        self.colours.load_from_string(f"@define-color accent_bg_color {background}; @define-color accent_fg_color #ffffff; @define-color accent_color {text};")

    def do_activate(self):
        if not self.window:
            self.window = Window(self)
        self.window.present()

    def do_open(self, files, *_):
        self.do_activate()
        if files and files[0].get_path():
            self.window.install(files[0].get_path())


def main(files=()):
    GLib.set_prgname(APP_ID)
    GLib.set_application_name("Wine GUI")
    return Application().run([sys.argv[0], *files])
