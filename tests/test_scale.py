import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.button import BUTTON_HOVER, TextButton
from keratin.label import Label
from keratin.pack import PackContainer
from keratin.style import StyleManager
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT

pygame.init()
pygame.display.set_mode((200, 200))


def _noop(_event):
    return None


def test_scale_resizes_fonts_and_keeps_stylesheet_padding_on_restyle():
    manager = StyleManager()
    manager.parse('button { padding: 4px 10px; border-radius: 6px; border-width: 1px; }')
    bar = PackContainer(width=200, height=48, font_size=24, spacing=20, padding=(20, 0))
    button = TextButton('Pause', _noop)
    bar.add(button, x=ALIGN_LEFT, y=ALIGN_CENTER)
    bar.style_manager = manager

    bar.set_scale(1.5)

    assert bar.font_size == 36
    assert bar.spacing == 30
    assert bar.padding == (30, 0)
    assert button.padding == (15, 6)
    assert button.border_width == 2
    assert button.background.radius == 9
    assert button.font_size == 36

    button.state = BUTTON_HOVER
    assert button.padding == (15, 6)
    assert button.background.radius == 9
    assert button.font_size == 36


def test_rescaling_a_label_keeps_its_box_around_the_text():
    bar = PackContainer(width=400, height=48, font_size=24)
    label = Label('Strength Remaining: 10')
    bar.add(label, x=ALIGN_LEFT, y=ALIGN_CENTER)
    bar.set_scale(2.0)
    wide = label.rect.w
    tall = label.rect.h
    assert wide == label.text_image.get_width()
    assert tall == label.text_image.get_height()

    bar.set_scale(1.2)
    assert label.font_size == 29
    assert label.rect.w == label.text_image.get_width()
    assert label.rect.h == label.text_image.get_height()
    assert label.rect.w < wide
    assert label.rect.h < tall

    bar.set_scale(2.0)
    assert label.rect.w == label.text_image.get_width()
    assert label.rect.h == label.text_image.get_height()
    assert label.rect.w == wide
    assert label.rect.h == tall


def test_scaled_multiline_label_keeps_its_wrap_width():
    label = Label('HP: 20/20\nBLK: 0', max_size=(192, 192), padding=4, font_size=16)
    label.rect = label.rect.copy()
    label.rect = pygame.FRect(0, 0, 120, label.rect.h)
    wide = label.rect.w
    label.set_scale(1.5)
    assert label.font_size == 24
    assert label.rect.w > wide
    assert label.text_image.get_width() > 40
