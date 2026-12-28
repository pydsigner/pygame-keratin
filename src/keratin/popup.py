"""Overlay panel painted above the rest of the widget tree.

:class:`Popup` is a scrolling panel. :meth:`Popup.show` parents it to an
anchor and places it under that anchor, or above when there is more room
that way. The popup is not a layout child. A root container draws it after
its children and offers it pointer events and keys first, so the panel is
not clipped by the anchor's parents.

A click outside the popup and its anchor closes it. Escape does the same
when nothing inside the popup consumed the key. Tab closes it and still
moves focus.

Stylesheets select the panel as ``popup``.
"""

import pygame

from .background import fill
from .scroll import ScrollContainer
from .widget import Widget

_FIELD = (255, 255, 255)
_BORDER = (154, 173, 194)
_GAP = 2.0


class Popup(ScrollContainer):
    """Panel drawn above the other widgets.

    ``show`` places the panel against an anchor. A popup with no size of its
    own grows to its children, and is at least as wide as the anchor. A size
    passed to the constructor is kept, then capped to the room beside the
    anchor. Long content scrolls.
    """

    def __init__(self, content: Widget | None = None, **kw):
        """Create a hidden popup.

        Args:
            content: Widget to place in the panel. Further children can be
                added later.
            **kw: ``ScrollContainer`` arguments. The defaults are a white
                rounded panel with a one-pixel border. Passing ``rect``,
                ``size``, ``width``, or ``height`` keeps that size when the
                popup opens.
        """
        sized = any(name in kw for name in ('rect', 'size', 'width', 'height'))
        kw.setdefault('background', fill(_FIELD, radius=6))
        kw.setdefault('border_width', 1)
        kw.setdefault('border_color', _BORDER)
        kw.setdefault('padding', 8)
        super().__init__(**kw)
        self._fit = not sized
        self.visible = False
        if content is not None:
            self.add(content)

    @property
    def open(self) -> bool:
        """Whether this popup is showing."""
        return self.visible and self.parent is not None

    def show(self, anchor: Widget) -> None:
        """Place this popup against ``anchor`` and show it.

        Other open overlays in the same tree close first. The popup is
        parented to ``anchor`` and held by it, so the root can find it.

        Args:
            anchor: Widget the popup opens from. Its rectangle is the
                placement edge.
        """
        if getattr(anchor, '_rect', None) is None:
            return
        close_other_popups(anchor, self)
        previous = self.parent
        if previous is not None and previous is not anchor and previous.held_popup() is self:
            previous.hold_popup(None)
        anchor.hold_popup(self)
        self.parent = anchor
        width, height = self._wanted_size(anchor)
        width, height, y = _box_beside(anchor, width, height, self.bar_size)
        self.rect = pygame.FRect(_shift_x(anchor, width), y, width, max(height, 1.0))
        self.scroll_x = 0
        self.scroll_y = 0
        self.visible = True
        self.layout()

    def close(self) -> None:
        """Hide this popup and drop focus from its contents."""
        self.visible = False
        self.defocus()

    def reveal(self, row: Widget) -> None:
        """Scroll so ``row`` sits inside the viewport.

        Args:
            row: Child to bring into view.
        """
        if getattr(row, '_rect', None) is None or getattr(self, '_rect', None) is None:
            return
        top = row.rect.y
        bottom = top + row.rect.h
        view_top = self.padding[1]
        view_bottom = self.rect.h - self.padding[1]
        if top < view_top:
            delta = top - view_top
        elif bottom > view_bottom:
            delta = bottom - view_bottom
        else:
            return
        self.scroll_y += delta
        self.layout()

    def _wanted_size(self, anchor: Widget) -> tuple[float, float]:
        if not self._fit and getattr(self, '_rect', None) is not None:
            return self.rect.w, self.rect.h
        width, height = _content_size(self)
        if getattr(anchor, '_rect', None) is not None:
            width = max(width, anchor.rect.w)
        return width, height


def close_other_popups(anchor: Widget, keep: Widget) -> None:
    """Close every open overlay in ``anchor``'s tree except ``keep``.

    Args:
        anchor: Widget whose root is searched.
        keep: Overlay that should stay open.
    """
    root = _root(anchor)
    for popup in list(root.iter_popups()):
        if popup is keep:
            continue
        owner = popup.parent
        if owner is not None:
            owner.dismiss_popup()
        else:
            popup.visible = False


def _content_size(popup: Popup) -> tuple[float, float]:
    widest = 0.0
    tall = popup.padding[1] * 2
    visible = [child for child in popup.children if child.visible]
    for index, child in enumerate(visible):
        if getattr(child, '_rect', None) is None:
            widest = max(widest, child.min_width)
            tall += child.min_height
        else:
            widest = max(widest, child.rect.w)
            tall += child.rect.h
        if index < len(visible) - 1:
            tall += popup.spacing
    return max(widest + popup.padding[0] * 2, popup.padding[0] * 2), tall


def _box_beside(anchor: Widget, width: float, height: float,
                bar_size: float) -> tuple[float, float, float]:
    below, above = _space(anchor)
    if below <= 0 and above <= 0:
        return width, height, anchor.rect.h + _GAP
    if height <= below or below >= above:
        fitted = min(height, max(below, 1.0))
        y = anchor.rect.h + _GAP
    else:
        fitted = min(height, max(above, 1.0))
        y = -fitted - _GAP
    if fitted < height - 1:
        width += bar_size
    return width, fitted, y


def _space(anchor: Widget) -> tuple[float, float]:
    root = _root(anchor)
    if getattr(root, '_rect', None) is None or getattr(anchor, '_rect', None) is None:
        return 0.0, 0.0
    bounds = root.abs_rect
    box = anchor.abs_rect
    below = max(0.0, bounds.bottom - box.bottom - _GAP)
    above = max(0.0, box.top - bounds.top - _GAP)
    return below, above


def _shift_x(anchor: Widget, width: float) -> float:
    root = _root(anchor)
    if getattr(root, '_rect', None) is None or getattr(anchor, '_rect', None) is None:
        return 0.0
    left = anchor.abs_rect.x
    bounds = root.abs_rect
    x = 0.0
    if left + width > bounds.right:
        x -= left + width - bounds.right
    if left + x < bounds.left:
        x += bounds.left - (left + x)
    return x


def paint_chevron(widget: Widget, opened: bool, span: float) -> None:
    """Draw the open or closed chevron on the right side of ``widget``.

    Args:
        widget: Control that owns the chevron. Its ``color`` paints the mark.
        opened: Point the chevron up while the list is open.
        span: Chevron width in pixels.
    """
    if widget.rect.w <= 0 or widget.rect.h <= 0:
        return
    right = widget.rect.w - widget.padding[0]
    left = right - span
    mid = (left + right) / 2
    wing = span * 0.28
    cy = widget.rect.h / 2
    if opened:
        points = ((left, cy + wing), (right, cy + wing), (mid, cy - wing))
    else:
        points = ((left, cy - wing), (right, cy - wing), (mid, cy + wing))
    color = getattr(widget, 'color', (28, 36, 48))
    pygame.draw.polygon(widget.image, color, points)


def _root(widget: Widget) -> Widget:
    root = widget
    while root.parent is not None:
        root = root.parent
    return root
