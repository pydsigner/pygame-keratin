import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import fill
from keratin.button import TextButton
from keratin.container import Container
from keratin.entry import Entry
from keratin.label import Label
from keratin.popup import Popup
from keratin.style import StyleManager
from keratin.widget import Widget

pygame.init()
pygame.display.set_mode((200, 200))


def _down(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=False, window=None)


def _key(key):
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode='', scancode=0, window=None)


def _text(value):
    return pygame.event.Event(pygame.TEXTINPUT, text=value, window=None)


def _center(widget):
    rect = widget.abs_rect
    return (rect.x + rect.w / 2, rect.y + rect.h / 2)


def _page(width=320, height=240):
    return Container(width=width, height=height)


def test_show_places_the_popup_under_its_anchor():
    root = _page()
    anchor = TextButton('Open', lambda _event: None)
    root.add(anchor)
    anchor.pos = (20, 16)
    popup = Popup(Label('Hello'))
    popup.show(anchor)
    assert popup.open
    assert popup.parent is anchor
    assert popup.abs_rect.top >= anchor.abs_rect.bottom
    assert popup.rect.w >= anchor.rect.w


def test_a_click_outside_closes_the_popup_and_escape_does_too():
    chosen = []
    root = _page()
    anchor = TextButton('Open', lambda _event: None)
    root.add(anchor)
    anchor.pos = (16, 16)
    under = TextButton('Go', lambda _event: chosen.append(1))
    root.add(under)
    under.pos = (180, 16)
    popup = Popup(Label('Hello'))
    anchor.hold_popup(popup)
    popup.show(anchor)
    root.handle_event(_down(_center(under)), False)
    assert not popup.open
    assert chosen == []
    popup.show(anchor)
    root.handle_event(_key(pygame.K_ESCAPE), False)
    assert not popup.open


def test_the_popup_is_drawn_above_a_later_sibling():
    root = _page(width=300, height=220)
    root.background = fill((10, 10, 10))
    anchor = TextButton('Open', lambda _event: None)
    root.add(anchor)
    anchor.pos = (20, 16)
    cover = Widget(rect=pygame.FRect(20, 60, 180, 80), background=fill((0, 160, 0)))
    root.add(cover)
    popup = Popup(Label('Hello', (20, 20, 20)))
    popup.show(anchor)
    root.update(1 / 60)
    root.draw()
    dest = popup.abs_rect
    origin = root.abs_rect
    pixel = root.image.get_at((int(dest.x - origin.x + 6), int(dest.y - origin.y + 6)))
    assert (pixel.r, pixel.g, pixel.b) != (0, 160, 0)
    assert pixel.r > 200 and pixel.g > 200 and pixel.b > 200


def test_a_field_inside_the_popup_receives_typed_text():
    root = _page()
    anchor = TextButton('Open', lambda _event: None)
    root.add(anchor)
    anchor.pos = (16, 16)
    field = Entry('', color=(20, 20, 20))
    popup = Popup(field)
    popup.show(anchor)
    root.handle_event(_down(_center(field)), False)
    assert field.focused
    root.handle_event(_text('Hi'), False)
    assert field.text == 'Hi'
    assert popup.open


def test_the_popup_opens_upward_when_the_bottom_is_closer():
    root = _page(height=160)
    anchor = TextButton('Open', lambda _event: None)
    root.add(anchor)
    anchor.pos = (12, 120)
    popup = Popup(Label('Hello'))
    popup.show(anchor)
    assert popup.abs_rect.bottom <= anchor.abs_rect.top + 1


def test_defaults_style_the_popup():
    manager = StyleManager()
    manager.load_defaults()
    popup = manager.new(Popup)(Label('Hello'))
    assert popup.padding == (8, 8)
    assert popup.border_width == 1
    assert popup.background.radius == 6
