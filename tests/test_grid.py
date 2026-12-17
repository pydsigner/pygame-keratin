import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import typing

import pygame

from keratin.background import fill
from keratin.grid import GridContainer, GridLocation
from keratin.widget import ALIGN_LEFT, ALIGN_TOP, Widget

pygame.init()
pygame.display.set_mode((200, 200))


def _box(w: float, h: float, *, max_size: tuple[float, float] | None = None) -> Widget:
    return Widget(
        rect=pygame.FRect(0, 0, w, h),
        min_size=(w, h),
        max_size=max_size or (w, h),
        background=fill((20, 20, 20)),
    )


def test_grid_places_children_by_column_and_row():
    grid = GridContainer(200, 100, spacing=0, padding=0)
    left = _box(40, 20)
    right = _box(30, 20)
    grid.add(left, column=0, row=0)
    grid.add(right, column=1, row=0)
    grid.update(0)
    assert (left.rect.x, left.rect.y, left.rect.w, left.rect.h) == (0, 0, 40, 20)
    assert (right.rect.x, right.rect.y, right.rect.w) == (40, 0, 30)


def test_grid_columnspan_covers_the_cells_and_the_gap():
    grid = GridContainer(200, 80, spacing=10, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
    left = _box(30, 20, max_size=(200, 20))
    right = _box(30, 20, max_size=(200, 20))
    spanned = _box(80, 15, max_size=(200, 15))
    grid.add(left, column=0, row=0)
    grid.add(right, column=1, row=0)
    grid.add(spanned, column=0, row=1, columnspan=2)
    grid.update(0)
    assert (spanned.rect.x, spanned.rect.y, spanned.rect.w) == (0, 30, 80)
    assert (left.rect.w, right.rect.x, right.rect.w) == (35, 45, 35)


def test_grid_rowspan_covers_the_rows_and_the_gap():
    grid = GridContainer(80, 200, spacing=10, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
    top = _box(20, 30, max_size=(20, 200))
    bottom = _box(20, 30, max_size=(20, 200))
    spanned = _box(15, 80, max_size=(15, 200))
    grid.add(top, column=0, row=0)
    grid.add(bottom, column=0, row=1)
    grid.add(spanned, column=1, row=0, rowspan=2)
    grid.update(0)
    assert (spanned.rect.x, spanned.rect.y, spanned.rect.h) == (30, 0, 80)
    assert (top.rect.h, bottom.rect.y, bottom.rect.h) == (35, 45, 35)


def test_grid_gives_grown_space_back_when_the_window_shrinks():
    grid = GridContainer(300, 80, spacing=0, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
    flex = Widget(
        rect=pygame.FRect(0, 0, 40, 20),
        min_size=(40, 20),
        max_size=(400, 80),
        growth_rate=(1, 0),
        shrink_rate=(1, 0),
        background=fill((20, 20, 20)),
    )
    rigid = Widget(
        rect=pygame.FRect(0, 0, 30, 16),
        min_size=(30, 16),
        max_size=(400, 80),
        background=fill((40, 40, 40)),
    )
    grid.add(flex, column=0, row=0)
    grid.add(rigid, column=0, row=1)
    grid.update(0)
    grown = flex.rect.w
    assert grown > 100

    grid.min_size = (90, 80)
    grid.rect = pygame.FRect(0, 0, 90, 80)
    grid.update(0)
    assert grid.rect.w == 90
    assert flex.rect.w == 90
    grid.update(0)
    assert flex.rect.w == 90


def test_grid_rejects_a_missing_or_empty_span():
    grid = GridContainer(40, 40)
    box = _box(10, 10)
    try:
        grid.add(box, **typing.cast(GridLocation, {'column': 0}))
    except TypeError:
        pass
    else:
        raise AssertionError('expected column and row')
    try:
        grid.add(box, column=0, row=0, columnspan=0)
    except ValueError:
        pass
    else:
        raise AssertionError('expected a positive span')
