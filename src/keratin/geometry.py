"""Position, size, padding, and layout-limit attributes for widgets."""

import typing

import pygame

DIRTY_NONE = 0
DIRTY_CONTENT = 1
DIRTY_LAYOUT = 2
DirtyFlag = typing.Literal[0, 1, 2]


def _mark_layout(widget: object) -> None:
    widget.dirty = DIRTY_LAYOUT  # type: ignore[attr-defined]


class BoxMixin:
    """Pair and axis views of a widget rectangle, padding, and size limits.

    ``pos`` is ``(x, y)`` and ``size`` is ``(width, height)``. Setting one
    axis leaves the others in place. ``padding_x`` and ``padding_y`` are the
    two components of ``padding``. ``growth_rate_x``, ``growth_rate_y``,
    ``shrink_rate_x``, and ``shrink_rate_y`` do the same for the rate pairs.
    """

    @property
    def padding(self) -> tuple[float, float]:
        """Content inset ``(x, y)`` in pixels. A single number sets both axes."""
        return self._padding
    @padding.setter
    def padding(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._padding = (value, value)
        else:
            self._padding = value
        self._padding_changed()

    @property
    def padding_x(self) -> float:
        """Horizontal content inset in pixels."""
        return self._padding[0]
    @padding_x.setter
    def padding_x(self, value: float):
        self._padding = (value, self._padding[1])
        self._padding_changed()

    @property
    def padding_y(self) -> float:
        """Vertical content inset in pixels."""
        return self._padding[1]
    @padding_y.setter
    def padding_y(self, value: float):
        self._padding = (self._padding[0], value)
        self._padding_changed()

    def _padding_changed(self) -> None:
        rect = getattr(self, '_rect', None)
        if rect is not None:
            self.inner_rect = rect.inflate(self._padding[0] * -2, self._padding[1] * -2)
        _mark_layout(self)

    @property
    def growth_rate(self) -> tuple[float, float]:
        """How readily a parent may grow this widget, as ``(x, y)``.

        A single number sets both axes. Changing this marks the widget
        ``DIRTY_LAYOUT``. ``0`` means that axis does not grow.
        """
        return self._growth_rate
    @growth_rate.setter
    def growth_rate(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._growth_rate = (value, value)
        else:
            self._growth_rate = value
        _mark_layout(self)

    @property
    def growth_rate_x(self) -> float:
        """Horizontal growth rate."""
        return self._growth_rate[0]
    @growth_rate_x.setter
    def growth_rate_x(self, value: float):
        self._growth_rate = (value, self._growth_rate[1])
        _mark_layout(self)

    @property
    def growth_rate_y(self) -> float:
        """Vertical growth rate."""
        return self._growth_rate[1]
    @growth_rate_y.setter
    def growth_rate_y(self, value: float):
        self._growth_rate = (self._growth_rate[0], value)
        _mark_layout(self)

    @property
    def shrink_rate(self) -> tuple[float, float]:
        """How readily a parent may shrink this widget, as ``(x, y)``.

        A single number sets both axes. Changing this marks the widget
        ``DIRTY_LAYOUT``. ``0`` means that axis does not shrink.
        """
        return self._shrink_rate
    @shrink_rate.setter
    def shrink_rate(self, value: float | tuple[float, float]):
        if isinstance(value, (float, int)):
            self._shrink_rate = (value, value)
        else:
            self._shrink_rate = value
        _mark_layout(self)

    @property
    def shrink_rate_x(self) -> float:
        """Horizontal shrink rate."""
        return self._shrink_rate[0]
    @shrink_rate_x.setter
    def shrink_rate_x(self, value: float):
        self._shrink_rate = (value, self._shrink_rate[1])
        _mark_layout(self)

    @property
    def shrink_rate_y(self) -> float:
        """Vertical shrink rate."""
        return self._shrink_rate[1]
    @shrink_rate_y.setter
    def shrink_rate_y(self, value: float):
        self._shrink_rate = (self._shrink_rate[0], value)
        _mark_layout(self)

    @property
    def min_width(self) -> float:
        """Smallest width this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._min_width
    @min_width.setter
    def min_width(self, value: float):
        self._min_width = value
        _mark_layout(self)

    @property
    def min_height(self) -> float:
        """Smallest height this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._min_height
    @min_height.setter
    def min_height(self, value: float):
        self._min_height = value
        _mark_layout(self)

    @property
    def max_width(self) -> float:
        """Largest width this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._max_width
    @max_width.setter
    def max_width(self, value: float):
        self._max_width = value
        _mark_layout(self)

    @property
    def max_height(self) -> float:
        """Largest height this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._max_height
    @max_height.setter
    def max_height(self, value: float):
        self._max_height = value
        _mark_layout(self)

    @property
    def min_size(self) -> tuple[float, float]:
        """Minimum size as ``(min_width, min_height)``.

        Wrapper around the per-axis minimums. Assigning a pair writes both
        axes and marks the widget ``DIRTY_LAYOUT``.
        """
        return (self.min_width, self.min_height)
    @min_size.setter
    def min_size(self, value: tuple[float, float]):
        self.min_width, self.min_height = value

    @property
    def max_size(self) -> tuple[float, float]:
        """Maximum size as ``(max_width, max_height)``.

        Wrapper around the per-axis maximums. Assigning a pair writes both
        axes and marks the widget ``DIRTY_LAYOUT``.
        """
        return (self.max_width, self.max_height)
    @max_size.setter
    def max_size(self, value: tuple[float, float]):
        self.max_width, self.max_height = value

    def _place_initial(self,
                       rect: pygame.FRect | None,
                       x: float | None,
                       y: float | None,
                       width: float | None,
                       height: float | None) -> None:
        if rect is None and x is None and y is None and width is None and height is None:
            return
        box = pygame.FRect(0, 0, 0, 0) if rect is None else pygame.FRect(rect)
        if x is not None:
            box.x = x
        if y is not None:
            box.y = y
        if width is not None:
            box.w = width
        if height is not None:
            box.h = height
        self.rect = box

    @property
    def x(self) -> float:
        """Left edge of ``rect``. ``0`` when the widget has no rect yet.

        Setting it keeps the size. A widget with no rect yet is placed with
        width and height ``0``.
        """
        rect = getattr(self, '_rect', None)
        return 0.0 if rect is None else rect.x
    @x.setter
    def x(self, value: float):
        self._assign_box(x=float(value))

    @property
    def y(self) -> float:
        """Top edge of ``rect``. ``0`` when the widget has no rect yet.

        Setting it keeps the size. A widget with no rect yet is placed with
        width and height ``0``.
        """
        rect = getattr(self, '_rect', None)
        return 0.0 if rect is None else rect.y
    @y.setter
    def y(self, value: float):
        self._assign_box(y=float(value))

    @property
    def width(self) -> float:
        """Width of ``rect`` in pixels.

        Setting it keeps the position and height. A widget with no rect yet
        is placed at the origin.
        """
        rect = getattr(self, '_rect', None)
        return 0.0 if rect is None else rect.w
    @width.setter
    def width(self, value: float):
        self._assign_box(width=value)

    @property
    def height(self) -> float:
        """Height of ``rect`` in pixels.

        Setting it keeps the position and width. A widget with no rect yet
        is placed at the origin.
        """
        rect = getattr(self, '_rect', None)
        return 0.0 if rect is None else rect.h
    @height.setter
    def height(self, value: float):
        self._assign_box(height=value)

    @property
    def pos(self) -> tuple[float, float]:
        """Position as ``(x, y)``. Assigning a pair moves ``rect`` and keeps its size."""
        return (self.x, self.y)
    @pos.setter
    def pos(self, value: tuple[float, float]):
        self._assign_box(x=float(value[0]), y=float(value[1]))

    @property
    def size(self) -> tuple[float, float]:
        """Size as ``(width, height)``. Assigning a pair resizes ``rect`` and keeps its position."""
        return (self.width, self.height)
    @size.setter
    def size(self, value: tuple[float, float]):
        self._assign_box(width=float(value[0]), height=float(value[1]))

    def _assign_box(self,
                    x: float | None = None,
                    y: float | None = None,
                    width: float | None = None,
                    height: float | None = None) -> None:
        rect = getattr(self, '_rect', None)
        rect = pygame.FRect(0, 0, 0, 0) if rect is None else rect.copy()
        if x is not None:
            rect.x = x
        if y is not None:
            rect.y = y
        if width is not None:
            rect.w = width
        if height is not None:
            rect.h = height
        self.rect = rect
