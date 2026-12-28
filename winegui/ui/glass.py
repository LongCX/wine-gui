"""The wine glass: a drop target when empty, a progress indicator while something is being installed."""
from gi.repository import Adw, Gdk, GObject, Graphene, Gsk, Gtk

WIDTH, HEIGHT = 100, 136
BOWL = "M 21 6 C 14 40 20 76 50 79 C 80 76 86 40 79 6 Z"
STEM = "M 48.2 78 L 51.8 78 L 52.4 121 C 54 125 66 126 74 128.5 L 74 130.5 L 26 130.5 L 26 128.5 C 34 126 46 125 47.6 121 Z"
# the four panes of a window mirrored in the glass
PANES = ("M 27.5 17 L 34 16.6 L 34.4 27 L 27.4 27.6 Z", "M 35.8 16.5 L 43 16.2 L 43.2 26.4 L 36.2 26.9 Z",
         "M 27.4 29.4 L 34.5 28.8 L 35.6 39.6 L 28.2 40.4 Z", "M 36.3 28.7 L 43.3 28.2 L 43.9 38.8 L 37.4 39.4 Z")
BOTTOM, BRIM = 79, 20       # where the wine starts, and how far it rises


def _color(text):
    color = Gdk.RGBA()
    color.parse(text)
    return color


class Glass(Gtk.Widget):
    def __init__(self, height=200):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, accessible_role=Gtk.AccessibleRole.PROGRESS_BAR)
        self.level = 0.0
        self.set_size_request(height * WIDTH // HEIGHT, height)
        self.bowl, self.stem = Gsk.Path.parse(BOWL), Gsk.Path.parse(STEM)
        self.panes = [Gsk.Path.parse(p) for p in PANES]
        self.animation = None
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.queue_draw())

    def fill_to(self, level):
        """Let the wine rise (or fall) to a level between 0 and 1."""
        if self.animation:
            self.animation.pause()
        target = Adw.CallbackAnimationTarget.new(self._set)
        self.animation = Adw.TimedAnimation.new(self, self.level, level, 900, target)
        self.animation.set_easing(Adw.Easing.EASE_IN_OUT_CUBIC)
        self.animation.play()
        self.update_property([Gtk.AccessibleProperty.VALUE_NOW], [GObject.Value(GObject.TYPE_DOUBLE, level)])

    def _set(self, value):
        self.level = value
        self.queue_draw()

    def do_snapshot(self, snapshot):
        dark = Adw.StyleManager.get_default().get_dark()
        scale = min(self.get_width() / WIDTH, self.get_height() / HEIGHT)
        snapshot.translate(Graphene.Point().init((self.get_width() - WIDTH * scale) / 2, (self.get_height() - HEIGHT * scale) / 2))
        snapshot.scale(scale, scale)
        line = _color("#ffffff" if dark else "#2e3440")
        glass, edge = line.copy(), line.copy()
        glass.alpha, edge.alpha = (0.08, 0.42) if dark else (0.05, 0.38)

        snapshot.append_fill(self.bowl, Gsk.FillRule.WINDING, glass)
        snapshot.append_fill(self.stem, Gsk.FillRule.WINDING, edge)
        if self.level > 0.004:
            top = BOTTOM - (BOTTOM - BRIM) * self.level
            snapshot.push_fill(self.bowl, Gsk.FillRule.WINDING)
            snapshot.append_color(_color("#a02a50" if dark else "#8c2344"), Graphene.Rect().init(0, top, WIDTH, BOTTOM - top + 2))
            snapshot.append_color(_color("#b94a6e" if dark else "#a63d5f"), Graphene.Rect().init(0, top, WIDTH, 1.6))
            snapshot.pop()
        shine = _color("#ffffff")
        shine.alpha = 0.34 if dark else 0.75
        for pane in self.panes:
            snapshot.append_fill(pane, Gsk.FillRule.WINDING, shine)
        snapshot.append_stroke(self.bowl, Gsk.Stroke.new(1.7), edge)


