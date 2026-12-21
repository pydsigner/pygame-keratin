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
    grid = GridContainer(width=200, height=100, spacing=0, padding=0)
    left = _box(40, 20)
    right = _box(30, 20)
    grid.add(left, column=0, row=0)
    grid.add(right, column=1, row=0)
    grid.update(0)
    assert (left.rect.x, left.rect.y, left.rect.w, left.rect.h) == (0, 0, 40, 20)
    assert (right.rect.x, right.rect.y, right.rect.w) == (40, 0, 30)


def test_grid_columnspan_covers_the_cells_and_the_gap():
    grid = GridContainer(width=200, height=80, spacing=10, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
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
    grid = GridContainer(width=80, height=200, spacing=10, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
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
    grid = GridContainer(width=300, height=80, spacing=0, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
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


def test_nested_grid_lays_out_at_the_size_the_parent_assigns():
    root = GridContainer(width=800, height=600, spacing=0, padding=10, min_size=(800, 600))
    child = GridContainer(
        width=1, height=1, spacing=0, padding=8,
        growth_rate=(1, 1), shrink_rate=(1, 1),
    )
    inner = Widget(
        rect=pygame.FRect(0, 0, 20, 20),
        min_size=(20, 20),
        growth_rate=(1, 1),
        shrink_rate=(1, 1),
        background=fill((20, 20, 20)),
    )
    child.add(inner, column=0, row=0)
    root.add(child, column=0, row=0)
    root.update(0)
    assert (child.rect.w, child.rect.h) == (780, 580)
    assert (inner.rect.w, inner.rect.h) == (764, 564)
    root.draw()
    root.update(0)
    assert (child.rect.w, child.rect.h) == (780, 580)
    assert (inner.rect.w, inner.rect.h) == (764, 564)


def test_three_level_grid_settles_in_one_update():
    root = GridContainer(width=800, height=600, spacing=0, padding=10, min_size=(800, 600))
    mid = GridContainer(width=1, height=1, spacing=0, padding=8, growth_rate=(1, 1), shrink_rate=(1, 1))
    leaf = GridContainer(width=1, height=1, spacing=0, padding=4, growth_rate=(1, 1), shrink_rate=(1, 1))
    inner = Widget(
        rect=pygame.FRect(0, 0, 20, 20),
        min_size=(20, 20),
        growth_rate=(1, 1),
        shrink_rate=(1, 1),
        background=fill((20, 20, 20)),
    )
    leaf.add(inner, column=0, row=0)
    mid.add(leaf, column=0, row=0)
    root.add(mid, column=0, row=0)
    root.update(0)
    assert (mid.rect.w, mid.rect.h) == (780, 580)
    assert (leaf.rect.w, leaf.rect.h) == (764, 564)
    assert (inner.rect.w, inner.rect.h) == (756, 556)


def test_nested_grid_keeps_the_parent_assigned_size():
    root = GridContainer(width=400, height=200, spacing=0, padding=0, min_size=(400, 200))
    child = GridContainer(width=40, height=20, spacing=0, padding=0, growth_rate=(1, 1), shrink_rate=(1, 1))
    inner = _box(40, 20)
    child.add(inner, column=0, row=0)
    root.add(child, column=0, row=0)
    root.update(0)
    assert (child.rect.w, child.rect.h) == (400, 200)
    assert (inner.rect.w, inner.rect.h) == (40, 20)
    root.draw()
    root.update(0)
    assert (child.rect.w, child.rect.h) == (400, 200)


def test_grid_sizes_itself_without_an_initial_rect():
    grid = GridContainer(spacing=0, padding=0, h_align=ALIGN_LEFT, v_align=ALIGN_TOP)
    child = _box(40, 20)
    grid.add(child, column=0, row=0)
    grid.update(0)
    assert (grid.rect.w, grid.rect.h) == (40, 20)
    assert (child.rect.x, child.rect.y, child.rect.w, child.rect.h) == (0, 0, 40, 20)
    sized = GridContainer(rect=pygame.FRect(8, 6, 80, 40), spacing=0, padding=0)
    assert (sized.rect.x, sized.rect.y, sized.rect.w, sized.rect.h) == (8, 6, 80, 40)
    placed = GridContainer(x=4, y=2, width=50, height=30, spacing=0, padding=0)
    assert (placed.x, placed.y, placed.width, placed.height) == (4, 2, 50, 30)
    placed.x = 9
    assert placed.rect.x == 9
    assert placed.width == 50
    boxed = Widget(pos=(3, 5), size=(40, 20), padding=(8, 4), padding_x=2)
    assert boxed.pos == (3, 5)
    assert boxed.size == (40, 20)
    assert boxed.padding == (2, 4)
    assert boxed.padding_y == 4
    boxed.pos = (7, 8)
    boxed.size = (12, 6)
    boxed.padding_y = 1
    boxed.growth_rate = (1, 0)
    boxed.growth_rate_y = 2
    boxed.shrink_rate_x = 3
    assert boxed.pos == (7, 8)
    assert boxed.size == (12, 6)
    assert boxed.padding == (2, 1)
    assert boxed.inner_rect.w == 8
    assert boxed.growth_rate == (1, 2)
    assert boxed.shrink_rate_x == 3
    assert boxed.shrink_rate_y == 0


def test_grid_rejects_a_missing_or_empty_span():
    grid = GridContainer(width=40, height=40)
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
