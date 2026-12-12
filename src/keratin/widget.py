import typing

import pygame

if typing.TYPE_CHECKING:
    from .container import Container

_max_widget_size = 2**16 - 1


DIRTY_NONE = 0
DIRTY_CONTENT = 1
DIRTY_LAYOUT = 2
DirtyFlag = typing.Literal[0, 1, 2]

ALIGN_TOP = 'TOP'
ALIGN_CENTER = 'CENTER'
ALIGN_BOTTOM = 'BOTTOM'
ALIGN_LEFT = 'LEFT'
ALIGN_RIGHT = 'RIGHT'
AlignHorizontal = typing.Literal['LEFT', 'CENTER', 'RIGHT']
AlignVertical = typing.Literal['TOP', 'CENTER', 'BOTTOM']


class Widget:
    image: pygame.Surface

    def __init__(self,
                 *,
                 visible: bool = True,
                 padding: float | tuple[float, float] = 0,
                 rect: pygame.FRect | None = None,
                 bg_color: pygame.typing.ColorLike = (0, 0, 0, 0),
                 bg_image: pygame.Surface | None = None,
                 growth_rate: float | tuple[float, float] = 0.0,
                 shrink_rate: float | tuple[float, float] = 0.0,
                 min_size: tuple[float, float] = (0, 0),
                 max_size: tuple[float, float] = (_max_widget_size, _max_widget_size)):
        self._parent = None
        self._dirty = DIRTY_LAYOUT
        self._visible = visible
        self.padding = padding
        if rect:
            self.rect = rect
        self.bg_color = bg_color
        self.bg_image = bg_image
        self.growth_rate = growth_rate
        self.shrink_rate = shrink_rate
        self.min_size = min_size
        self.max_size = max_size
        self.event_handlers: dict[int, typing.Callable[[pygame.event.Event, bool], bool]] = {}

    @property
    def padding(self) -> tuple[float, float]:
        return self._padding
    @padding.setter
    def padding(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._padding = (value, value)
        else:
            self._padding = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def growth_rate(self) -> tuple[float, float]:
        return self._growth_rate
    @growth_rate.setter
    def growth_rate(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._growth_rate = (value, value)
        else:
            self._growth_rate = value
        self.dirty = DIRTY_LAYOUT

    @property
    def shrink_rate(self) -> tuple[float, float]:
        return self._shrink_rate
    @shrink_rate.setter
    def shrink_rate(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._shrink_rate = (value, value)
        else:
            self._shrink_rate = value
        self.dirty = DIRTY_LAYOUT

    @property
    def min_width(self) -> float:
        return self.min_size[0]
    @min_width.setter
    def min_width(self, value: float):
        self.min_size = (value, self.min_size[1])

    @property
    def min_height(self) -> float:
        return self.min_size[1]
    @min_height.setter
    def min_height(self, value: float):
        self.min_size = (self.min_size[0], value)

    @property
    def max_width(self) -> float:
        return self.max_size[0]
    @max_width.setter
    def max_width(self, value: float):
        self.max_size = (value, self.max_size[1])

    @property
    def max_height(self) -> float:
        return self.max_size[1]
    @max_height.setter
    def max_height(self, value: float):
        self.max_size = (self.max_size[0], value)

    @property
    def min_size(self) -> tuple[float, float]:
        return self._min_size
    @min_size.setter
    def min_size(self, value: tuple[float, float]):
        self._min_size = value
        self.dirty = DIRTY_LAYOUT

    @property
    def max_size(self) -> tuple[float, float]:
        return self._max_size
    @max_size.setter
    def max_size(self, value: tuple[float, float]):
        self._max_size = value
        self.dirty = DIRTY_LAYOUT

    @property
    def rect(self) -> pygame.FRect:
        return self._rect
    @rect.setter
    def rect(self, value: pygame.FRect):
        old_rect = getattr(self, '_rect', None)
        self._rect = value
        self.inner_rect = value.inflate(self.padding[0] * -2, self.padding[1] * -2)
        if old_rect is None or self._rect.size != old_rect.size:
            self.dirty = DIRTY_LAYOUT
            self.on_resize(old_rect, self._rect)

    @property
    def abs_rect(self):
        if self.parent:
            _p = self.parent.abs_rect
            return self.rect.move(_p.x, _p.y)
        else:
            return self.rect

    @property
    def parent(self) -> 'Container[typing.Any] | None':
        return self._parent
    @parent.setter
    def parent(self, value: 'Container[typing.Any] | None'):
        if self._parent is not None:
            self._parent.dirty = DIRTY_LAYOUT
        if value is not None:
            value.dirty = DIRTY_LAYOUT
        self._parent = value

    @property
    def bg_color(self) -> pygame.typing.ColorLike:
        return self._bg_color
    @bg_color.setter
    def bg_color(self, value: pygame.typing.ColorLike):
        self._bg_color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def bg_image(self) -> pygame.Surface | None:
        return self._bg_image
    @bg_image.setter
    def bg_image(self, value: pygame.Surface | None):
        self._bg_image = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def visible(self) -> bool:
        return self._visible
    @visible.setter
    def visible(self, value: bool):
        self._visible = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)
        if not value:
            self.image.fill((0, 0, 0, 0))

    @property
    def dirty(self) -> DirtyFlag:
        return self._dirty
    @dirty.setter
    def dirty(self, value: DirtyFlag):
        self._dirty: DirtyFlag = value
        if self.parent:
            self.parent.dirty = max(self.parent.dirty, value)

    def draw(self):
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        self.image.fill(self.bg_color)
        if self.bg_image:
            self.image.blit(self.bg_image, (0, 0))
        self.dirty = DIRTY_NONE

    def update(self, dt: float):
        ...

    def on_resize(self, old_rect: pygame.FRect | None, new_rect: pygame.FRect):
        self.image = pygame.Surface(new_rect.size, pygame.SRCALPHA)

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        if not self.visible:
            return False
        if event.type in self.event_handlers:
            return self.event_handlers[event.type](event, received)
        return False
