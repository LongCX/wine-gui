"""The main window: the library, and everything that opens from it."""
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from .. import components, fix, launchers, library, needs, paths, pe, registry, system, wine
from .app_page import AppPage
from .check import CheckPage
from .common import app_picture, ask, choose_program, in_background, page, tell
from .glass import Glass
from .install import InstallPage
from .libraries import LibraryPage
from ..i18n import tr


class Window(Adw.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Wine GUI", default_width=820, default_height=640, width_request=360, height_request=420)
        self.navigation = Adw.NavigationView()
        self.toasts = Adw.ToastOverlay(child=self.navigation)
        self.set_content(self.toasts)
        self.navigation.add(self._library())
        self.navigation.connect("popped", lambda *_: self.refresh())

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("enter", lambda *_: self._invite(True))
        drop.connect("leave", lambda *_: self._invite(False))
        drop.connect("drop", self._dropped)
        self.add_controller(drop)

        self.installing = None
        self.connect("close-request", self._closing)
        self.rows = {}
        self.refresh()
        GLib.timeout_add_seconds(2, self._watch)
        in_background(library.remove_leftovers, lambda *_: None)
        self._look_for_trouble()

    # -------------------------------------------------------------- the library
    def _library(self):
        header = Adw.HeaderBar()
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text=tr("Install app"))
        add.connect("clicked", lambda *_: self.choose())
        header.pack_start(add)
        menu = Gio.Menu()
        first, second = Gio.Menu(), Gio.Menu()
        first.append(tr("Text preview"), "win.fontcheck")
        first.append(tr("Fix an existing Wine environment…"), "win.fix-other")
        first.append(tr("System check"), "win.check")
        second.append(tr("About Wine GUI"), "win.about")
        menu.append_section(None, first)
        menu.append_section(None, second)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu", primary=True))
        for name, method in (("fontcheck", self.show_fonts), ("fix-other", self.fix_other), ("check", self.show_checks), ("about", self.show_about)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_, m=method: m())
            self.add_action(action)

        self.banner = Adw.Banner(button_label=tr("View"))
        self.banner.connect("button-clicked", lambda *_: self.show_checks())
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.pages.add_named(self._empty(), "empty")
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"], valign=Gtk.Align.START)
        clamp = Adw.Clamp(child=self.list, maximum_size=640, margin_top=24, margin_bottom=24, margin_start=12, margin_end=12)
        self.pages.add_named(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER), "list")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(self.banner)
        box.append(self.pages)
        return page("Wine GUI", box, "library", header)

    def _empty(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER, margin_start=24, margin_end=24)
        self.glass = Glass(210)
        self.glass.set_margin_bottom(18)
        box.append(self.glass)
        box.append(Gtk.Label(label=tr("Drop an .exe or .msi file here"), wrap=True, justify=Gtk.Justification.CENTER, css_classes=["title-1"]))
        box.append(Gtk.Label(label=tr("Every app gets its own environment, with Vietnamese, Korean, Japanese, Chinese and emoji ready."), wrap=True, max_width_chars=44,
                             justify=Gtk.Justification.CENTER, css_classes=["dim-label", "drop-hint"]))
        choose = Gtk.Button(label=tr("Choose file…"), halign=Gtk.Align.CENTER, margin_top=18, css_classes=["pill", "suggested-action"])
        choose.connect("clicked", lambda *_: self.choose())
        box.append(choose)
        return Adw.Clamp(child=box, maximum_size=560)

    def refresh(self):
        self.list.remove_all()
        self.rows = {}
        for app in library.all_apps():
            row = Adw.ActionRow(title=GLib.markup_escape_text(app.name), activatable=True)
            row.add_prefix(app_picture(app, 48))
            run = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=["flat", "circular"])
            run.connect("clicked", lambda *_, a=app: self.stop(a) if a.running else self.launch(a))
            row.add_suffix(run)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda *_, a=app: self.open_app(a))
            self.list.append(row)
            self.rows[app.id] = (app, row, run)
        self.pages.set_visible_child_name("list" if self.rows else "empty")
        self.glass.fill_to(0)
        self._show_running()

    def _show_running(self):
        for app, row, run in self.rows.values():
            running = app.running
            row.set_subtitle(tr("Running") if running else "Game" if app.kind == "game" else "")
            run.set_icon_name("media-playback-stop-symbolic" if running else "media-playback-start-symbolic")
            run.set_tooltip_text(tr("Close {0}").format(app.name) if running else tr("Open {0}").format(app.name))

    def _watch(self):
        self._show_running()
        visible = self.navigation.get_visible_page()
        if owner := getattr(visible, "owner", None):
            owner.watch()
        return True

    def _look_for_trouble(self):
        def done(checks, _):
            missing = [c for c in checks or [] if c.state == "missing" and c.id in ("wine", "32bit", "fonts")]     # games can wait
            self.banner.set_title(missing[0].detail if missing else "")
            self.banner.set_revealed(bool(missing))
        in_background(system.all_checks, done)

    # -------------------------------------------------------------- adding and running
    def choose(self):
        choose_program(self, self.install)

    def _invite(self, over):
        """Show that a file can be dropped here."""
        self.glass.fill_to(0.35 if over else 0)
        (self.pages.add_css_class if over else self.pages.remove_css_class)("drop-here")
        return Gdk.DragAction.COPY

    def _dropped(self, _, files, *__):
        self._invite(False)
        paths_ = [f.get_path() for f in files.get_files() if f.get_path()]
        if paths_:
            self.install(paths_[0])
        return bool(paths_)

    def install(self, file):
        if not wine.version():
            ask(self, tr("Wine is not installed"), tr("Install Wine before adding Windows programs."), tr("Open System check"), self.show_checks)
            return
        try:
            install = InstallPage(self, file)
        except pe.NotAProgram:
            tell(self, tr("Not a Windows program"), tr("“{0}” is not an .exe or .msi file that Windows can run. If it is an archive, extract it first.").format(Path(file).name))
            return
        except OSError as error:
            tell(self, tr("Could not open the file"), error.strerror or str(error))
            return
        self.navigation.pop_to_tag("library")
        self.navigation.push(install.page)
        self.installing = install

    def _closing(self, *_):
        page = self.installing
        if not page or not page.unfinished:
            return False
        ask(self, tr("Stop installing {0}?").format(page.info.name), tr("This installation is not finished. If you close Wine GUI, what has been installed is deleted."), tr("Stop and close"),
            lambda: (page.abandon(), self.destroy()), destructive=True)
        return True

    def open_app(self, app):
        app_page = AppPage(self, app)
        app_page.page.owner = app_page
        self.navigation.push(app_page.page)

    def open_libraries(self, app, install=(), then=None):
        self.navigation.push(LibraryPage(self, app, install, then).page)

    def launch(self, app, index=0):
        self.toasts.add_toast(Adw.Toast(title=tr("Opening {0}…").format(app.programs[index].name if index else app.name), timeout=2))

        def work():
            code = launchers.start_and_watch(app, index)
            return code, needs.after_a_failure(app) if code else None

        def done(result, error):
            if error:
                tell(self, tr("Could not open {0}").format(app.name), str(error))
            elif result[0]:
                self._explain_failure(app, index, *result)
            self._show_running()
        in_background(work, done)

    def _explain_failure(self, app, index, code, lacking):
        names, files = lacking
        heading, action = tr("Missing libraries"), ""
        if names:
            body = tr("{0} needs {1} to run.").format(app.name, ', '.join(map(components.title, names)))
            action = tr("Install and reopen")
        elif files:
            body = tr("{0} needs {1}. Wine GUI does not ship it, but you can add it if you have the file.").format(app.name, ', '.join(files))
            action = tr("Add DLL")
        else:
            heading = tr("{0} closed unexpectedly").format(app.name)
            body = tr("The program closed right after starting (code {0}). The log may say why.").format(code)
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("close", tr("Close"))
        dialog.add_response("log", tr("View log"))
        if action:
            dialog.add_response("add", action)
            dialog.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)

        def answered(_, answer):
            if answer == "log":
                show_log(self, tr("Log of the last run"), app.log)
            elif answer == "add":
                self.open_libraries(app, names, (lambda: self.launch(app, index)) if names else None)
        dialog.connect("response", answered)
        dialog.present(self)

    def stop(self, app):
        ask(self, tr("Close {0}?").format(app.name), tr("Anything not saved in the app will be lost."), tr("Close"), lambda: in_background(lambda: wine.stop(app.prefix), lambda *_: self._show_running()), destructive=True)

    # -------------------------------------------------------------- the menu
    def show_checks(self):
        self.navigation.push(CheckPage(self).page)

    def show_fonts(self):
        apps = library.all_apps()
        if not apps:
            tell(self, tr("No apps yet"), tr("Add an app first. The text preview runs inside an app's environment."))
            return
        in_background(lambda: launchers.open_with(apps[0], wine.windows_path(paths.FONTCHECK)), lambda *_: None)
        self.toasts.add_toast(Adw.Toast(title=tr("Opening the text preview…"), timeout=3))

    def fix_other(self):
        dialog = Gtk.FileDialog(title=tr("Choose a Wine environment folder (with drive_c inside)"))
        usual = Path.home() / ".wine"
        dialog.set_initial_folder(Gio.File.new_for_path(str(usual if usual.is_dir() else Path.home())))

        def chosen(dialog, result):
            try:
                folder = Path(dialog.select_folder_finish(result).get_path())
            except GLib.Error:
                return
            if not fix.is_prefix(folder):
                tell(self, tr("Not a Wine environment"), tr("“{0}” has no drive_c folder inside. Wine's default environment is at ~/.wine.").format(folder.name))
                return
            in_background(lambda: fix.apply(folder), lambda result, error: self._fixed_other(folder, error))
        dialog.select_folder(self, None, chosen)

    def _fixed_other(self, folder, error):
        if isinstance(error, registry.Busy):
            tell(self, tr("An app is running"), tr("Close every Windows program in this environment and try again."))
        elif error:
            tell(self, tr("Could not apply the fix"), str(error))
        else:
            tell(self, tr("Fix applied"), tr("Apps in “{0}” now show Vietnamese, Korean, Japanese and Chinese. Emoji in buttons and lists appear only when run with Wine GUI.").format(folder.name))

    def show_about(self):
        from .. import APP_ID, __version__
        Adw.AboutDialog(application_name="Wine GUI", application_icon=APP_ID, version=__version__, developer_name="LongCX",
                        website="https://github.com/LongCX/wine-gui",
                        comments=tr("Install and run Windows programs and games on Linux, with Vietnamese, Korean, Japanese, Chinese and emoji shown correctly.")).present(self)


def show_log(window, title, file):
    text = file.read_text(errors="replace")[-60000:] if file.exists() else ""
    view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=12, bottom_margin=12, left_margin=12, right_margin=12)
    view.get_buffer().set_text(text or tr("Nothing yet."))
    toolbar = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=view, vexpand=True))
    header = Adw.HeaderBar()
    copy = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text=tr("Copy log"))
    copy.connect("clicked", lambda *_: view.get_clipboard().set(text))
    header.pack_start(copy)
    toolbar.add_top_bar(header)
    Adw.Dialog(title=title, child=toolbar, content_width=720, content_height=520).present(window)
