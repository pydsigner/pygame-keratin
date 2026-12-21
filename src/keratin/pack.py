"""Edge packing, like Tk's packer."""

import typing

import pygame

from .container import Container, _missing
from .widget import (
    ALIGN_BOTTOM,
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    ALIGN_TOP,
    DIRTY_LAYOUT,
    AlignHorizontal,
    AlignVertical,
    Widget,
)

FILL_NONE = 'none'
FILL_X = 'x'
FILL_Y = 'y'
FILL_BOTH = 'both'
Fill = typing.Literal['none', 'x', 'y', 'both']
_FILLS = frozenset({FILL_NONE, FILL_X, FILL_Y, FILL_BOTH})
_PACK_X = frozenset({ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT})
_PACK_Y = frozenset({ALIGN_TOP, ALIGN_CENTER, ALIGN_BOTTOM})
_EDGE_X = frozenset({ALIGN_LEFT, ALIGN_RIGHT})
_EDGE_Y = frozenset({ALIGN_TOP, ALIGN_BOTTOM})


class PackLocation(typing.TypedDict):
    """Where a child sits in a :class:`PackContainer`, and how it stretches.

    ``x`` and ``y`` pick an edge, or ``CENTER``. ``fill`` is ``none``, ``x``,
    ``y``, or ``both``. ``expand`` shares leftover space along each edge the
    child packs against. Filling an edge stretches the child across that
    share. Filling a centered axis stretches it across the space still open
    on that axis.
    """

    x: AlignHorizontal
    y: AlignVertical
    fill: typing.NotRequired[Fill]
    expand: typing.NotRequired[bool]


def _pack_spec(location: PackLocation) -> tuple[AlignHorizontal, AlignVertical, Fill, bool]:
    _missing('PackContainer.add', location, 'x', 'y')
    x_pack = location['x']
    y_pack = location['y']
    fill = location.get('fill', FILL_NONE)
    if x_pack not in _PACK_X or y_pack not in _PACK_Y or fill not in _FILLS:
        raise ValueError(f'invalid pack location {location!r}')
    return x_pack, y_pack, fill, bool(location.get('expand', False))


def _pack_shares(
        entries: list[tuple[Widget, AlignHorizontal, AlignVertical, Fill, bool, float, float]],
        cavity: tuple[float, float, float, float],
        spacing: float) -> tuple[float, float]:
    """Return the leftover space due to each expanding child on each axis."""
    left, right, top, bottom = cavity
    expand_x = 0
    expand_y = 0
    for _child, x_pack, y_pack, _fill, expand, width, height in entries:
        if expand and x_pack in _EDGE_X:
            expand_x += 1
        if expand and y_pack in _EDGE_Y:
            expand_y += 1
        if x_pack == ALIGN_LEFT:
            left += width + spacing
        elif x_pack == ALIGN_RIGHT:
            right -= width + spacing
        if y_pack == ALIGN_TOP:
            top += height + spacing
        elif y_pack == ALIGN_BOTTOM:
            bottom -= height + spacing
    share_x = (right - left) / expand_x if expand_x else 0.0
    share_y = (bottom - top) / expand_y if expand_y else 0.0
    return share_x, share_y


def _pack_slot(
        width: float,
        height: float,
        x_pack: AlignHorizontal,
        y_pack: AlignVertical,
        fill_x: bool,
        fill_y: bool,
        expand: bool,
        share_x: float,
        share_y: float,
        open_w: float,
        open_h: float) -> tuple[float, float]:
    """Return the parcel size, including expand space and a centered fill."""
    slot_w = width + (share_x if expand and x_pack in _EDGE_X else 0.0)
    slot_h = height + (share_y if expand and y_pack in _EDGE_Y else 0.0)
    if not fill_x and slot_w < width:
        slot_w = width
    if not fill_y and slot_h < height:
        slot_h = height
    if fill_x and x_pack == ALIGN_CENTER:
        slot_w = max(0.0, open_w)
    if fill_y and y_pack == ALIGN_CENTER:
        slot_h = max(0.0, open_h)
    return slot_w, slot_h


def _pack_axis(
        edge: AlignHorizontal | AlignVertical,
        near: float,
        far: float,
        slot: float,
        size: float,
        fill: bool,
        center: float,
        spacing: float) -> tuple[float, float, float]:
    """Place one axis and advance the cavity when the child packs against an edge."""
    if edge in (ALIGN_LEFT, ALIGN_TOP):
        pos = near
        near += slot + spacing
    elif edge in (ALIGN_RIGHT, ALIGN_BOTTOM):
        pos = far - size
        far -= slot + spacing
    elif fill:
        pos = near + (slot - size) / 2
    else:
        pos = center - size / 2
    return pos, near, far


class PackContainer(Container[PackLocation]):
    """Packs each child against an edge, like Tk's packer.

    ``fill`` and ``expand`` are optional. Without them, a child keeps its size
    and is placed on the edges named by ``x`` and ``y``.
    """

    def __init__(self, *, spacing: float = 0, **kw):
        """Create a packer.

        Args:
            spacing: Gap between packed children, in pixels.
            **kw: ``Container`` arguments.
        """
        super().__init__(**kw)
        self.spacing = spacing

    def add(self, child: Widget, **location: typing.Unpack[PackLocation]):
        """Add ``child`` packed at ``x`` and ``y``.

        Args:
            child: Widget to pack.
            **location: ``x`` and ``y``, plus optional ``fill`` and ``expand``.

        Raises:
            TypeError: If ``x`` or ``y`` is missing.
            ValueError: If an alignment or ``fill`` value is not recognized.
        """
        _pack_spec(location)
        super().add(child, **location)

    def update(self, dt: float):
        super().update(dt)
        if self.dirty != DIRTY_LAYOUT:
            return
        self.layout()

    def _place_children(self) -> None:
        if getattr(self, '_rect', None) is None:
            return
        entries = [
            (child, *_pack_spec(location), *self._child_size(child))
            for child, location in self.children.items()
        ]
        share_x, share_y = _pack_shares(entries, self._cavity(), self.spacing)
        self._place_packed(entries, share_x, share_y)

    def _child_size(self, child: Widget) -> tuple[float, float]:
        if getattr(child, '_rect', None) is None:
            return child.min_width, child.min_height
        return child.rect.w, child.rect.h

    def _cavity(self) -> tuple[float, float, float, float]:
        return (
            self.padding[0],
            self.rect.w - self.padding[0],
            self.padding[1],
            self.rect.h - self.padding[1],
        )

    def _place_packed(
            self,
            entries: list[tuple[Widget, AlignHorizontal, AlignVertical, Fill, bool, float, float]],
            share_x: float,
            share_y: float) -> None:
        left, right, top, bottom = self._cavity()
        center_x = self.rect.w / 2
        center_y = self.rect.h / 2
        for child, x_pack, y_pack, fill, expand, width, height in entries:
            fill_x = fill in (FILL_X, FILL_BOTH)
            fill_y = fill in (FILL_Y, FILL_BOTH)
            slot_w, slot_h = _pack_slot(
                width, height, x_pack, y_pack, fill_x, fill_y, expand, share_x, share_y, right - left, bottom - top,
            )
            child_w = min(max(slot_w, child.min_width), child.max_width) if fill_x else width
            child_h = min(max(slot_h, child.min_height), child.max_height) if fill_y else height
            slot_w = max(slot_w, child_w)
            slot_h = max(slot_h, child_h)
            x_pos, left, right = _pack_axis(x_pack, left, right, slot_w, child_w, fill_x, center_x, self.spacing)
            y_pos, top, bottom = _pack_axis(y_pack, top, bottom, slot_h, child_h, fill_y, center_y, self.spacing)
            rect = child.rect
            if rect.w == child_w and rect.h == child_h:
                rect.x = x_pos
                rect.y = y_pos
            else:
                child.rect = pygame.FRect(x_pos, y_pos, child_w, child_h)
