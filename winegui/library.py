"""The programs the user has added. Each lives in a folder of its own, with its own Wine environment."""
import dataclasses
import itertools
import json
import re
import shutil
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import paths, registry, wine


@dataclass
class Program:
    """One thing that can be started: C:\\...\\x.exe, or a .lnk only Windows can resolve."""
    name: str
    path: str
    arguments: str = ""
    folder: str = ""


@dataclass
class App:
    id: str
    name: str
    kind: str = "app"                   # or "game"
    programs: list = field(default_factory=list)
    language: str = "auto"              # see wine.LANGUAGES
    windows: str = "win10"
    scale: int = 100                    # percent
    components: list = field(default_factory=list)
    fonts: dict = field(default_factory=dict)           # that the user added: {file: name}
    libraries: dict = field(default_factory=dict)       # the same: {file: kinds}, a kind is 32, 64 or 0 for .NET
    menu: bool = True                   # shown in Ubuntu's app menu
    created: float = 0

    @property
    def folder(self):
        return apps_folder() / self.id

    @property
    def prefix(self):
        return self.folder / "prefix"

    @property
    def icon(self):
        return self.folder / "icon.png"

    @property
    def log(self):
        """What the last run printed."""
        return self.folder / "log.txt"

    @property
    def install_log(self):
        """What the installer and the extra components printed."""
        return self.folder / "install-log.txt"

    @property
    def ready(self):
        return bool(self.programs)

    @property
    def running(self):
        """Whether one of its programs is open."""
        return self.in_use and bool(wine.open_programs(self.prefix))

    @property
    def in_use(self):
        """Whether Wine is active there, which it is for some seconds longer. Until then nothing may be changed."""
        return registry.in_use(self.prefix)

    def program_icon(self, index):
        own = self.folder / f"icon-{index}.png"
        return own if own.exists() else self.icon

    def save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        data = dataclasses.asdict(self)
        temporary = self.folder / "app.json.new"
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.folder / "app.json")

    def delete(self):
        shutil.rmtree(self.folder, ignore_errors=True)


def apps_folder():
    return paths.user_data() / "apps"


def load(app_id):
    data = json.loads((apps_folder() / app_id / "app.json").read_text(encoding="utf-8"))
    known = {f.name for f in dataclasses.fields(App)}
    app = App(**{k: v for k, v in data.items() if k in known})
    app.programs = [Program(**p) for p in app.programs]
    return app


def all_apps():
    """Apps that finished installing, by name."""
    found = []
    for file in apps_folder().glob("*/app.json"):
        try:
            app = load(file.parent.name)
        except (OSError, ValueError, TypeError):
            continue
        if app.ready:
            found.append(app)
    return sorted(found, key=lambda a: sort_key(a.name))


def remove_leftovers():
    """Installations that were cut off, by a power failure for example. Call it when none can be under way."""
    for file in apps_folder().glob("*/app.json"):
        try:
            app = load(file.parent.name)
        except (OSError, ValueError, TypeError):
            continue
        if not app.ready and not app.in_use:
            app.delete()


def sort_key(text):
    """đ after d and accents ignored, enough for a short list."""
    return unicodedata.normalize("NFD", text.lower().replace("đ", "dz")).encode("ascii", "ignore").decode() or text


def unique_name(name, file=None, but=None):
    """The name, with something added if another app (other than `but`) has it. Programs of one family often share theirs, so for
    those without an installer the name of the file is added."""
    taken = {app.name.casefold() for app in all_apps() if not but or app.id != but.id}
    more = [f"{name} ({Path(file).stem})"] if file and Path(file).stem.casefold() != name.casefold() else []
    numbered = (f"{name} ({n})" for n in itertools.count(2))
    return next(n for n in itertools.chain([name], more, numbered) if n.casefold() not in taken)


def new(name, kind="app", **settings):
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", name.lower().replace("đ", "d")).encode("ascii", "ignore").decode()).strip("-")[:40] or "app"
    app_id, n = base, 2
    while (apps_folder() / app_id).exists():
        app_id, n = f"{base}-{n}", n + 1
    app = App(app_id, name, kind, created=time.time(), **settings)
    app.save()
    return app
