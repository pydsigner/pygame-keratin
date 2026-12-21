import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import (
    Background,
    ColorLayer,
    ColorStop,
    GradientLayer,
    ImageLayer,
    Layer,
    RadialGradientLayer,
    RectGradientLayer,
)
from keratin.button import (
    BUTTON_HOVER,
    BUTTON_NORMAL,
    BUTTON_PRESSED,
    Button,
    TextButton,
)
from keratin.container import Container
from keratin.entry import Entry
from keratin.font import pygame_font, render_text
from keratin.label import Label
from keratin.widget import Widget

pygame.init()
pygame.display.set_mode((200, 200))


def test_color_and_radius_follow_the_rect():
    widget = Widget(
        rect=pygame.FRect(0, 0, 40, 40),
        background=Background(ColorLayer((255, 0, 0, 255)), radius=12),
    )
    widget.draw()
    assert widget.image.get_at((0, 0)).a == 0
    assert widget.image.get_at((20, 20))[:3] == (255, 0, 0)
    widget.rect = pygame.FRect(0, 0, 20, 20)
    widget.draw()
    assert widget.image.get_size() == (20, 20)
    assert widget.image.get_at((10, 10)).a == 255


def test_border_follows_the_rounded_corner():
    widget = Widget(
        rect=pygame.FRect(0, 0, 40, 40),
        background=Background(ColorLayer((255, 0, 0, 255)), radius=12),
        border_width=3,
        border_color=(255, 255, 255),
    )
    widget.draw()
    assert widget.image.get_at((0, 0)).a == 0
    assert widget.image.get_at((20, 1))[:3] == (255, 255, 255)
    assert widget.image.get_at((20, 20))[:3] == (255, 0, 0)


def test_rounded_button_ignores_the_cut_corner():
    clicks: list[pygame.event.Event] = []
    face = Background(ColorLayer((0, 0, 255, 255)), radius=16)
    button = TextButton(
        'Go',
        clicks.append,
        backgrounds={BUTTON_NORMAL: face, BUTTON_HOVER: face, BUTTON_PRESSED: face},
    )
    button.rect = pygame.FRect(0, 0, 40, 40)

    button.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(1, 1)), False)
    assert button.state == BUTTON_NORMAL
    button.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(20, 20)), False)
    assert button.state == BUTTON_HOVER

    button.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(1, 1), button=1), False)
    assert button.state != BUTTON_PRESSED
    button.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(20, 20), button=1), False)
    assert button.state == BUTTON_PRESSED
    button.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(1, 1), button=1), False)
    assert clicks == []
    assert button.state == BUTTON_NORMAL

    button.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(20, 20), button=1), False)
    button.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(20, 20), button=1), False)
    assert len(clicks) == 1
    assert button.state == BUTTON_HOVER


def test_vertical_gradient_tracks_the_rect_height():
    widget = Widget(
        rect=pygame.FRect(0, 0, 8, 30),
        background=Background(GradientLayer((0, 0, 0, 255), (255, 255, 255, 255))),
    )
    widget.draw()
    assert widget.image.get_at((4, 0)).r < 20
    assert widget.image.get_at((4, 29)).r > 230
    widget.rect = pygame.FRect(0, 0, 8, 50)
    widget.draw()
    assert widget.image.get_at((4, 49)).r > 230


def test_image_mask_hides_the_color_outside_the_image():
    image = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.circle(image, (255, 255, 255, 255), (20, 20), 8)
    widget = Widget(
        rect=pygame.FRect(0, 0, 40, 40),
        background=Background(
            ColorLayer((0, 0, 255, 255)),
            ImageLayer(image, mask=True),
        ),
    )
    widget.draw()
    assert widget.image.get_at((0, 0)).a == 0
    assert widget.image.get_at((20, 20)).a == 255


def test_outline_grows_the_text_and_weight_selects_bold():
    plain = render_text(pygame_font('dejavusans', 18, 400, False), 'Hi', (255, 255, 255))
    stroked = render_text(
        pygame_font('dejavusans', 18, 400, False),
        'Hi',
        (255, 255, 255),
        outline_color=(0, 0, 0),
        outline_width=2,
    )
    assert stroked.get_width() >= plain.get_width() + 4
    assert stroked.get_height() >= plain.get_height() + 4
    assert pygame_font('dejavusans', 18, 700, True).get_bold()
    assert pygame_font('dejavusans', 18, 700, True).get_italic()
    assert not pygame_font('dejavusans', 18, 400, False).get_bold()


def test_label_inherits_outline_and_button_container_holds_a_widget():
    root = Container(width=120, height=60, outline_width=2, outline_color=(0, 0, 0), font_size=18)
    label = Label('Hi', (255, 255, 255))
    plain_width = label.text_image.get_width()
    root.add(label)
    assert label.outline_width == 2
    assert label.text_image.get_width() >= plain_width + 4

    box = Widget(rect=pygame.FRect(0, 0, 30, 12))
    host = Button(box, lambda _event: None)
    assert box in host.children
    button = TextButton('Go', lambda _event: None)
    assert button.text == 'Go'
    field = Entry('Ada')
    root.add(field)
    assert field.font_size == 18
    root.font_weight = 700
    assert field.font_weight == 700


def _paint(layer, size: tuple[int, int]) -> pygame.Surface:
    widget = Widget(rect=pygame.FRect(0, 0, *size), background=Background(layer))
    widget.draw()
    return widget.image


def test_color_stops_place_omitted_positions_evenly():
    layer = GradientLayer('red', 'green', ColorStop('blue', 1), direction='to right')
    assert layer.stops[1].position == 0.5
    assert layer.direction == 90
    image = _paint(GradientLayer((255, 0, 0), ColorStop((0, 255, 0), 0.5), (0, 0, 255), direction=90), (11, 1))
    assert image.get_at((5, 0))[:3] == (0, 255, 0)
    assert image.get_at((0, 0))[0] > 200
    assert image.get_at((10, 0))[2] > 200
    corner = _paint(GradientLayer((255, 0, 0), (0, 0, 255), direction='to top right'), (21, 21))
    assert corner.get_at((0, 20))[0] > corner.get_at((20, 0))[0]


def test_a_custom_layer_paints_itself():
    class Flag(Layer):
        def copy(self):
            return Flag()

        def paint(self, target, _size, _cache):
            target.fill((0, 180, 40, 255))

    image = _paint(Flag(), (12, 8))
    assert image.get_at((1, 1))[:3] == (0, 180, 40)
    assert Flag().copy() != ColorLayer((0, 180, 40))


def test_radial_gradient_is_start_at_the_center_and_end_in_the_corners():
    image = _paint(RadialGradientLayer((255, 0, 0), (0, 0, 255)), (31, 31))
    assert image.get_at((15, 15))[:3] == (255, 0, 0)
    assert image.get_at((0, 0))[:3] == (0, 0, 255)
    wide = _paint(RadialGradientLayer((255, 0, 0), (0, 0, 255)), (41, 21))
    assert wide.get_at((20, 10))[:3] == (255, 0, 0)
    assert wide.get_at((20, 0))[2] > wide.get_at((20, 10))[2]


def test_rounded_rect_gradient_follows_the_corner_radius():
    square = RectGradientLayer((255, 0, 0), (0, 0, 255), radius=0)
    image = _paint(square, (31, 31))
    assert image.get_at((15, 15))[:3] == (255, 0, 0)
    assert image.get_at((15, 0))[2] > image.get_at((15, 15))[2]
    assert square.copy() == square
    assert square != RectGradientLayer((255, 0, 0), (0, 0, 255), radius=8)

    rounded = _paint(RectGradientLayer((255, 0, 0), (0, 0, 255), radius=16), (31, 31))
    assert rounded.get_at((15, 15))[:3] == (255, 0, 0)
    assert rounded.get_at((0, 0))[:3] == (0, 0, 255)
