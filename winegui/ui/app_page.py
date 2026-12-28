"""One program: open it, change how it runs, remove it."""
from gi.repository import Adw, Gio, GLib, Gtk

from .. import components, environment, fix, launchers, registry, setup, wine
from .common import app_picture, ask, button_row, choose_program, combo, in_background, page, tell
from .install import LANGUAGE_CHOICES, WINDOWS_CHOICES
from ..i18n import tr

SCALES = {100: "100%", 125: "125%", 150: "150%", 175: "175%", 200: "200%", 250: "250%"}


class AppPage:
    def __init__(self, window, app):
        self.window, self.app = window, app
        content = Adw.PreferencesPage()
        content.add(self._head())
        if len(app.programs) > 1:
            content.add(self._programs())
        content.add(self._behaviour())
        content.add(self._libraries())
        content.add(self._tools())
        content.add(self._removal())
        self.page = page(app.name, content)
        self.page.connect("showing", lambda *_: self._show_libraries())
        self.watch()

    def _head(self):
        group = Adw.PreferencesGroup()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6)
        box.append(app_picture(self.app, 96))
        box.append(Gtk.Label(label=self.app.name, wrap=True, justify=Gtk.Justification.CENTER, css_classes=["title-1"]))
        self.run = Gtk.Button(halign=Gtk.Align.CENTER, margin_top=6, css_classes=["pill"])
        self.run.connect("clicked", lambda *_: self.window.stop(self.app) if self.app.running else self.window.launch(self.app))
        box.append(self.run)
        group.add(box)
        return group

    def watch(self):
        running = self.app.running
        self.run.set_label(tr("Close app") if running else tr("Open"))
        (self.run.remove_css_class if running else self.run.add_css_class)("suggested-action")

    def _programs(self):
        group = Adw.PreferencesGroup(title=tr("Companion programs"))
        for index, program in enumerate(self.app.programs[1:], 1):
            row = Adw.ActionRow(title=GLib.markup_escape_text(program.name))
            row.add_prefix(app_picture(self.app, 32, index))
            button = Gtk.Button(icon_name="media-playback-start-symbolic", tooltip_text=tr("Open {0}").format(program.name), valign=Gtk.Align.CENTER, css_classes=["flat", "circular"])
            button.connect("clicked", lambda *_, i=index: self.window.launch(self.app, i))
            row.add_suffix(button)
            group.add(row)
        return group

    # -------------------------------------------------------------- settings
    def _behaviour(self):
        app = self.app
        group = Adw.PreferencesGroup(title=tr("How it runs"), description=tr("Takes effect the next time it is opened."))
        group.add(combo(tr("Scale"), tr("When text in the app is too small"), SCALES, app.scale, lambda v: self._set("scale", v)))
        group.add(combo(tr("Language for old programs"), tr("Programs without Unicode"), LANGUAGE_CHOICES, app.language, lambda v: self._set("language", v)))
        group.add(combo(tr("Pretend to be"), "", WINDOWS_CHOICES, app.windows, lambda v: self._set("windows", v)))
        menu = Adw.SwitchRow(title=tr("Show in the app menu"), subtitle=tr("Open it from there like any other app"), active=app.menu)
        menu.connect("notify::active", lambda *_: self._set("menu", menu.get_active()))
        group.add(menu)
        return group

    def _set(self, name, value):
        if getattr(self.app, name) == value:
            return
        setattr(self.app, name, value)
        self.app.save()
        if name == "menu":
            launchers.update(self.app)
        elif name in ("scale", "windows", "language"):
            if value == "old":
                self.window.toasts.add_toast(Adw.Toast(title=tr("When typing, switch your input method's character set to TCVN3 or VNI")))
            def done(_, error):
                if isinstance(error, registry.Busy):
                    self.window.toasts.add_toast(Adw.Toast(title=tr("Will apply once {0} is closed").format(self.app.name)))
                    self._apply_when_closed()
                elif error:
                    tell(self.window, tr("Could not change it"), str(error))
            in_background(lambda: environment.settings(self.app), done)

    def _apply_when_closed(self):
        def try_again():
            if self.app.in_use:
                return True
            in_background(lambda: environment.settings(self.app), lambda *_: None)
            return False
        GLib.timeout_add_seconds(2, try_again)

    def _libraries(self):
        group = Adw.PreferencesGroup()
        self.library_row = button_row(tr("Libraries and fonts"), "", lambda: self.window.open_libraries(self.app), "go-next-symbolic")
        group.add(self.library_row)
        self._show_libraries()
        return group

    def _show_libraries(self):
        there = [components.title(c) for c in self.app.components] + list(self.app.fonts.values()) + list(self.app.libraries)
        self.library_row.set_subtitle(GLib.markup_escape_text(tr("Added: {0}").format(', '.join(there)) if there else tr(".NET, Visual C++, DLLs, fonts… for programs that report them missing")))

    # -------------------------------------------------------------- tools
    def _tools(self):
        group = Adw.PreferencesGroup(title=tr("Tools"))
        group.add(button_row(tr("Run another file in this environment…"), tr("Updates, add-ons, input methods…"),
                             lambda: choose_program(self.window, lambda f: self._open(wine.windows_path(f)))))
        group.add(button_row(tr("Open the C: drive"), tr("See the app's files"), self._open_drive))
        group.add(button_row(tr("Wine settings"), tr("winecfg, for experienced users"), lambda: self._open("winecfg")))
        group.add(button_row(tr("Reapply the language fix"), tr("When an installer has overwritten fonts"), self._fix_again))
        group.add(button_row(tr("Log"), tr("The last run"), lambda: self._show_log(tr("Log of the last run"), self.app.log)))
        group.add(button_row(tr("Installation log"), tr("Installer and components"), lambda: self._show_log(tr("Installation log"), self.app.install_log)))
        return group

    def _open(self, path):
        in_background(lambda: launchers.open_with(self.app, path), lambda _, e: tell(self.window, tr("Could not open it"), str(e)) if e else None)

    def _open_drive(self):
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(self.app.prefix / "drive_c"))).launch(self.window, None, None)

    def _fix_again(self):
        def done(_, error):
            if isinstance(error, registry.Busy):
                tell(self.window, tr("{0} is running").format(self.app.name), tr("Close the app and try again."))
            elif error:
                tell(self.window, tr("Could not apply the fix"), str(error))
            else:
                self.window.toasts.add_toast(Adw.Toast(title=tr("Language fix reapplied")))
        in_background(lambda: fix.apply(self.app.prefix), done)

    def _show_log(self, title, file):
        from .window import show_log
        show_log(self.window, title, file)

    def _removal(self):
        group = Adw.PreferencesGroup()
        group.add(button_row(tr("Uninstall {0}").format(GLib.markup_escape_text(self.app.name)), "", self._remove, destructive=True))
        return group

    def _remove(self):
        def go():
            in_background(lambda: setup.remove(self.app), lambda *_: self.window.navigation.pop_to_tag("library"))
        ask(self.window, tr("Uninstall {0}?").format(self.app.name), tr("The app and all data inside its environment will be deleted. Files in your Documents and Downloads are kept."),
            tr("Uninstall"), go, destructive=True)
