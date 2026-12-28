"""What this computer still lacks, with a button to get it."""
from gi.repository import Adw, GLib, Gtk

from .. import system
from .common import ask, in_background, page, tell
from ..i18n import tr

ICONS = {"ok": ("emblem-ok-symbolic", "success"), "warning": ("dialog-warning-symbolic", "warning"), "missing": ("dialog-error-symbolic", "error")}


class CheckPage:
    def __init__(self, window):
        self.window = window
        self.group = None
        self.content = Adw.PreferencesPage()
        self.page = page(tr("System check"), self.content)
        self.busy = False
        self.refresh()

    def refresh(self):
        in_background(system.all_checks, self._show)

    def _show(self, checks, error):
        if error:
            tell(self.window, tr("Check failed"), str(error))
            return
        if self.group:
            self.content.remove(self.group)
        self.group, self.buttons = Adw.PreferencesGroup(), []
        for check in checks:
            row = Adw.ActionRow(title=check.title, subtitle=check.detail)
            icon, style = ICONS[check.state]
            row.add_prefix(Gtk.Image(icon_name=icon, css_classes=[style]))
            if check.button:
                button = Gtk.Button(label=check.button, valign=Gtk.Align.CENTER)
                button.connect("clicked", lambda _, c=check, r=row: self._install(c, r))
                row.add_suffix(button)
                self.buttons.append(button)
            self.group.add(row)
        self.content.add(self.group)
        self.window._look_for_trouble()

    def _install(self, check, row):
        if self.busy:
            return
        self.busy = True
        for button in self.buttons:
            button.set_sensitive(False)

        def done(_, error):
            self.busy = False
            self.refresh()                      # with new buttons
            if isinstance(error, system.NotAllowed):
                ask(self.window, tr("No administrator rights"), str(error), tr("Copy command"), lambda: self.window.get_clipboard().set(error.command))
            elif error:
                again = tr(" Check it, then press {0} again.").format(check.button) if isinstance(error, system.Unreachable) else ""
                tell(self.window, tr("Could not install {0}").format(check.title), str(error) + again, getattr(error, "details", ""))
        row.set_subtitle(tr("Installing…"))
        in_background(lambda: system.install(check.action, lambda text: GLib.idle_add(row.set_subtitle, text)), done)
