import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import fill
from keratin.pack import FILL_X, FILL_Y, PackContainer
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, ALIGN_TOP, Widget

pygame.init()
pygame.display.set_mode((200, 200))


def _box(w: float, h: float, *, max_size: tuple[float, float] | None = None) -> Widget:
    return Widget(
        rect=pygame.FRect(0, 0, w, h),
        min_size=(w, h),
        max_size=max_size or (w, h),
        background=fill((20, 20, 20)),
    )


def test_pack_edges_place_children_without_resizing_them():
    pack = PackContainer(width=100, height=100, spacing=0, padding=0)
    first = _box(10, 10)
    second = _box(20, 20)
    pack.add(first, x=ALIGN_LEFT, y=ALIGN_TOP)
    pack.add(second, x=ALIGN_LEFT, y=ALIGN_TOP)
    pack.update(0)
    assert (first.rect.x, first.rect.y, first.rect.w, first.rect.h) == (0, 0, 10, 10)
    assert (second.rect.x, second.rect.y, second.rect.w, second.rect.h) == (10, 10, 20, 20)


def test_pack_expand_and_fill_share_leftover_width():
    pack = PackContainer(width=100, height=40, spacing=0, padding=0)
    first = _box(10, 10, max_size=(100, 10))
    second = _box(10, 10, max_size=(100, 10))
    pack.add(first, x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_X, expand=True)
    pack.add(second, x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_X, expand=True)
    pack.update(0)
    assert (first.rect.x, first.rect.w) == (0, 50)
    assert (second.rect.x, second.rect.w) == (50, 50)
    pack.update(0)
    assert (first.rect.w, second.rect.w) == (50, 50)


def test_pack_fill_on_a_centered_axis_uses_the_open_space():
    pack = PackContainer(width=100, height=40, spacing=0, padding=0)
    box = _box(10, 10, max_size=(10, 100))
    pack.add(box, x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_Y)
    pack.update(0)
    assert (box.rect.x, box.rect.w, box.rect.y, box.rect.h) == (0, 10, 0, 40)


def test_pack_fill_shrinks_when_the_container_shrinks():
    pack = PackContainer(width=100, height=40, spacing=0, padding=0)
    box = _box(10, 10, max_size=(100, 10))
    pack.add(box, x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_X, expand=True)
    pack.update(0)
    assert box.rect.w == 100
    pack.rect = pygame.FRect(0, 0, 60, 40)
    pack.update(0)
    assert box.rect.w == 60
