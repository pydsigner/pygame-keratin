import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame
import pytest

from keratin.background import fill
from keratin.button import BUTTON_HOVER, BUTTON_NORMAL, BUTTON_PRESSED, TextButton
from keratin.container import Container
from keratin.font import widget_font
from keratin.grid import GridContainer
from keratin.menu import DropDownMenu
from keratin.style import StyleManager
from keratin.widget import Widget

pygame.init()
pygame.display.set_mode((200, 200))


def _down(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=False, window=None)


def _up(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1, touch=False, window=None)


def _move(pos):
    return pygame.event.Event(
        pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0), touch=False, window=None,
    )


def _key(key, unicode=''):
    return pygame.event.Event(
        pygame.KEYDOWN, key=key, mod=0, unicode=unicode, scancode=0, window=None,
    )


def _center(widget):
    rect = widget.abs_rect
    return (rect.x + rect.w / 2, rect.y + rect.h / 2)


def _tap(root, pos):
    root.handle_event(_down(pos), False)
    root.handle_event(_up(pos), False)


def _page(width=320, height=240):
    return Container(width=width, height=height)


def test_closed_menu_fits_the_longest_option():
    menu = DropDownMenu(['S', 'Extra Large'], index=0)
    font = widget_font(next(iter(menu.children)))
    assert menu.value == 'S'
    assert next(iter(menu.children)).text == 'S'
    assert menu.rect.w >= font.size('Extra Large')[0] + menu.padding[0] * 2
    assert menu.rect.h >= font.get_height()


def test_choosing_a_row_reports_the_index_and_closes():
    chosen = []
    root = _page()
    menu = DropDownMenu(['Small', 'Medium', 'Large'], on_select=chosen.append)
    root.add(menu)
    menu.pos = (16, 20)
    _tap(root, _center(menu))
    assert menu.open
    row = list(menu.popup().children)[1]
    _tap(root, _center(row))
    assert menu.index == 1
    assert menu.value == 'Medium'
    assert not menu.open
    assert chosen == [1]


def test_the_same_index_does_not_call_on_select():
    chosen = []
    menu = DropDownMenu(['A', 'B'], index=0, on_select=chosen.append)
    menu.index = 0
    assert chosen == []
    menu.index = 1
    assert chosen == [1]
    menu.value = 'A'
    assert chosen == [1, 0]


def test_click_outside_closes_without_pressing_the_widget_under_the_pointer():
    chosen = []
    root = _page()
    menu = DropDownMenu(['A', 'B'], on_select=chosen.append)
    root.add(menu)
    menu.pos = (16, 16)
    button = TextButton('Go', lambda _event: chosen.append(-1))
    root.add(button)
    button.pos = (180, 16)
    _tap(root, _center(menu))
    assert menu.open
    root.handle_event(_down(_center(button)), False)
    assert not menu.open
    assert menu.index == 0
    assert chosen == []


def test_opening_one_menu_closes_another():
    root = _page(height=280)
    first = DropDownMenu(['A', 'B'])
    second = DropDownMenu(['C', 'D'])
    root.add(first)
    root.add(second)
    first.pos = (16, 16)
    second.pos = (16, 140)
    _tap(root, _center(first))
    assert first.open
    _tap(root, _center(second))
    assert second.open
    assert not first.open


def test_keys_move_the_selection_and_escape_closes():
    chosen = []
    root = _page()
    menu = DropDownMenu(['Alpha', 'Beta', 'Gamma'], on_select=chosen.append)
    root.add(menu)
    menu.pos = (16, 20)
    menu.focused = True
    root.handle_event(_key(pygame.K_DOWN), False)
    assert menu.index == 1
    assert not menu.open
    root.handle_event(_key(pygame.K_RETURN), False)
    assert menu.open
    root.handle_event(_key(pygame.K_DOWN), False)
    root.handle_event(_key(pygame.K_RETURN), False)
    assert menu.index == 2
    assert menu.value == 'Gamma'
    assert not menu.open
    assert chosen == [1, 2]
    root.handle_event(_key(pygame.K_SPACE), False)
    assert menu.open
    root.handle_event(_key(pygame.K_ESCAPE), False)
    assert not menu.open
    assert menu.index == 2


def test_a_letter_jumps_to_the_next_matching_option():
    menu = DropDownMenu(['Alpha', 'Beta', 'Gamma', 'Amber'])
    menu.focused = True
    menu.handle_event(_key(pygame.K_b, 'b'), False)
    assert menu.value == 'Beta'
    menu.handle_event(_key(pygame.K_a, 'a'), False)
    assert menu.value == 'Amber'
    menu.handle_event(_key(pygame.K_a, 'a'), False)
    assert menu.value == 'Alpha'


def test_the_list_opens_upward_when_the_bottom_is_closer():
    root = _page(height=180)
    menu = DropDownMenu(['One', 'Two', 'Three', 'Four', 'Five'])
    root.add(menu)
    menu.pos = (10, 140)
    root.handle_event(_down(_center(menu)), False)
    popup = menu.popup()
    assert popup is not None
    assert popup.abs_rect.bottom <= menu.abs_rect.top + 1


def test_highlight_scrolls_a_long_list_into_view():
    root = _page(width=220, height=150)
    menu = DropDownMenu([f'Row {index}' for index in range(12)])
    root.add(menu)
    menu.pos = (8, 8)
    menu.focused = True
    root.handle_event(_key(pygame.K_RETURN), False)
    popup = menu.popup()
    assert popup.rect.h < popup.content_size[1]
    for _ in range(11):
        root.handle_event(_key(pygame.K_DOWN), False)
    assert popup.scroll_y > 0
    assert menu.open
    assert menu.index == 0


def test_the_open_list_is_drawn_above_a_later_sibling():
    root = _page(width=300, height=220)
    root.background = fill((10, 10, 10))
    menu = DropDownMenu(['One', 'Two', 'Three'])
    root.add(menu)
    menu.pos = (20, 16)
    cover = Widget(rect=pygame.FRect(20, 60, 180, 100), background=fill((0, 160, 0)))
    root.add(cover)
    root.handle_event(_down(_center(menu)), False)
    root.update(1 / 60)
    root.draw()
    popup = menu.popup()
    origin = root.abs_rect
    dest = popup.abs_rect
    # Inside the first row's left padding, clear of the option text. That face
    # is the pressed selection, #c2d2e4.
    pixel = root.image.get_at((int(dest.x - origin.x + 6), int(dest.y - origin.y + 8)))
    assert (pixel.r, pixel.g, pixel.b) not in {(0, 160, 0), (10, 10, 10)}
    assert pixel.r > 180 and pixel.g > 200 and pixel.b > 200


def test_hover_and_pressed_follow_the_pointer_and_the_open_list():
    root = _page()
    menu = DropDownMenu(['A', 'B'])
    root.add(menu)
    menu.pos = (20, 20)
    root.handle_event(_move(_center(menu)), False)
    assert menu.state == BUTTON_HOVER
    root.handle_event(_move((1, 1)), False)
    assert menu.state == BUTTON_NORMAL
    root.handle_event(_down(_center(menu)), False)
    assert menu.open
    assert menu.state == BUTTON_PRESSED


def test_grid_gives_the_closed_menu_its_row():
    grid = GridContainer(width=280, height=64)
    menu = DropDownMenu(['Small', 'Extra Large'], growth_rate=(1, 0))
    grid.add(menu, column=0, row=0)
    grid.update(1 / 60)
    assert menu.rect.w > menu.min_width
    assert menu.rect.h >= menu.min_height


def test_options_value_and_empty_menu():
    menu = DropDownMenu(['A', 'B', 'C'], index=2)
    menu.options = ['Z']
    assert menu.index == 0
    assert menu.value == 'Z'
    menu.options = []
    assert menu.value is None
    menu.open = True
    assert not menu.open
    with pytest.raises(IndexError):
        menu.index = 1
    with pytest.raises(IndexError):
        DropDownMenu(['A'], index=2)
    with pytest.raises(TypeError):
        DropDownMenu('ABC')
    with pytest.raises(ValueError):
        menu.value = 'missing'


def test_defaults_style_the_menu_and_its_rows():
    manager = StyleManager()
    manager.load_defaults()
    menu = manager.new(DropDownMenu)(['Small', 'Medium'], index=1)
    assert menu.font_size == 18
    assert menu.font_family == 'dejavusans'
    assert menu.color == (0x1c, 0x24, 0x30, 255)
    assert menu.padding == (8, 6)
    assert menu.border_width == 1
    assert menu.background.radius == 6
    assert menu.value == 'Medium'
    menu.state = BUTTON_HOVER
    assert menu.background.layers[0].color == (0xe6, 0xed, 0xf5, 255)
    menu.open = True
    row = next(iter(menu.popup().children))
    assert row.border_width == 0
    assert row.background.layers[0].color == (255, 255, 255, 255)
    row.state = BUTTON_HOVER
    assert row.background.layers[0].color == (0xd5, 0xe1, 0xef, 255)
    assert row.border_width == 0
