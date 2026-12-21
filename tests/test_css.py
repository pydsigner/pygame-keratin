import os
import pathlib

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import (
    ColorLayer,
    GradientLayer,
    RadialGradientLayer,
    RectGradientLayer,
)
from keratin.button import BUTTON_HOVER, BUTTON_PRESSED, TextButton
from keratin.entry import Entry
from keratin.label import Label
from keratin.style import StyleManager

pygame.init()
pygame.display.set_mode((200, 200))


def _noop(_event):
    return None


SHEET = """
button {
    color: white;
    padding: 10px 16px;
    font-size: 20px;
    font-weight: bold;
    font-style: italic;
    background: linear-gradient(to right, #ff0000, rgb(0, 255, 0) 50%, blue);
    border-radius: 8px;
}
button:hover {
    background-image: radial-gradient(circle closest-side at center, #fff, #000);
}
"""


def test_stylesheet_builds_stops_padding_and_font():
    manager = StyleManager()
    manager.parse(SHEET)
    button = manager.new(TextButton)('Save', _noop)
    layer = button.background.layers[0]
    assert isinstance(layer, GradientLayer)
    assert layer.direction == 90
    assert [stop.position for stop in layer.stops] == [0, 0.5, 1]
    assert layer.stops[1].color == (0, 255, 0, 255)
    assert button.background.radius == 8
    assert button.padding == (16, 10)
    assert button.font_size == 20
    assert button.font_weight == 700
    assert button.font_italic
    assert button.color == (255, 255, 255, 255)

    button.state = 1
    hover = button.background.layers[0]
    assert isinstance(hover, RadialGradientLayer)
    assert hover.shape == 'circle'
    assert hover.extent == 'closest-side'
    assert button.background.radius == 8


def test_background_color_sits_under_the_gradient():
    manager = StyleManager()
    manager.parse('label { background: linear-gradient(to bottom, red, blue), white; }')
    from keratin.label import Label
    label = manager.new(Label)('Hi')
    assert isinstance(label.background.layers[0], ColorLayer)
    assert label.background.layers[0].color == (255, 255, 255, 255)
    assert isinstance(label.background.layers[1], GradientLayer)


def test_load_reads_a_css_file(tmp_path: pathlib.Path):
    path = tmp_path / 'theme.css'
    path.write_text('button { color: navy; }\n', encoding='utf-8')
    manager = StyleManager()
    manager.load(path)
    button = manager.new(TextButton)('Save', _noop)
    assert button.color == (0, 0, 128, 255)


_INK = (0x1c, 0x24, 0x30, 255)
_BUTTON = (0xe6, 0xed, 0xf5, 255)
_HOVER = (0xd5, 0xe1, 0xef, 255)
_PRESSED = (0xc2, 0xd2, 0xe4, 255)
_BORDER = (0x9a, 0xad, 0xc2, 255)


def test_load_defaults_styles_labels_buttons_and_entries():
    manager = StyleManager()
    manager.load_defaults()
    label = manager.new(Label)('Hi')
    button = manager.new(TextButton)('Save', _noop)
    entry = manager.new(Entry)('Ada')
    assert label.color == _INK
    assert label.font_family == 'dejavusans'
    assert label.font_size == 18
    assert button.font_size == 18
    assert button.padding == (14, 8)
    assert button.border_width == 1
    assert button.border_color == _BORDER
    assert button.background.radius == 8
    assert isinstance(button.background.layers[0], ColorLayer)
    assert button.background.layers[0].color == _BUTTON
    assert button.color == _INK
    assert entry.color == _INK
    assert entry.font_size == 18
    assert entry.padding == (8, 6)
    assert entry.rect.h >= entry.min_height
    assert entry.min_height >= entry.padding[1] * 2 + 18
    title = manager.new(Label, '.title')('Heading')
    assert title.font_size == 28
    assert title.font_weight == 700
    assert entry.border_width == 1
    assert entry.background.radius == 6
    assert isinstance(entry.background.layers[0], ColorLayer)
    assert entry.background.layers[0].color == (255, 255, 255, 255)

    button.state = BUTTON_HOVER
    assert button.background.layers[0].color == _HOVER
    assert button.background.radius == 8
    assert button.border_width == 1
    button.state = BUTTON_PRESSED
    assert button.background.layers[0].color == _PRESSED
    assert button.background.radius == 8


def test_later_rules_override_defaults():
    manager = StyleManager()
    manager.load_defaults()
    manager.parse('label { color: navy; font-size: 22px; } button { padding: 2px; }')
    button = manager.new(TextButton)('Save', _noop)
    label = manager.new(Label)('Hi')
    assert button.color == (0, 0, 128, 255)
    assert label.color == (0, 0, 128, 255)
    assert label.font_size == 22
    assert button.padding == (2, 2)
    assert button.background.radius == 8


def test_gallery_stylesheet_loads():
    path = pathlib.Path(__file__).parents[1] / 'examples' / 'gallery_styles.css'
    manager = StyleManager()
    manager.load(path)
    button = manager.new(TextButton, '.fancy')('Fancy', _noop)
    layer = button.background.layers[0]
    assert isinstance(layer, RectGradientLayer)
    assert layer.radius == 16
    assert button.background.radius == 16
    button.state = BUTTON_HOVER
    assert button.background.radius == 16
    button.state = BUTTON_PRESSED
    assert button.background.radius == 16


def test_panel_box_sets_rect_limits_and_rates():
    manager = StyleManager()
    manager.parse('''
        widget.panel {
            width: 200px;
            height: 120px;
            min-size: 140px 88px;
            max-size: 360px 200px;
            growth-rate: 1;
            shrink-rate: 1 0;
        }
        widget.panel.adjusted { min-width: 40px; }
    ''')
    from keratin.widget import Widget
    panel = manager.new(Widget, '.panel')()
    assert (panel.rect.x, panel.rect.y, panel.rect.w, panel.rect.h) == (0, 0, 200, 120)
    assert panel.min_size == (140, 88)
    assert panel.max_size == (360, 200)
    assert panel.growth_rate == (1, 1)
    assert panel.shrink_rate == (1, 0)
    adjusted = manager.new(Widget, '.panel.adjusted')()
    assert adjusted.min_size == (40, 88)
    assert adjusted.rect.h == 120


def test_rect_gradient_defaults_to_square_corners():
    manager = StyleManager()
    manager.parse('label { background-image: rect-gradient(white, #e8b848 62%, navy); }')
    from keratin.label import Label
    label = manager.new(Label)('Hi')
    layer = label.background.layers[0]
    assert isinstance(layer, RectGradientLayer)
    assert layer.radius == 0
    assert layer.stops[1].position == 0.62


def test_border_shorthand_and_longhands():
    manager = StyleManager()
    manager.parse('''
        widget.box { border: 3px solid #112233; }
        widget.box.tint { border-color: white; }
        widget.box.gone { border-style: none; }
        widget.box.wide { border-width: 4px 4px; }
    ''')
    from keratin.widget import Widget
    box = manager.new(Widget, '.box')()
    assert box.border_width == 3
    assert box.border_color == (0x11, 0x22, 0x33, 255)
    tinted = manager.new(Widget, '.box.tint')()
    assert tinted.border_width == 3
    assert tinted.border_color == (255, 255, 255, 255)
    gone = manager.new(Widget, '.box.gone')()
    assert gone.border_width == 0
    wide = manager.new(Widget, '.box.wide')()
    assert wide.border_width == 4
    assert wide.border_color == (0x11, 0x22, 0x33, 255)


def test_hover_keeps_border_radius_from_the_base_rule():
    manager = StyleManager()
    manager.parse('''
        button {
            background-color: #2463ba;
            border-radius: 12px;
        }
        button:hover { background-color: #3a7ed6; }
        button.square:hover { border-radius: 0; }
    ''')
    button = manager.new(TextButton)('Save', _noop)
    assert button.background.radius == 12
    button.state = BUTTON_HOVER
    assert button.background.layers[0].color == (0x3a, 0x7e, 0xd6, 255)
    assert button.background.radius == 12
    square = manager.new(TextButton, '.square')('Flat', _noop)
    square.state = BUTTON_HOVER
    assert square.background.radius == 0


def test_border_radius_alone_does_not_replace_the_background():
    manager = StyleManager()
    manager.parse('''
        label { background-color: white; }
        label.pill { border-radius: 10px; }
    ''')
    label = manager.new(Label, '.pill')('Hi')
    assert isinstance(label.background.layers[0], ColorLayer)
    assert label.background.layers[0].color == (255, 255, 255, 255)
    assert label.background.radius == 10


def test_unsupported_css_is_rejected():
    manager = StyleManager()
    try:
        manager.parse('button { margin: 4px; }')
    except ValueError:
        pass
    else:
        raise AssertionError('expected an unsupported property')
    try:
        manager.parse('@media (min-width: 10px) { button { color: red; } }')
    except ValueError:
        pass
    else:
        raise AssertionError('expected an unsupported at-rule')
