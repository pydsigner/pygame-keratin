import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame
import pytest

from keratin.button import BUTTON_HOVER, BUTTON_PRESSED
from keratin.combo import ComboBox
from keratin.container import Container
from keratin.menu import DropDownMenu
from keratin.style import StyleManager

pygame.init()
pygame.display.set_mode((200, 200))


def _down(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=False, window=None)


def _up(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1, touch=False, window=None)


def _key(key, unicode=''):
    return pygame.event.Event(
        pygame.KEYDOWN, key=key, mod=0, unicode=unicode, scancode=0, window=None,
    )


def _text(value):
    return pygame.event.Event(pygame.TEXTINPUT, text=value, window=None)


def _center(widget):
    rect = widget.abs_rect
    return (rect.x + rect.w / 2, rect.y + rect.h / 2)


def _chevron(combo):
    rect = combo.abs_rect
    return (rect.right - combo.padding[0] - 2, rect.centery)


def _tap(root, pos):
    root.handle_event(_down(pos), False)
    root.handle_event(_up(pos), False)


def _page(width=320, height=240):
    return Container(width=width, height=height)


def test_combo_starts_on_the_first_option_and_accepts_free_text():
    changed = []
    combo = ComboBox(['Vanilla', 'Mint'], on_change=changed.append)
    assert combo.text == 'Vanilla'
    assert combo.index == 0
    combo.text = 'Sorbet'
    assert combo.text == 'Sorbet'
    assert combo.index is None
    assert changed == ['Sorbet']


def test_choosing_a_row_sets_the_text_and_reports_the_index():
    chosen = []
    root = _page()
    combo = ComboBox(['Vanilla', 'Chocolate', 'Mint'], on_select=chosen.append)
    root.add(combo)
    combo.pos = (16, 16)
    _tap(root, _chevron(combo))
    assert combo.open
    row = list(combo.popup().children)[2]
    _tap(root, _center(row))
    assert combo.text == 'Mint'
    assert combo.index == 2
    assert not combo.open
    assert chosen == [2]


def test_typing_filters_the_open_list():
    root = _page()
    combo = ComboBox(['Vanilla', 'Chocolate', 'Mint'])
    root.add(combo)
    combo.pos = (16, 16)
    field = next(iter(combo.children))
    field.focused = True
    _tap(root, _chevron(combo))
    assert len(list(combo.popup().children)) == 3
    field.text = ''
    root.handle_event(_text('Mi'), False)
    assert combo.text == 'Mi'
    rows = [row.text for row in combo.popup().children]
    assert rows == ['Mint']


def test_keys_open_the_list_commit_a_row_and_escape_keeps_the_text():
    root = _page()
    combo = ComboBox(['Vanilla', 'Chocolate', 'Mint'])
    root.add(combo)
    combo.pos = (16, 16)
    next(iter(combo.children)).focused = True
    root.handle_event(_key(pygame.K_DOWN), False)
    assert combo.open
    root.handle_event(_key(pygame.K_DOWN), False)
    root.handle_event(_key(pygame.K_RETURN), False)
    assert combo.text == 'Chocolate'
    assert not combo.open
    root.handle_event(_key(pygame.K_DOWN), False)
    root.handle_event(_key(pygame.K_ESCAPE), False)
    assert not combo.open
    assert combo.text == 'Chocolate'


def test_opening_a_combo_closes_an_open_menu():
    root = _page(height=280)
    menu = DropDownMenu(['Small', 'Large'])
    combo = ComboBox(['Vanilla', 'Mint'])
    root.add(menu)
    root.add(combo)
    menu.pos = (16, 16)
    combo.pos = (16, 140)
    _tap(root, _center(menu))
    assert menu.open
    _tap(root, _chevron(combo))
    assert combo.open
    assert not menu.open


def test_bad_options_and_index_are_rejected():
    with pytest.raises(TypeError):
        ComboBox('Mint')
    with pytest.raises(IndexError):
        ComboBox(['Mint'], index=3)
    combo = ComboBox(['Mint'])
    with pytest.raises(IndexError):
        combo.index = 4


def test_defaults_style_the_combo_and_its_field():
    manager = StyleManager()
    manager.load_defaults()
    combo = manager.new(ComboBox)(['Vanilla', 'Mint'], index=1)
    field = next(iter(combo.children))
    assert combo.text == 'Mint'
    assert combo.font_size == 18
    assert combo.padding == (8, 6)
    assert combo.border_width == 1
    assert combo.background.radius == 6
    assert field.border_width == 0
    assert field.padding == (0, 0)
    assert field.background.layers[0].color[3] == 0
    combo.state = BUTTON_HOVER
    assert combo.background.layers[0].color == (0xe6, 0xed, 0xf5, 255)
    combo.open = True
    assert combo.state == BUTTON_PRESSED
    row = next(iter(combo.popup().children))
    assert row.border_width == 0
