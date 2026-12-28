"""Adding a program: choose what to call it, watch it being set up, keep what was installed."""
from pathlib import Path

from gi.repository import Adw, Gdk, GLib, Gtk

from .. import components, icons, launchers, library, pe, setup, system, wine
from .common import choose_program, combo, in_background, page, tell
from .glass import Glass
from ..i18n import tr

LANGUAGE_CHOICES = {"auto": tr("Automatic (Vietnamese)"), "vi": "Tiếng Việt", "old": tr("Old Vietnamese (.VnTime, VNI)"), "en": "English", "ja": "日本語", "ko": "한국어", "zh_CN": "简体中文", "zh_TW": "繁體中文"}
WINDOWS_CHOICES = {"win11": "Windows 11", "win10": "Windows 10", "win81": "Windows 8.1", "win7": "Windows 7", "winxp": "Windows XP"}
KINDS = {"app": tr("Application"), "game": "Game"}

STEP_TEXT = {
    "environment": tr("Creating its own environment"),
    "fix": tr("Adding Vietnamese, Korean, Japanese, Chinese and emoji"),
    "components": tr("Installing the chosen components"),
    "installer": tr("Running the installer"),
    "find": tr("Finding what was installed"),
    "libraries": tr("Adding missing libraries"),
}


def picture_of(file, size):
    """The icon of a program that is not in the library yet."""
    image = Gtk.Image(pixel_size=size, icon_name="application-x-executable")
    data = pe.icon(file)
    if data:
        folder = Path(GLib.get_user_cache_dir()) / "wine-gui"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "preview.png"
        if icons.save(data, target):
            image.set_from_paintable(Gdk.Texture.new_from_filename(str(target)))
    return image


class InstallPage:
    def __init__(self, window, file):
        self.window, self.file = window, Path(file)
        self.info = pe.read(file)
        self.app = self.setup = None
        self.own_name = self.info.name
        self.detected_name = self._unique(self.own_name)        # what the user finds in the field
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self._options(), "options")
        self.page = page(tr("Install app"), self.stack, "install")
        self.page.connect("hidden", self._closed)

    def _unique(self, name):
        return library.unique_name(name, None if self.info.installer else self.file, self.app)

    # -------------------------------------------------------------- what to install
    def _options(self):
        content = Adw.PreferencesPage()
        top = Adw.PreferencesGroup()
        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6, margin_bottom=6)
        head.append(picture_of(self.file, 96))
        head.append(Gtk.Label(label=self.file.name, css_classes=["dim-label"], ellipsize=3, max_width_chars=50))
        top.add(head)
        content.add(top)

        main = Adw.PreferencesGroup()
        self.name = Adw.EntryRow(title=tr("Name"), text=self.detected_name)
        self.name.connect("changed", lambda *_: self.go.set_sensitive(bool(self.name.get_text().strip())))
        main.add(self.name)
        self.kind = combo(tr("Type"), "", KINDS, "app", self._kind_changed)
        main.add(self.kind)
        self.is_installer = Adw.SwitchRow(title=tr("This is an installer"), active=self.info.installer)
        self.is_installer.connect("notify::active", lambda *_: self._explain())
        if self.file.suffix.lower() != ".msi":
            main.add(self.is_installer)
        content.add(main)

        more = Adw.PreferencesGroup()
        expander = Adw.ExpanderRow(title=tr("More options"), subtitle=tr("Only needed if the app does not behave as expected"))
        self.language = combo(tr("Language for old programs"), tr("Programs without Unicode, such as old Japanese games"), LANGUAGE_CHOICES, "auto")
        self.windows = combo(tr("Pretend to be"), "", WINDOWS_CHOICES, "win10")
        expander.add_row(self.language)
        expander.add_row(self.windows)
        more.add(expander)
        self.ready_made = Adw.ExpanderRow(title=tr("Libraries and fonts to preinstall"))
        self.wanted = {}
        for names in components.GROUPS.values():
            for name in names:
                title, subtitle = components.COMPONENTS[name]
                row = Adw.SwitchRow(title=title, subtitle=subtitle, active=name == "mono" and self.info.dotnet)
                row.connect("notify::active", lambda *_: self._sum_up())
                self.wanted[name] = row
                self.ready_made.add_row(row)
        more.add(self.ready_made)
        self._sum_up()
        content.add(more)

        bottom = Adw.PreferencesGroup()
        self.go = Gtk.Button(halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.go.connect("clicked", lambda *_: self.start())
        bottom.add(self.go)
        self.note = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label", "caption"], margin_top=12)
        bottom.add(self.note)
        content.add(bottom)
        self._explain()
        return content

    def _sum_up(self):
        chosen = [components.title(name) for name, row in self.wanted.items() if row.get_active()]
        self.ready_made.set_subtitle(", ".join(chosen) or tr("Wine GUI adds whatever the program lacks. Choose here only if the installer demands something first"))

    def _explain(self):
        installer = self.is_installer.get_active()
        self.go.set_label(tr("Install") if installer else tr("Add app"))
        self.note.set_label("" if installer else tr("This file runs as it is, without installing. After adding it, do not delete or move it."))

    def _kind_changed(self, kind):
        game = kind == "game"
        for name in components.GAME_DEFAULTS:
            needs_vulkan = name in ("dxvk", "vkd3d")
            self.wanted[name].set_active(game and (system.has_vulkan() or not needs_vulkan))

    # -------------------------------------------------------------- doing it
    def start(self):
        self.info.installer = self.is_installer.get_active()
        self.info.name = self.name.get_text().strip()
        self.app = library.new(self.info.name, self.kind.value(), language=self.language.value(), windows=self.windows.value())
        wanted = [name for name, row in self.wanted.items() if row.get_active()]
        self.steps = [s for s in setup.STEPS if (s != "components" or wanted) and (s not in ("installer", "find") or self.info.installer)]
        self.stack.add_named(self._progress(), "progress")
        self.stack.set_visible_child_name("progress")
        self.page.set_can_pop(False)
        self.setup = setup.Setup(self.app, self.file, lambda step, text: GLib.idle_add(self._report, step, text), self.info)
        in_background(lambda: self.setup.run(wanted), self._done)

    def _progress(self):
        box = Gtk.Box(spacing=48, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin_start=24, margin_end=24, margin_top=24, margin_bottom=24)
        self.glass = Glass(230)
        box.append(self.glass)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER)
        side.append(Gtk.Label(label=tr("Installing {0}").format(self.info.name), xalign=0, wrap=True, max_width_chars=28, css_classes=["title-2"]))
        steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["step-list"])
        self.step_rows = {}
        for step in self.steps:
            row = Gtk.Box(spacing=12)
            mark = Gtk.Stack(valign=Gtk.Align.START)
            mark.add_named(Gtk.Image(icon_name="content-loading-symbolic", css_classes=["dim-label"]), "waiting")
            spinner = Gtk.Spinner()
            mark.add_named(spinner, "working")
            mark.add_named(Gtk.Image(icon_name="emblem-ok-symbolic", css_classes=["accent"]), "done")
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label=STEP_TEXT[step], xalign=0, css_classes=["dim-label"])
            detail = Gtk.Label(xalign=0, wrap=True, max_width_chars=36, visible=False, css_classes=["dim-label", "caption"])
            words.append(title)
            words.append(detail)
            row.append(mark)
            row.append(words)
            steps.append(row)
            self.step_rows[step] = (mark, spinner, title, detail)
        side.append(steps)
        buttons = Gtk.Box(spacing=12, margin_top=6)
        self.stop = Gtk.Button(label=tr("Cancel"))
        self.stop.connect("clicked", lambda *_: self._cancel())
        self.finished = Gtk.Button(label=tr("Installation finished"), visible=False, css_classes=["suggested-action"])
        self.finished.connect("clicked", lambda *_: self.setup.go_on.set())
        buttons.append(self.stop)
        buttons.append(self.finished)
        side.append(buttons)
        box.append(side)
        return box

    def _report(self, step, text):
        if step not in self.step_rows:
            return
        position = self.steps.index(step)
        for index, name in enumerate(self.steps):
            mark, spinner, title, detail = self.step_rows[name]
            mark.set_visible_child_name("done" if index < position else "working" if index == position else "waiting")
            (spinner.start if index == position else spinner.stop)()
            (title.remove_css_class if index <= position else title.add_css_class)("dim-label")
            if index != position:
                detail.set_visible(False)
        if step == "installer":
            self.finished.set_visible(text == "still-running")
            text = (tr("The installer is still running, or has opened the program itself. When it is done, press “Installation finished”") if text == "still-running"
                    else text or tr("Follow the instructions in the {0} window").format(self.info.name))
        else:
            self.finished.set_visible(False)
        detail = self.step_rows[step][3]
        detail.set_label(text)
        detail.set_visible(bool(text))
        self.glass.fill_to((position + 0.35) / len(self.steps))

    def _cancel(self):
        self.stop.set_sensitive(False)
        in_background(self.setup.cancel, lambda *_: None)

    # -------------------------------------------------------------- afterwards
    def _done(self, result, error):
        if error:
            launchers.remove(self.app)
            self.app.delete()
            self.app = None
            self.page.set_can_pop(True)
            self.window.navigation.pop_to_tag("library")
            if not isinstance(error, setup.Cancelled):
                tell(self.window, tr("Could not install"), str(error))
            return
        self.glass.fill_to(1)
        programs, self.problems = result
        if len(programs) == 1:
            self._keep(programs)
        elif programs:
            self._show("choose", self._choose(programs))
        else:
            self._show("nothing", self._nothing())

    def _show(self, name, child):
        self.stack.add_named(child, name)
        self.stack.set_visible_child_name(name)

    def _choose(self, programs):
        content = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title=tr("Choose the apps to add"), description=tr("The installer added {0} programs.").format(len(programs)))
        rows, seen = [], set()
        for program in programs:
            row = Adw.ActionRow(title=GLib.markup_escape_text(program.name), subtitle=GLib.markup_escape_text(program.path.rsplit("\\", 1)[-1]))
            # further shortcuts to the same .exe are mostly variants: "Options", "Safe mode", ...
            check = Gtk.CheckButton(active=program.path.lower() not in seen, valign=Gtk.Align.CENTER)
            seen.add(program.path.lower())
            row.add_prefix(check)
            row.set_activatable_widget(check)
            group.add(row)
            rows.append((check, program))
        content.add(group)
        bottom = Adw.PreferencesGroup()
        button = Gtk.Button(label=tr("Add"), halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        button.connect("clicked", lambda *_: self._keep([p for c, p in rows if c.get_active()]))
        for check, _ in rows:
            check.connect("toggled", lambda *_: button.set_sensitive(any(c.get_active() for c, _ in rows)))
        bottom.add(button)
        content.add(bottom)
        return content

    def _nothing(self):
        status = Adw.StatusPage(icon_name="edit-find-symbolic", title=tr("No installed program found yet"),
                                description=tr("If the installer has finished, point to the program's .exe file. If you cancelled it, discard this installation."))
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        drop = Gtk.Button(label=tr("Discard this installation"), css_classes=["pill"])
        drop.connect("clicked", lambda *_: self._discard())
        choose = Gtk.Button(label=tr("Choose .exe file…"), css_classes=["pill", "suggested-action"])
        choose.connect("clicked", lambda *_: choose_program(self.window, self._chosen, tr("Choose the program's .exe file"), self.app.prefix / "drive_c"))
        buttons.append(drop)
        buttons.append(choose)
        status.set_child(buttons)
        return status

    def _chosen(self, path):
        path = Path(path)
        drive = self.app.prefix / "drive_c"
        inside = "C:\\" + str(path.relative_to(drive)).replace("/", "\\") if path.is_relative_to(drive) else wine.windows_path(path)
        self._keep([library.Program(self.info.name, inside)])

    def _discard(self):
        in_background(lambda: setup.remove(self.app), lambda *_: None)
        self.app = None
        self.page.set_can_pop(True)
        self.window.navigation.pop_to_tag("library")

    def _keep(self, programs):
        if self.app.name == self.detected_name:         # not one the user typed
            self.app.name = self._unique(setup.better_name(self.own_name, programs[0].name))
        setup.finish(self.app, programs, self.file)
        self.window.refresh()
        text = tr("The app is also in the app menu.")
        if encoding := self.setup.old_encoding:
            text += tr("\n\nThis program uses the {0} character set, from before Unicode. To type Vietnamese into it, switch your input method to {1}.").format(encoding, encoding)
        status = Adw.StatusPage(title=tr("{0} is ready").format(GLib.markup_escape_text(self.app.name)), description=text)
        if self.app.icon.exists():
            status.set_paintable(Gdk.Texture.new_from_filename(str(self.app.icon)))
        else:
            status.set_icon_name("application-x-executable")
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        done = Gtk.Button(label=tr("Done"), css_classes=["pill"])
        done.connect("clicked", lambda *_: self.window.navigation.pop_to_tag("library"))
        run = Gtk.Button(label=tr("Open"), css_classes=["pill", "suggested-action"])
        run.connect("clicked", lambda *_: (self.window.navigation.pop_to_tag("library"), self.window.launch(self.app)))
        buttons.append(done)
        buttons.append(run)
        status.set_child(buttons)
        self._show("ready", status)
        self.page.set_title(tr("Install app"))
        self.page.set_can_pop(True)
        texts = ["\n".join(self.problems), tr("You can install them again from the app's page.")] if self.problems else []
        if missing := components.missing_driver(self.app):
            texts.append(missing)
        if texts:
            tell(self.window, tr("Some components are missing"), "\n\n".join(texts))

    @property
    def unfinished(self):
        return self.app is not None and not self.app.ready

    def abandon(self):
        self.setup.cancel()
        setup.remove(self.app)

    def _closed(self, *_):
        if self.app and not self.app.ready:
            self._discard()
