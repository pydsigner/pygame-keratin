"""Draggable value on a horizontal or vertical track."""

import typing

import pygame

from .widget import DIRTY_CONTENT, DIRTY_NONE, Widget


class Slider(Widget):
    """Draggable value along a horizontal or vertical track.

    The minimum is at the left, or at the top when ``vertical`` is set. Clicking
    or dragging moves the thumb and calls ``on_change`` with the new value.
    While focused, arrow keys nudge by ``step``, or by a twentieth of the range
    when ``step`` is unset. Home and End jump to the ends.

    ``thumb_span`` is the fraction of the track the thumb covers. ``None`` keeps
    the thumb square. A scroll bar sets this from the viewport size.
    """

    def __init__(self,
                 value: float = 0,
                 min_value: float = 0,
                 max_value: float = 1,
                 *,
                 step: float | None = None,
                 vertical: bool = False,
                 on_change: typing.Callable[[float], None] | None = None,
                 track_color: pygame.typing.ColorLike = (180, 180, 180),
                 fill_color: pygame.typing.ColorLike | None = (70, 130, 200),
                 thumb_color: pygame.typing.ColorLike = (245, 245, 245),
                 **kw):
        """Create a slider.

        Args:
            value: Starting value, clamped to the range and snapped to ``step``.
            min_value: Value at the left or top.
            max_value: Value at the right or bottom.
            step: Snap interval. ``None`` leaves the value continuous.
            vertical: Track runs top to bottom instead of left to right.
            on_change: Called with the value whenever it changes.
            track_color: Color of the track behind the fill.
            fill_color: Color from the minimum end to the thumb. ``None`` skips it.
            thumb_color: Thumb color.
            **kw: ``Widget`` arguments. ``focusable`` defaults to true.
        """
        kw.setdefault('focusable', True)
        self._min = float(min_value)
        self._max = float(max_value)
        self._step = None if step is None else float(step)
        self._vertical = bool(vertical)
        self._thumb_span: float | None = None
        self._value = self._clamp(float(value))
        self._dragging = False
        self.on_change = on_change
        self._track_color = track_color
        self._fill_color = fill_color
        self._thumb_color = thumb_color
        super().__init__(**kw)
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self.on_mouse_down
        self.event_handlers[pygame.MOUSEBUTTONUP] = self.on_mouse_up
        self.event_handlers[pygame.MOUSEMOTION] = self.on_mouse_move
        self.event_handlers[pygame.KEYDOWN] = self.on_key
        if self.min_width == 0 and self.min_height == 0:
            self.min_size = (24, 120) if self._vertical else (120, 24)
        if not hasattr(self, '_rect'):
            self.rect = pygame.FRect(0, 0, self.min_width, self.min_height)

    @property
    def value(self) -> float:
        """Current value, clamped to the range and snapped to ``step``."""
        return self._value
    @value.setter
    def value(self, value: float):
        value = self._clamp(float(value))
        if value == self._value:
            return
        self._value = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)
        if self.on_change is not None:
            self.on_change(self._value)

    @property
    def min_value(self) -> float:
        """Value at the left or top of the track."""
        return self._min
    @min_value.setter
    def min_value(self, value: float):
        self._min = float(value)
        self._reclamp()

    @property
    def max_value(self) -> float:
        """Value at the right or bottom of the track."""
        return self._max
    @max_value.setter
    def max_value(self, value: float):
        self._max = float(value)
        self._reclamp()

    @property
    def step(self) -> float | None:
        """Snap interval, or ``None`` when the value is continuous."""
        return self._step
    @step.setter
    def step(self, value: float | None):
        self._step = None if value is None else float(value)
        self._reclamp()

    @property
    def vertical(self) -> bool:
        """Whether the track runs from top to bottom."""
        return self._vertical
    @vertical.setter
    def vertical(self, value: bool):
        value = bool(value)
        if value == self._vertical:
            return
        self._vertical = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def thumb_span(self) -> float | None:
        """Fraction of the track the thumb covers, or ``None`` for a square thumb."""
        return self._thumb_span
    @thumb_span.setter
    def thumb_span(self, value: float | None):
        if value is not None:
            value = min(max(float(value), 0.0), 1.0)
        if value == self._thumb_span:
            return
        self._thumb_span = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def track_color(self) -> pygame.typing.ColorLike:
        """Color of the track behind the fill."""
        return self._track_color
    @track_color.setter
    def track_color(self, value: pygame.typing.ColorLike):
        self._track_color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def fill_color(self) -> pygame.typing.ColorLike | None:
        """Color from the minimum end to the thumb, or ``None`` to skip the fill."""
        return self._fill_color
    @fill_color.setter
    def fill_color(self, value: pygame.typing.ColorLike | None):
        self._fill_color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def thumb_color(self) -> pygame.typing.ColorLike:
        """Thumb color."""
        return self._thumb_color
    @thumb_color.setter
    def thumb_color(self, value: pygame.typing.ColorLike):
        self._thumb_color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    def on_mouse_down(self, event: pygame.event.Event, received: bool) -> bool:
        """Start a drag and move the thumb when the click lands on the slider.

        Args:
            event: Mouse button-down event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this slider takes the click.
        """
        if received or event.button != 1 or not self.abs_rect.collidepoint(event.pos):
            return False
        self.focused = True
        self._dragging = True
        self._set_from_pos(event.pos)
        return True

    def on_mouse_move(self, event: pygame.event.Event, received: bool) -> bool:
        """Follow the pointer while a drag is in progress.

        Args:
            event: Mouse motion event. ``event.pos`` is the pointer.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` while a drag is in progress.
        """
        if not self._dragging:
            return False
        self._set_from_pos(event.pos)
        return True

    def on_mouse_up(self, event: pygame.event.Event, received: bool) -> bool:
        """End a drag.

        Args:
            event: Mouse button-up event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this call ends a drag.
        """
        if not self._dragging or event.button != 1:
            return False
        self._dragging = False
        return True

    def on_key(self, event: pygame.event.Event, received: bool) -> bool:
        """Nudge the value while this slider is focused. Tab is left alone.

        Args:
            event: Key-down event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this slider changes its value from ``event``.
        """
        if not self.focused or received:
            return False
        decrease, increase = self._key_directions()
        if event.key in decrease:
            self._nudge(-1)
        elif event.key in increase:
            self._nudge(1)
        elif event.key == pygame.K_PAGEUP:
            self._nudge(-10)
        elif event.key == pygame.K_PAGEDOWN:
            self._nudge(10)
        elif event.key == pygame.K_HOME:
            self.value = self._min
        elif event.key == pygame.K_END:
            self.value = self._max
        else:
            return False
        return True

    def draw(self):
        """Draw the track, the fill up to the thumb, and the thumb."""
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        super().draw()
        track, fill, thumb = self._shapes()
        radius = max(1, min(track.w, track.h) // 2)
        pygame.draw.rect(self.image, self._track_color, track, border_radius=radius)
        if self._fill_color is not None and fill.w > 0 and fill.h > 0:
            pygame.draw.rect(self.image, self._fill_color, fill, border_radius=radius)
        thumb_radius = max(1, min(thumb.w, thumb.h) // 2)
        pygame.draw.rect(self.image, self._thumb_color, thumb, border_radius=thumb_radius)
        if self.focused:
            outline = self._fill_color or self._track_color
            pygame.draw.rect(self.image, outline, thumb, width=2, border_radius=thumb_radius)
        self._paint_border()

    def _reclamp(self) -> None:
        clamped = self._clamp(self._value)
        if clamped != self._value:
            self.value = clamped
        else:
            self.dirty = max(self.dirty, DIRTY_CONTENT)

    def _clamp(self, value: float) -> float:
        if self._step:
            steps = round((value - self._min) / self._step)
            value = self._min + steps * self._step
        low, high = self._min, self._max
        if low > high:
            low, high = high, low
        return min(max(value, low), high)

    def _fraction(self) -> float:
        span = self._max - self._min
        if span == 0:
            return 0.0
        return (self._value - self._min) / span

    def _axis(self) -> tuple[float, float, float, float]:
        """Return ``(length, cross, thumb, usable)`` along the track."""
        if not hasattr(self, '_rect'):
            return (1.0, 1.0, 1.0, 1.0)
        if self._vertical:
            length, cross = self.rect.h, self.rect.w
        else:
            length, cross = self.rect.w, self.rect.h
        if self._thumb_span is None:
            thumb = min(cross, length)
        else:
            thumb = min(length, max(cross, length * self._thumb_span))
        usable = max(length - thumb, 1.0)
        return length, cross, thumb, usable

    def _shapes(self) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        _length, cross, thumb, usable = self._axis()
        origin = self._fraction() * usable
        thickness = max(4.0, min(cross, cross / 3 if cross > 12 else cross))
        if self._vertical:
            track_x = (cross - thickness) / 2
            track = pygame.Rect(int(track_x), 0, int(thickness), int(self.rect.h))
            fill = pygame.Rect(track.x, 0, track.w, int(origin + thumb / 2))
            thumb_rect = pygame.Rect(0, int(origin), int(cross), int(thumb))
        else:
            track_y = (cross - thickness) / 2
            track = pygame.Rect(0, int(track_y), int(self.rect.w), int(thickness))
            fill = pygame.Rect(0, track.y, int(origin + thumb / 2), track.h)
            thumb_rect = pygame.Rect(int(origin), 0, int(thumb), int(cross))
        return track, fill, thumb_rect

    def _set_from_pos(self, pos: tuple[float, float]) -> None:
        if not hasattr(self, '_rect'):
            return
        _length, _cross, thumb, usable = self._axis()
        local = pos[1] - self.abs_rect.y if self._vertical else pos[0] - self.abs_rect.x
        fraction = (local - thumb / 2) / usable
        fraction = min(max(fraction, 0.0), 1.0)
        self.value = self._min + fraction * (self._max - self._min)

    def _nudge(self, pages: float) -> None:
        span = self._max - self._min
        if self._step:
            delta = self._step
        elif span == 0:
            delta = 0.0
        else:
            delta = span / 20
        self.value += delta * pages

    def _key_directions(self) -> tuple[tuple[int, ...], tuple[int, ...]]:
        if self._vertical:
            return (pygame.K_UP,), (pygame.K_DOWN,)
        return (pygame.K_LEFT,), (pygame.K_RIGHT,)
