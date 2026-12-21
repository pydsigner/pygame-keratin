import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.entry import Entry
from keratin.font import widget_font
from keratin.grid import GridContainer
from keratin.style import StyleManager

pygame.init()
pygame.display.set_mode((200, 200))


def _needed_height(entry: Entry) -> float:
    return widget_font(entry).get_height() + entry.padding[1] * 2


def test_stylesheet_padding_grows_an_entry_to_fit_its_text():
    manager = StyleManager()
    manager.load_defaults()
    entry = manager.new(Entry)('Ada')
    assert entry.padding == (8, 6)
    assert entry.min_height == _needed_height(entry)
    assert entry.rect.h >= _needed_height(entry)
    inner = entry.rect.h - entry.padding[1] * 2
    assert inner >= widget_font(entry).get_height()


def test_later_padding_change_grows_the_field():
    entry = Entry('Ada')
    before = entry.rect.h
    entry.padding = (10, 8)
    assert entry.min_height == _needed_height(entry)
    assert entry.rect.h == _needed_height(entry)
    assert entry.rect.h > before


def test_explicit_min_height_stays_put_when_padding_changes():
    entry = Entry('Ada', min_height=40)
    entry.padding = (8, 6)
    assert entry.min_height == 40
    assert entry.rect.h == 40


def test_scale_keeps_a_natural_entry_around_its_text():
    manager = StyleManager()
    manager.load_defaults()
    entry = manager.new(Entry)('Ada')
    entry.set_scale(1.5)
    assert entry.padding == (12, 9)
    assert entry.min_height == _needed_height(entry)
    assert entry.rect.h == entry.min_height
    inner = entry.rect.h - entry.padding[1] * 2
    assert inner >= widget_font(entry).get_height()


def test_grid_gives_a_styled_entry_enough_row_height():
    manager = StyleManager()
    manager.load_defaults()
    grid = manager.new(GridContainer)(width=240, height=80, font_size=18)
    entry = manager.new(Entry, parent=grid, column=0, row=0)(
        'Ada', growth_rate=(1, 0),
    )
    grid.update(1 / 60)
    assert entry.rect.h >= _needed_height(entry)
    inner = entry.rect.h - entry.padding[1] * 2
    assert inner >= widget_font(entry).get_height()
