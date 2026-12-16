import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import (
    Background,
    ColorLayer,
    GradientLayer,
    ImageLayer,
    RadialGradientLayer,
    RectGradientLayer,
)
from keratin.button import Button, ButtonContainer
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
    root = Container(120, 60, outline_width=2, outline_color=(0, 0, 0), font_size=18)
    label = Label('Hi', (255, 255, 255))
    plain_width = label.text_image.get_width()
    root.add(label)
    assert label.outline_width == 2
    assert label.text_image.get_width() >= plain_width + 4

    box = Widget(rect=pygame.FRect(0, 0, 30, 12))
    host = ButtonContainer(box, lambda _event: None)
    assert box in host.children
    button = Button('Go', lambda _event: None)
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
