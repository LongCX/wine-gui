"""Libraries and fonts of one app: what it lacks, what the user brings, and what can be fetched ready-made."""
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from .. import components, extras, needs, registry, wine
from .common import ask, button_row, in_background, page, tell
from ..i18n import tr


class LibraryPage:
    def __init__(self, window, app, install=(), then=None):
        """After a program failed: installs the components in `install` right away, and calls then() when all of them are in."""
        self.window, self.app, self.then = window, app, then
        self.rows = {}                  # {component: [(row, stack, spinner)]}, it can be on the page twice
        self.waiting, self.current, self.failed = [], None, False
        self.content = Adw.PreferencesPage()
        self.lacking = Adw.PreferencesGroup(title=tr("Missing"), description=tr("Based on the program's files and its last run."), visible=False)
        self.content.add(self.lacking)
        self.own, self.own_rows = Adw.PreferencesGroup(title=tr("Yours"), description=tr("Files you already have that the program needs.")), []
        self.content.add(self.own)
        self._show_own()
        for title, names in components.GROUPS.items():
            group = Adw.PreferencesGroup(title=title)
            for name in names:
                group.add(self._component(name))
            self.content.add(group)
        self.page = page(tr("Libraries and fonts"), self.content)
        in_background(lambda: needs.after_a_failure(app), self._show_lacking)
        if install:                     # the program that failed may still show its own message
            in_background(lambda: wine.stop(app.prefix), lambda *_: self._add(*install))

    # -------------------------------------------------------------- ready-made
    def _component(self, name):
        row = Adw.ActionRow(title=components.title(name), subtitle=components.COMPONENTS[name][1] if name in components.COMPONENTS else tr("This app needs"))
        stack = Gtk.Stack(valign=Gtk.Align.CENTER, hhomogeneous=False)
        button, spinner = Gtk.Button(label=tr("Install"), css_classes=["flat"]), Gtk.Spinner()
        button.connect("clicked", lambda *_: self._add(name))
        stack.add_named(button, "button")
        stack.add_named(spinner, "working")
        stack.add_named(Gtk.Image(icon_name="emblem-ok-symbolic", tooltip_text=tr("Installed"), css_classes=["accent"]), "done")
        stack.set_visible_child_name("done" if name in self.app.components else "button")
        row.add_suffix(stack)
        row.usual_subtitle = row.get_subtitle()
        self.rows.setdefault(name, []).append((row, stack, spinner))
        return row

    def _show(self, name, state, text=None):
        for row, stack, spinner in self.rows.get(name, ()):
            stack.set_visible_child_name(state)
            (spinner.start if state == "working" else spinner.stop)()
            row.set_subtitle(text or row.usual_subtitle)

    def _add(self, *names):
        """One after the other: two installers at a time get in each other's way."""
        for name in names:
            if name not in self.waiting and name != self.current:
                self.waiting.append(name)
                self._show(name, "working", tr("Waiting…"))
        if not self.current:
            self._next()

    def _next(self):
        if not self.waiting:
            self.current = None
            if self.then and not self.failed:
                self.then()
            return
        name = self.current = self.waiting.pop(0)

        def work():
            registry.wait_until_free(self.app.prefix)
            GLib.idle_add(self._show, name, "working", tr("Installing…"))
            components.install(self.app, name, lambda text: GLib.idle_add(self._show, name, "working", text))

        def done(_, error):
            self._show(name, "button" if error else "done")
            if isinstance(error, registry.Busy):
                self.failed = True
                for other in self.waiting:
                    self._show(other, "button")
                self.waiting = []
                tell(self.window, tr("{0} is running").format(self.app.name), tr("Close the app before installing libraries."))
            elif error:
                self.failed = True
                tell(self.window, tr("Could not install {0}").format(components.title(name)), str(error))
            elif missing := components.missing_driver(self.app):
                tell(self.window, tr("32-bit Vulkan is missing"), missing)
            self._next()
        in_background(work, done)

    # -------------------------------------------------------------- what is missing
    def _show_lacking(self, found, error):
        names, files = found or ((), ())
        for name in names:
            self.lacking.add(self._component(name))
            if name in self.waiting or name == self.current:
                self._show(name, "working", tr("Waiting…") if name in self.waiting else tr("Installing…"))
        for file in files:
            self.lacking.add(Adw.ActionRow(title=GLib.markup_escape_text(file), subtitle=tr("Wine GUI does not ship this one. If you have the file, press Add DLL")))
        self.lacking.set_visible(bool(names or files))

    # -------------------------------------------------------------- the user's own
    def _show_own(self):
        for row in self.own_rows:
            self.own.remove(row)
        self.own_rows = [button_row(tr("Add font…"), tr(".ttf, .otf or .ttc files"), self._choose_fonts, "list-add-symbolic"),
                         button_row(tr("Add DLL…"), tr(".dll or .ocx files, 32-bit or 64-bit"), self._choose_libraries, "list-add-symbolic")]
        for file, name in self.app.fonts.items():
            self.own_rows.append(self._removable(name, file, lambda f=file: extras.remove_font(self.app, f)))
        for file, kinds in self.app.libraries.items():
            kind = tr("Library ") + tr(" and ").join(f"{bits}-bit" if bits else ".NET" for bits in kinds)
            self.own_rows.append(self._removable(file, kind, lambda f=file: extras.remove_library(self.app, f)))
        for row in self.own_rows:
            self.own.add(row)

    def _removable(self, title, subtitle, remove):
        row = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(subtitle))
        button = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text=tr("Remove {0}").format(title), valign=Gtk.Align.CENTER, css_classes=["flat", "circular"])
        button.connect("clicked", lambda *_: ask(self.window, tr("Remove {0}?").format(title), tr("{0} will no longer be able to use it. Your original file is kept.").format(self.app.name), tr("Remove"),
                                                 lambda: self._change(remove, tr("Removed {0}").format(title)), destructive=True))
        row.add_suffix(button)
        return row

    def _choose_fonts(self):
        self._choose(tr("Choose fonts"), "Font (.ttf, .otf, .ttc)", ("ttf", "otf", "ttc"),
                     lambda files: self._change(lambda: extras.add_fonts(self.app, files), lambda names: tr("Added {0}").format(', '.join(names))))

    def _choose_libraries(self):
        def add(files):
            return [note for file in files if (note := extras.add_library(self.app, file))]
        self._choose(tr("Choose libraries"), tr("Windows libraries (.dll, .ocx)"), ("dll", "ocx"),
                     lambda files: self._change(lambda: add(files), lambda notes: "" if notes else tr("Added {0}").format(', '.join((Path(f).name for f in files)))))

    def _choose(self, title, kind, endings, chosen):
        kinds = Gtk.FileFilter(name=kind)
        for ending in endings:
            kinds.add_suffix(ending)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(kinds)
        dialog = Gtk.FileDialog(title=title, filters=filters, default_filter=kinds)

        def finished(dialog, result):
            try:
                files = [f.get_path() for f in dialog.open_multiple_finish(result)]
            except GLib.Error:
                return                  # closed without choosing
            chosen([f for f in files if f])
        dialog.open_multiple(self.window, None, finished)

    def _change(self, work, message):
        """Do something to the user's own files and say how it went. `message` can be made from the result."""
        def done(result, error):
            self._show_own()
            if isinstance(error, registry.Busy):
                tell(self.window, tr("{0} is running").format(self.app.name), tr("Close the app and try again."))
            elif error:
                tell(self.window, tr("Could not change it"), str(error))
            else:
                text = message if isinstance(message, str) else message(result)
                if text:
                    self.window.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text)))
                else:
                    tell(self.window, tr("Added, but note"), "\n\n".join(result))
        in_background(work, done)
