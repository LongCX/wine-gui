"""Small helpers the pages share."""
import threading

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from ..i18n import tr

PROGRAM_PATTERNS = ("*.exe", "*.msi", "*.bat", "*.EXE", "*.MSI")


def in_background(work, done):
    """Run work() in a thread, then done(result, error) in the interface."""
    def run():
        result = error = None
        try:
            result = work()
        except Exception as e:          # shown to the user by done()
            error = e
        GLib.idle_add(lambda: done(result, error) and False)
    threading.Thread(target=run, daemon=True).start()


def app_picture(app, size, index=0):
    picture = Gtk.Image(pixel_size=size)
    file = app.program_icon(index)
    if file.exists():
        picture.set_from_file(str(file))
    else:
        picture.set_from_icon_name("application-x-executable")
    return picture


def choose_program(window, callback, title=tr("Choose a Windows installer or program"), folder=None):
    kinds = Gtk.FileFilter(name=tr("Windows programs (.exe, .msi)"))
    for pattern in PROGRAM_PATTERNS:
        kinds.add_pattern(pattern)
    filters = Gio.ListStore.new(Gtk.FileFilter)
    filters.append(kinds)
    dialog = Gtk.FileDialog(title=title, filters=filters, default_filter=kinds)
    if folder:
        dialog.set_initial_folder(Gio.File.new_for_path(str(folder)))

    def chosen(dialog, result):
        try:
            callback(dialog.open_finish(result).get_path())
        except GLib.Error:
            pass                        # closed without choosing
    dialog.open(window, None, chosen)


def ask(parent, heading, body, action, on_yes, destructive=False):
    dialog = Adw.AlertDialog(heading=heading, body=body)
    dialog.add_response("no", tr("Cancel"))
    dialog.add_response("yes", action)
    dialog.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE if destructive else Adw.ResponseAppearance.SUGGESTED)
    dialog.connect("response", lambda _, answer: on_yes() if answer == "yes" else None)
    dialog.present(parent)


def tell(parent, heading, body, details=""):
    """`details` is for those who understand it, so it stays folded away."""
    dialog = Adw.AlertDialog(heading=heading, body=body)
    if details:
        text = Gtk.Label(label=details, xalign=0, yalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True, css_classes=["monospace", "caption"])
        box = Gtk.ScrolledWindow(child=text, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=240, margin_top=12)
        dialog.set_extra_child(Gtk.Expander(label=tr("Details"), child=box))
    dialog.add_response("ok", tr("Close"))
    dialog.present(parent)


def combo(title, subtitle, choices, current, changed=None):
    """A row with a drop-down. choices: {value: label}"""
    row = Adw.ComboRow(title=title, subtitle=subtitle, model=Gtk.StringList.new(list(choices.values())))
    values = list(choices)
    row.value = lambda: values[row.get_selected()]
    if current in values:
        row.set_selected(values.index(current))
    if changed:
        row.connect("notify::selected", lambda *_: changed(row.value()))
    return row


def button_row(title, subtitle, clicked, icon=None, destructive=False):
    row = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True)
    if icon:
        row.add_suffix(Gtk.Image(icon_name=icon))
    if destructive:
        row.add_css_class("error")
    row.connect("activated", lambda *_: clicked())
    return row


def page(title, content, tag=None, header=None):
    view = Adw.ToolbarView(content=content)
    view.add_top_bar(header or Adw.HeaderBar())
    result = Adw.NavigationPage(title=title, child=view)
    if tag:
        result.set_tag(tag)
    result.toolbar_view = view
    return result
