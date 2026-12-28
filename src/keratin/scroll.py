"""Viewport that scrolls a stack of children."""

import pygame

from .container import Container
from .slider import Slider
from .widget import DIRTY_LAYOUT, DIRTY_NONE, Widget

_OVERFLOW = 1.0


class ScrollContainer(Container):
    """Stack that scrolls when its children overflow the viewport.

    Children are stretched along the cross axis when their limits allow, then
    placed with ``spacing``. The default stack runs top to bottom and stretches
    to the viewport width. ``horizontal`` runs it left to right and stretches
    to the viewport height. ``scroll_x`` and ``scroll_y`` are the content
    offset in pixels. The wheel scrolls along the stack; Shift scrolls the
    cross axis. A ``Slider`` bar appears on an axis that overflows. Those bars
    are not content children, so they stay on the edge instead of scrolling
    away.

    Mouse clicks outside the viewport, including on a bar, are not delivered to
    the scrolled children. A click outside this container is left unhandled
    so a parent can still offer it to siblings.
    """

    def __init__(self, *, spacing: float = 0, bar_size: float = 14,
                 wheel_step: float = 48, horizontal: bool = False, **kw):
        """Create a scrolling viewport.

        Position and size are ``Widget`` arguments: ``rect``, or ``x``, ``y``,
        ``width``, and ``height``.

        Args:
            spacing: Gap between stacked children.
            bar_size: Thickness of a scroll bar, in pixels.
            wheel_step: Pixels moved per wheel tick.
            horizontal: Place children in a row instead of a column.
            **kw: ``Widget`` arguments for the viewport.
        """
        super().__init__(**kw)
        self.spacing = spacing
        self.wheel_step = wheel_step
        self._horizontal = horizontal
        self._bar_size = bar_size
        self._scroll_x = 0.0
        self._scroll_y = 0.0
        self._content_size = (0.0, 0.0)
        if getattr(self, '_rect', None) is None:
            self._view_size = (0.0, 0.0)
        else:
            self._view_size = (float(self.rect.w), float(self.rect.h))
        self._laid_out = False
        self._vbar = Slider(vertical=True, on_change=self._on_vertical_bar, focusable=True)
        self._hbar = Slider(on_change=self._on_horizontal_bar, focusable=True)
        self._vbar.parent = self
        self._hbar.parent = self
        self._hide_bar(self._vbar)
        self._hide_bar(self._hbar)

    @property
    def scroll_x(self) -> float:
        """Horizontal content offset in pixels. ``0`` is the left edge."""
        return self._scroll_x
    @scroll_x.setter
    def scroll_x(self, value: float):
        self._set_scroll(float(value), vertical=False)

    @property
    def scroll_y(self) -> float:
        """Vertical content offset in pixels. ``0`` is the top edge."""
        return self._scroll_y
    @scroll_y.setter
    def scroll_y(self, value: float):
        self._set_scroll(float(value), vertical=True)

    @property
    def horizontal(self) -> bool:
        """Whether children are placed in a row instead of a column."""
        return self._horizontal
    @horizontal.setter
    def horizontal(self, value: bool):
        value = bool(value)
        if self._horizontal == value:
            return
        self._horizontal = value
        self.dirty = DIRTY_LAYOUT

    @property
    def bar_size(self) -> float:
        """Thickness of each scroll bar in pixels."""
        return self._bar_size
    @bar_size.setter
    def bar_size(self, value: float):
        self._bar_size = float(value)
        self.dirty = DIRTY_LAYOUT

    @property
    def content_size(self) -> tuple[float, float]:
        """Laid-out content size ``(width, height)``, including padding."""
        return self._content_size

    @property
    def max_scroll_x(self) -> float:
        """Largest ``scroll_x`` that still shows the right edge of the content."""
        return max(0.0, self._content_size[0] - self._view_size[0])

    @property
    def max_scroll_y(self) -> float:
        """Largest ``scroll_y`` that still shows the bottom edge of the content."""
        return max(0.0, self._content_size[1] - self._view_size[1])

    def iter_style_children(self):
        """Yield scrolled children, then the scroll bars."""
        yield from super().iter_style_children()
        yield self._hbar
        yield self._vbar

    def iter_focusable(self):
        """Yield focusable content, then a visible scroll bar."""
        if not self.visible:
            return
        yield from super().iter_focusable()
        for bar in (self._vbar, self._hbar):
            if bar.visible:
                yield from bar.iter_focusable()

    def focusable_at(self, pos: tuple[float, float]) -> Widget | None:
        """Hit-test content inside the viewport, then the scroll bars.

        Args:
            pos: Screen coordinates of the pointer.

        Returns:
            The focusable content or bar at ``pos``, this container when it
            is focusable there, or ``None`` when ``pos`` is outside.
        """
        if not self.visible or getattr(self, '_rect', None) is None or not self.abs_rect.collidepoint(pos):
            return None
        if self._viewport_abs().collidepoint(pos):
            for child in self.children:
                found = child.focusable_at(pos)
                if found is not None:
                    return found
        for bar in (self._vbar, self._hbar):
            if bar.visible:
                found = bar.focusable_at(pos)
                if found is not None:
                    return found
        return Widget.focusable_at(self, pos)

    def focused_widget(self) -> Widget | None:
        """Focused content, a focused scroll bar, or this container.

        Returns:
            The focused widget in this subtree, or ``None``.
        """
        found = super().focused_widget()
        if found is not None:
            return found
        for bar in (self._vbar, self._hbar):
            found = bar.focused_widget()
            if found is not None:
                return found
        return None

    def defocus(self) -> None:
        """Drop focus from this container, its content, and its scroll bars."""
        super().defocus()
        self._vbar.defocus()
        self._hbar.defocus()

    def _defocus_descendants(self) -> None:
        super()._defocus_descendants()
        self._vbar.defocus()
        self._hbar.defocus()

    def update(self, dt: float):
        """Update content and bars, then stack and scroll the children.

        Args:
            dt: Seconds since the previous update.
        """
        super().update(dt)
        self._vbar.update(dt)
        self._hbar.update(dt)
        if self.dirty != DIRTY_LAYOUT:
            return
        self.layout()

    def _place_children(self) -> None:
        self._layout()

    def draw(self):
        """Draw content clipped to the viewport, then the scroll bars."""
        if not self.visible or self.dirty == DIRTY_NONE or getattr(self, '_rect', None) is None:
            return
        Widget.draw(self)
        previous = self.image.get_clip()
        self.image.set_clip(self._viewport_local())
        try:
            for child in self.children:
                child.draw()
                self.image.blit(child.image, child.rect)
        finally:
            self.image.set_clip(previous)
        for bar in (self._vbar, self._hbar):
            if not bar.visible:
                continue
            bar.draw()
            self.image.blit(bar.image, bar.rect)
        self._paint_border()
        self._composite_popups()

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Scroll with the wheel, let the bars drag, and clip clicks to the viewport.

        Args:
            event: Event to dispatch.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            Whether a bar, the wheel, or the scrolled content consumed ``event``.
        """
        if not self.visible or getattr(self, '_rect', None) is None:
            return False
        if self.parent is None and not received and self._offer_popups(event):
            return True
        for bar in (self._vbar, self._hbar):
            if bar.handle_event(event, received):
                received = True
        if not received and event.type == pygame.MOUSEWHEEL and self.abs_rect.collidepoint(pygame.mouse.get_pos()):
            self._apply_wheel(event)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and not self._viewport_abs().collidepoint(event.pos):
            if not self.abs_rect.collidepoint(event.pos):
                return super().handle_event(event, received)
            received = True
        return super().handle_event(event, received)

    def _set_scroll(self, value: float, *, vertical: bool) -> None:
        value = max(0.0, value)
        if self._laid_out:
            value = min(value, self.max_scroll_y if vertical else self.max_scroll_x)
        current = self._scroll_y if vertical else self._scroll_x
        if value == current:
            return
        if vertical:
            self._scroll_y = value
            bar = self._vbar
        else:
            self._scroll_x = value
            bar = self._hbar
        self.dirty = DIRTY_LAYOUT
        if bar.value != value:
            bar.value = value

    def _on_vertical_bar(self, value: float) -> None:
        self.scroll_y = value

    def _on_horizontal_bar(self, value: float) -> None:
        self.scroll_x = value

    def _apply_wheel(self, event: pygame.event.Event) -> None:
        dx = float(getattr(event, 'precise_x', event.x))
        dy = float(getattr(event, 'precise_y', event.y))
        shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if shift != self._horizontal:
            dx += dy
            dy = 0.0
        self.scroll_x -= dx * self.wheel_step
        self.scroll_y -= dy * self.wheel_step

    def _layout(self) -> None:
        if getattr(self, '_rect', None) is None:
            return
        items, content_main = self._measure_stack()
        cross_limit = self.rect.h if self._horizontal else self.rect.w
        main_limit = self.rect.w if self._horizontal else self.rect.h
        placed, content_cross = self._fit_cross(items, cross_limit)
        show_main = content_main > main_limit + _OVERFLOW
        if show_main:
            cross_limit = max(0.0, cross_limit - self._bar_size)
            placed, content_cross = self._fit_cross(items, cross_limit)
        show_cross = content_cross > cross_limit + _OVERFLOW
        if show_cross:
            main_limit = max(0.0, main_limit - self._bar_size)
            if not show_main and content_main > main_limit + _OVERFLOW:
                show_main = True
                cross_limit = max(0.0, (self.rect.h if self._horizontal else self.rect.w) - self._bar_size)
                placed, content_cross = self._fit_cross(items, cross_limit)
                show_cross = content_cross > cross_limit + _OVERFLOW
        if self._horizontal:
            content_w, content_h = content_main, content_cross
            view_w, view_h = main_limit, cross_limit
            show_x, show_y = show_main, show_cross
        else:
            content_w, content_h = content_cross, content_main
            view_w, view_h = cross_limit, main_limit
            show_x, show_y = show_cross, show_main
        self._content_size = (content_w, content_h)
        self._view_size = (view_w, view_h)
        self._laid_out = True
        self._scroll_x = min(max(0.0, self._scroll_x), self.max_scroll_x)
        self._scroll_y = min(max(0.0, self._scroll_y), self.max_scroll_y)
        self._place(placed)
        self._show_bar(self._vbar, show_y)
        self._show_bar(self._hbar, show_x)
        self._configure_bar(self._vbar, show_y, self.max_scroll_y, self._scroll_y, content_h, view_h, show_x)
        self._configure_bar(self._hbar, show_x, self.max_scroll_x, self._scroll_x, content_w, view_w, show_y)

    def _measure_stack(self) -> tuple[list[tuple[Widget, float, float]], float]:
        items: list[tuple[Widget, float, float]] = []
        pad = self.padding[0] if self._horizontal else self.padding[1]
        total = pad
        visible = [child for child in self.children if child.visible]
        for index, child in enumerate(visible):
            width, height = self._child_size(child)
            if self._horizontal:
                width = min(max(width, child.min_width), child.max_width)
                total += width
            else:
                height = min(max(height, child.min_height), child.max_height)
                total += height
            items.append((child, width, height))
            if index < len(visible) - 1:
                total += self.spacing
        return items, total + pad

    def _fit_cross(self, items: list[tuple[Widget, float, float]], view_cross: float):
        pad = self.padding[1] if self._horizontal else self.padding[0]
        avail = max(0.0, view_cross - pad * 2)
        placed: list[tuple[Widget, float, float]] = []
        content = pad * 2
        for child, width, height in items:
            if self._horizontal:
                height = min(max(height, child.min_height, avail), child.max_height)
                content = max(content, height + pad * 2)
            else:
                width = min(max(width, child.min_width, avail), child.max_width)
                content = max(content, width + pad * 2)
            placed.append((child, width, height))
        return placed, content

    def _place(self, placed: list[tuple[Widget, float, float]]) -> None:
        x = self.padding[0] - self._scroll_x
        y = self.padding[1] - self._scroll_y
        for child, width, height in placed:
            child.rect = pygame.FRect(x, y, width, height)
            if self._horizontal:
                x += width + self.spacing
            else:
                y += height + self.spacing

    def _show_bar(self, bar: Slider, shown: bool) -> None:
        if shown and not bar.visible:
            bar.visible = True
        elif not shown and bar.visible:
            self._hide_bar(bar)

    def _configure_bar(self, bar: Slider, shown: bool, maximum: float, value: float,
                       content: float, view: float, other_shown: bool) -> None:
        if not shown:
            return
        self._place_bar(bar, bar.vertical, other_shown)
        span = 1.0 if content <= 0 else min(1.0, view / content)
        if bar.max_value != maximum:
            bar.max_value = maximum
        if bar.thumb_span != span:
            bar.thumb_span = span
        if bar.value != value:
            bar.value = value

    def _place_bar(self, bar: Slider, vertical: bool, other_shown: bool) -> None:
        size = self._bar_size
        if vertical:
            height = self.rect.h - (size if other_shown else 0)
            rect = pygame.FRect(self.rect.w - size, 0, size, max(size, height))
        else:
            width = self.rect.w - (size if other_shown else 0)
            rect = pygame.FRect(0, self.rect.h - size, max(size, width), size)
        if not hasattr(bar, '_rect') or bar.rect != rect:
            bar.rect = rect

    def _hide_bar(self, bar: Slider) -> None:
        if not hasattr(bar, '_rect'):
            bar.rect = pygame.FRect(0, 0, self._bar_size, self._bar_size)
        if bar.visible:
            bar.visible = False

    def _child_size(self, child: Widget) -> tuple[float, float]:
        if hasattr(child, '_rect'):
            return child.rect.w, child.rect.h
        return child.min_width, child.min_height

    def _viewport_abs(self) -> pygame.FRect:
        rect = self.abs_rect
        return pygame.FRect(rect.x, rect.y, self._view_size[0], self._view_size[1])

    def _viewport_local(self) -> pygame.Rect:
        return pygame.Rect(0, 0, max(0, int(self._view_size[0])), max(0, int(self._view_size[1])))
