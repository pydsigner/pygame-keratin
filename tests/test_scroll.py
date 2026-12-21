import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import fill
from keratin.grid import GridContainer
from keratin.scroll import ScrollContainer
from keratin.slider import Slider
from keratin.widget import Widget

pygame.init()
pygame.display.set_mode((200, 200))


def _box(w: float, h: float, *, focusable: bool = False) -> Widget:
    return Widget(
        rect=pygame.FRect(0, 0, w, h),
        min_size=(w, h),
        max_size=(w, h),
        focusable=focusable,
        background=fill((20, 20, 20)),
    )


def _key(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, scancode=0, unicode='', window=None)


def _click(pos: tuple[float, float]) -> pygame.event.Event:
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=False, window=None)


def test_slider_clamps_steps_and_keys():
    seen = []
    slider = Slider(0, 0, 10, step=1, on_change=seen.append)
    slider.value = 1.6
    assert slider.value == 2
    assert seen == [2]
    slider.value = 2
    assert seen == [2]
    slider.focused = True
    assert slider.on_key(_key(pygame.K_RIGHT), False)
    assert slider.value == 3
    assert slider.on_key(_key(pygame.K_HOME), False)
    assert slider.value == 0
    assert slider.on_key(_key(pygame.K_END), False)
    assert slider.value == 10
    slider.focused = False
    assert not slider.on_key(_key(pygame.K_LEFT), False)


def test_slider_drag_maps_the_pointer():
    slider = Slider(0, 0, 100)
    slider.rect = pygame.FRect(0, 0, 120, 24)
    assert slider.on_mouse_down(_click((60, 12)), False)
    assert slider.value == 50
    assert slider._dragging
    motion = pygame.event.Event(
        pygame.MOUSEMOTION, pos=(200, 12), rel=(0, 0), buttons=(1, 0, 0), window=None,
    )
    slider.on_mouse_move(motion, False)
    assert slider.value == 100
    assert slider.on_mouse_up(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(200, 12), button=1, window=None), False)
    assert not slider._dragging


def test_scroll_stacks_and_clips_hits():
    scroller = ScrollContainer(width=100, height=80, spacing=0, padding=0, bar_size=10)
    boxes = [_box(80, 40, focusable=True) for _ in range(5)]
    for box in boxes:
        scroller.add(box)
    scroller.update(0)
    assert scroller.content_size[1] == 200
    assert scroller.max_scroll_y == 120
    assert scroller._vbar.visible
    assert not scroller._hbar.visible
    assert [child.rect.y for child in boxes] == [0, 40, 80, 120, 160]
    assert scroller.focusable_at((10, 10)) is boxes[0]
    assert scroller.focusable_at((10, 90)) is None

    scroller.scroll_y = 40
    scroller.update(0)
    assert [child.rect.y for child in boxes] == [-40, 0, 40, 80, 120]
    assert scroller.focusable_at((10, 10)) is boxes[1]
    assert scroller._vbar.value == 40
    assert scroller._vbar.thumb_span == 80 / 200

    scroller._vbar.value = 80
    scroller.update(0)
    assert scroller.scroll_y == 80
    assert boxes[0].rect.y == -80
    scroller.draw()


def test_scroll_wheel_and_horizontal_bar():
    scroller = ScrollContainer(width=100, height=80, spacing=0, padding=0, bar_size=10, wheel_step=20)
    scroller.add(_box(300, 40))
    scroller.update(0)
    assert scroller._hbar.visible
    assert not scroller._vbar.visible
    assert scroller.max_scroll_x == 200
    pygame.mouse.set_pos((20, 20))
    wheel = pygame.event.Event(
        pygame.MOUSEWHEEL, x=-1, y=0, precise_x=-1, precise_y=0, window=None,
    )
    assert scroller.handle_event(wheel, False)
    assert scroller.scroll_x == 20
    scroller.update(0)
    assert next(iter(scroller.children)).rect.x == -20


def test_scroll_horizontal_row():
    scroller = ScrollContainer(width=80, height=100, spacing=0, padding=0, bar_size=10, horizontal=True)
    boxes = [_box(40, 80, focusable=True) for _ in range(5)]
    for box in boxes:
        scroller.add(box)
    scroller.update(0)
    assert scroller.content_size[0] == 200
    assert scroller.max_scroll_x == 120
    assert scroller._hbar.visible
    assert not scroller._vbar.visible
    assert [child.rect.x for child in boxes] == [0, 40, 80, 120, 160]
    assert scroller.focusable_at((10, 10)) is boxes[0]
    assert scroller.focusable_at((90, 10)) is None

    scroller.scroll_x = 40
    scroller.update(0)
    assert [child.rect.x for child in boxes] == [-40, 0, 40, 80, 120]
    assert scroller.focusable_at((10, 10)) is boxes[1]
    assert scroller._hbar.value == 40
    assert scroller._hbar.thumb_span == 80 / 200


def test_scroll_horizontal_wheel_follows_the_row():
    scroller = ScrollContainer(width=80, height=100, spacing=0, padding=0, bar_size=10, wheel_step=20, horizontal=True)
    scroller.add(_box(300, 40))
    scroller.update(0)
    assert scroller.max_scroll_x == 220
    assert not scroller._vbar.visible
    pygame.mouse.set_pos((20, 20))
    wheel = pygame.event.Event(
        pygame.MOUSEWHEEL, x=0, y=-1, precise_x=0, precise_y=-1, window=None,
    )
    assert scroller.handle_event(wheel, False)
    assert scroller.scroll_x == 20
    scroller.update(0)
    assert next(iter(scroller.children)).rect.x == -20


def test_scroll_click_outside_is_not_handled():
    scroller = ScrollContainer(width=100, height=80, spacing=0, padding=0)
    scroller.add(_box(80, 40, focusable=True))
    scroller.update(0)
    assert not scroller.handle_event(_click((140, 20)), False)


def test_scroll_horizontal_stretches_height_and_can_switch():
    scroller = ScrollContainer(width=120, height=50, spacing=0, padding=0, bar_size=10, horizontal=True)
    box = Widget(
        rect=pygame.FRect(0, 0, 30, 10),
        min_size=(30, 10),
        max_size=(30, 200),
        background=fill((20, 20, 20)),
    )
    scroller.add(box)
    scroller.update(0)
    assert (box.rect.x, box.rect.y, box.rect.w, box.rect.h) == (0, 0, 30, 50)

    column = ScrollContainer(width=200, height=200, spacing=0, padding=0, bar_size=10)
    first, second = _box(40, 30), _box(40, 30)
    column.add(first)
    column.add(second)
    column.update(0)
    assert (second.rect.x, second.rect.y) == (0, 30)
    column.horizontal = True
    column.update(0)
    assert (second.rect.x, second.rect.y) == (40, 0)


def test_nested_scroll_stretches_children_to_the_parent_assigned_viewport():
    root = GridContainer(width=800, height=600, spacing=0, padding=10, min_size=(800, 600))
    scroller = ScrollContainer(width=100, height=40, spacing=0, padding=0, growth_rate=(1, 1), shrink_rate=(1, 1))
    box = Widget(
        rect=pygame.FRect(0, 0, 40, 20),
        min_size=(40, 20),
        growth_rate=(1, 0),
        shrink_rate=(1, 0),
        background=fill((20, 20, 20)),
    )
    scroller.add(box)
    root.add(scroller, column=0, row=0)
    root.update(0)
    assert (scroller.rect.w, scroller.rect.h) == (780, 580)
    assert box.rect.w == 780
    root.draw()
    root.update(0)
    assert box.rect.w == 780
