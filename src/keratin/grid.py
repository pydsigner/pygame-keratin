"""Row and column placement, like Tk's grid."""

import typing

import numpy as np
import pygame

from .container import Container, _missing
from .widget import (
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_TOP,
    DIRTY_LAYOUT,
    AlignHorizontal,
    AlignVertical,
    Widget,
)


class GridLocation(typing.TypedDict):
    """Cell a child occupies in a :class:`GridContainer`.

    ``column`` and ``row`` start at 0. ``columnspan`` and ``rowspan`` default
    to 1 and cover the spanned cells plus the gaps between them.
    """

    column: int
    row: int
    columnspan: typing.NotRequired[int]
    rowspan: typing.NotRequired[int]


def _grid_cell(location: GridLocation) -> tuple[int, int, int, int]:
    _missing('GridContainer.add', location, 'column', 'row')
    column = location['column']
    row = location['row']
    columnspan = location.get('columnspan', 1)
    rowspan = location.get('rowspan', 1)
    if column < 0 or row < 0 or columnspan < 1 or rowspan < 1:
        raise ValueError(f'invalid grid location {location!r}')
    return column, row, columnspan, rowspan


def _spread(track: np.ndarray, start: int, span: int, needed: float, spacing: float) -> None:
    """Add any shortfall in ``needed`` evenly across ``span`` tracks."""
    extra = needed - (track[start:start + span].sum() + spacing * (span - 1))
    if extra > 0:
        track[start:start + span] += extra / span


def _absorb_spans(
        specs: list[tuple[int, int, float, float, float, float, float]],
        tracks: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray],
        spacing: float) -> None:
    """Grow tracks so a widget that spans more than one of them can fit."""
    for start, span, curr, minimum, maximum, shrink, grow in specs:
        if span <= 1:
            continue
        _spread(tracks[0], start, span, curr, spacing)
        _spread(tracks[1], start, span, minimum, spacing)
        share = maximum / span
        for index in range(start, start + span):
            if tracks[2][index] == 0:
                tracks[2][index] = share
            if np.isinf(tracks[3][index]):
                tracks[3][index] = shrink
            elif shrink > 0:
                tracks[3][index] = min(tracks[3][index], shrink)
            tracks[4][index] = max(tracks[4][index], grow)



class GridContainer(Container[GridLocation]):
    """Places children in rows and columns, like Tk's grid.

    A child covers one cell unless ``columnspan`` or ``rowspan`` says
    otherwise. ``h_align`` and ``v_align`` place a child within its span when
    the span is larger than the child's maximum size. Track sizes start from
    the size each child had before this grid stretched it, so a smaller grid
    on a later pass gives that extra space back. A nested grid keeps the
    size its parent assigned, then lays out its own children at that size.
    """

    def __init__(self,
                 *,
                 spacing: float = 0,
                 h_align: AlignHorizontal = ALIGN_CENTER,
                 v_align: AlignVertical = ALIGN_CENTER,
                 **kw):
        """Create a grid.

        Args:
            spacing: Gap between tracks, in pixels.
            h_align: Horizontal placement of a child inside a span that is
                wider than the child's maximum width.
            v_align: Vertical placement of a child inside a span that is
                taller than the child's maximum height.
            **kw: ``Container`` arguments.
        """
        super().__init__(**kw)
        self.spacing = spacing
        self.h_align: AlignHorizontal = h_align
        self.v_align: AlignVertical = v_align
        # Requested size is what the child had before this grid stretched it.
        # Placed size is what this grid assigned. While they still match, the
        # requested size stays put, so a later smaller pass can give the extra
        # space back.
        self._requested_size: dict[Widget, tuple[float, float]] = {}
        self._placed: dict[Widget, tuple[float, float]] = {}
        # Size a parent last assigned. Nested grids keep that size so a
        # settle pass does not shrink them back to their content.
        self._fill_size: tuple[float, float] | None = None
        self._placing = False

    def add(self, child: Widget, **location: typing.Unpack[GridLocation]):
        """Add ``child`` at ``column`` and ``row``.

        ``columnspan`` and ``rowspan`` default to 1.

        Args:
            child: Widget to place.
            **location: ``column`` and ``row``, plus optional ``columnspan``
                and ``rowspan``.

        Raises:
            TypeError: If ``column`` or ``row`` is missing.
            ValueError: If a position is negative or a span is less than 1.
        """
        _grid_cell(location)
        super().add(child, **location)

    def _requested(self, child: Widget) -> tuple[float, float]:
        """Size to measure, ignoring space this grid assigned on an earlier pass."""
        if getattr(child, '_rect', None) is None:
            size = (child.min_width, child.min_height)
        else:
            size = (child.rect.w, child.rect.h)
        if self._placed.get(child) != size:
            self._requested_size[child] = size
        return self._requested_size[child]

    def on_resize(self, old_rect: pygame.FRect | None, new_rect: pygame.FRect):
        super().on_resize(old_rect, new_rect)
        if self.parent is not None and not self._placing:
            self._fill_size = (float(new_rect.w), float(new_rect.h))

    def update(self, dt: float):
        super().update(dt)
        if self.dirty != DIRTY_LAYOUT:
            return
        self.layout()

    def _place_children(self) -> None:
        self._placing = True
        try:
            self._layout_grid()
        finally:
            self._placing = False

    def _layout_grid(self) -> None:
        if getattr(self, '_rect', None) is None:
            self.rect = pygame.FRect(0, 0, self.min_width, self.min_height)
        for gone in [child for child in self._requested_size if child not in self.children]:
            del self._requested_size[gone]
            self._placed.pop(gone, None)

        cells = []
        for child, location in self.children.items():
            column, row, columnspan, rowspan = _grid_cell(location)
            req_w, req_h = self._requested(child)
            cells.append((child, column, row, columnspan, rowspan, req_w, req_h))
        n_columns = max((column + columnspan for _, column, _, columnspan, *_rest in cells), default=0)
        n_rows = max((row + rowspan for _, _, row, _, rowspan, *_rest in cells), default=0)

        columns_curr = np.zeros(n_columns)
        columns_min = np.zeros(n_columns)
        columns_max = np.zeros(n_columns)
        columns_shrink = np.full(n_columns, np.inf)
        columns_grow = np.zeros(n_columns)
        rows_curr = np.zeros(n_rows)
        rows_min = np.zeros(n_rows)
        rows_max = np.zeros(n_rows)
        rows_shrink = np.full(n_rows, np.inf)
        rows_grow = np.zeros(n_rows)

        for child, col, row, columnspan, rowspan, req_w, req_h in cells:
            # Single-cell widgets size their own track. Spans are applied after.
            if rowspan == 1:
                rows_curr[row] = max(rows_curr[row], req_h)
                rows_min[row] = max(rows_min[row], child.min_height)
                rows_max[row] = max(rows_max[row], child.max_height)
                rows_shrink[row] = min(rows_shrink[row], child.shrink_rate[1])
                rows_grow[row] = max(rows_grow[row], child.growth_rate[1])
            if columnspan == 1:
                columns_curr[col] = max(columns_curr[col], req_w)
                columns_min[col] = max(columns_min[col], child.min_width)
                columns_max[col] = max(columns_max[col], child.max_width)
                columns_shrink[col] = min(columns_shrink[col], child.shrink_rate[0])
                columns_grow[col] = max(columns_grow[col], child.growth_rate[0])

        _absorb_spans(
            [(col, columnspan, req_w, child.min_width, child.max_width,
              child.shrink_rate[0], child.growth_rate[0])
             for child, col, _row, columnspan, _rowspan, req_w, _req_h in cells],
            (columns_curr, columns_min, columns_max, columns_shrink, columns_grow),
            self.spacing,
        )
        _absorb_spans(
            [(row, rowspan, req_h, child.min_height, child.max_height,
              child.shrink_rate[1], child.growth_rate[1])
             for child, _col, row, _columnspan, rowspan, _req_w, req_h in cells],
            (rows_curr, rows_min, rows_max, rows_shrink, rows_grow),
            self.spacing,
        )

        # What's our current layout size?
        content_width = columns_curr.sum() + self.spacing * ((n_columns or 1) - 1)
        content_height = rows_curr.sum() + self.spacing * ((n_rows or 1) - 1)
        # How much space do we have left to fill?
        adj_width = self.inner_rect.w - content_width
        adj_height = self.inner_rect.h - content_height

        if adj_width > 0 and columns_grow.sum() > 0:
            # We have extra space to fill, and at least one column can grow.
            basis = np.maximum(columns_curr, np.ones(n_columns)) * columns_grow
            w_adjustment = basis / basis.sum() * adj_width
            # Check if we've overinflated any columns, and if so, redistribute
            # the extra space to the other columns.
            too_big = ((columns_curr + w_adjustment) > columns_max).nonzero()[0]
            while too_big.size:
                w_adjustment[too_big] = columns_max[too_big] - columns_curr[too_big]
                basis[too_big] = 0
                # Are there any columns left that we can still allocate to?
                if basis.sum() > 0:
                    w_adjustment += basis / basis.sum() * (adj_width - w_adjustment.sum())
                    too_big = ((columns_curr + w_adjustment) > columns_max).nonzero()[0]
                else:
                    break
        elif adj_width < 0 < columns_shrink.sum():
            # We need to shrink our columns, and at least one column can shrink.
            basis = np.maximum(columns_curr, np.ones(n_columns)) * columns_shrink
            w_adjustment = basis / basis.sum() * adj_width
            too_small = ((columns_curr + w_adjustment) < columns_min).nonzero()[0]
            while too_small.size:
                w_adjustment[too_small] = columns_min[too_small] - columns_curr[too_small]
                basis[too_small] = 0
                if basis.sum() > 0:
                    w_adjustment += basis / basis.sum() * (adj_width - w_adjustment.sum())
                    too_small = ((columns_curr + w_adjustment) < columns_min).nonzero()[0]
                else:
                    break
        else:
            # No width adjustment is needed or possible.
            w_adjustment = np.zeros(n_columns)

        if adj_height > 0 and rows_grow.sum() > 0:
            basis = np.maximum(rows_curr, np.ones(n_rows)) * rows_grow
            h_adjustment = basis / basis.sum() * adj_height
            too_big = ((rows_curr + h_adjustment) > rows_max).nonzero()[0]
            while too_big.size:
                h_adjustment[too_big] = rows_max[too_big] - rows_curr[too_big]
                basis[too_big] = 0
                if basis.sum() > 0:
                    h_adjustment += basis / basis.sum() * (adj_height - h_adjustment.sum())
                    too_big = ((rows_curr + h_adjustment) > rows_max).nonzero()[0]
                else:
                    break
        elif adj_height < 0 < rows_shrink.sum():
            basis = np.maximum(rows_curr, np.ones(n_rows)) * rows_shrink
            h_adjustment = basis / basis.sum() * adj_height
            too_small = ((rows_curr + h_adjustment) < rows_min).nonzero()[0]
            while too_small.size:
                h_adjustment[too_small] = rows_min[too_small] - rows_curr[too_small]
                basis[too_small] = 0
                if basis.sum() > 0:
                    h_adjustment += basis / basis.sum() * (adj_height - h_adjustment.sum())
                    too_small = ((rows_curr + h_adjustment) < rows_min).nonzero()[0]
                else:
                    break
        else:
            h_adjustment = np.zeros(n_rows)

        column_sizes = columns_curr + w_adjustment
        row_sizes = rows_curr + h_adjustment

        content_width = column_sizes.sum() + self.spacing * ((n_columns or 1) - 1)
        content_height = row_sizes.sum() + self.spacing * ((n_rows or 1) - 1)

        # Resize the container to fit the content, if possible.
        # A parent-assigned size is a floor, so a nested grid keeps the cell
        # it was given instead of shrinking back to its content.
        new_rect = self.rect.copy()
        floor_w = self.min_width
        floor_h = self.min_height
        if self._fill_size is not None:
            floor_w = max(floor_w, self._fill_size[0])
            floor_h = max(floor_h, self._fill_size[1])

        if content_width > self.inner_rect.w and self.max_width > self.rect.w:
            new_rect.w = min(content_width + self.padding[0] * 2, self.max_width)
        elif content_width < self.inner_rect.w and floor_w < self.rect.w:
            new_rect.w = max(content_width + self.padding[0] * 2, floor_w)

        if content_height > self.inner_rect.h and self.max_height > self.rect.h:
            new_rect.h = min(content_height + self.padding[1] * 2, self.max_height)
        elif content_height < self.inner_rect.h and floor_h < self.rect.h:
            new_rect.h = max(content_height + self.padding[1] * 2, floor_h)

        self.rect = new_rect

        # Move/resize children to fit the grid
        for child, col, row, columnspan, rowspan, _req_w, _req_h in cells:
            cell_x = self.padding[0] + sum(column_sizes[:col]) + self.spacing * col
            cell_y = self.padding[1] + sum(row_sizes[:row]) + self.spacing * row
            span_w = sum(column_sizes[col:col + columnspan]) + self.spacing * (columnspan - 1)
            span_h = sum(row_sizes[row:row + rowspan]) + self.spacing * (rowspan - 1)
            child_w = min(span_w, child.max_width)
            child_h = min(span_h, child.max_height)

            if self.h_align == ALIGN_LEFT:
                child_x = cell_x
            elif self.h_align == ALIGN_CENTER:
                child_x = cell_x + (span_w - child_w) / 2
            else:
                child_x = cell_x + (span_w - child_w)

            if self.v_align == ALIGN_TOP:
                child_y = cell_y
            elif self.v_align == ALIGN_CENTER:
                child_y = cell_y + (span_h - child_h) / 2
            else:
                child_y = cell_y + (span_h - child_h)

            child.rect = pygame.FRect(
                child_x,
                child_y,
                child_w,
                child_h
            )
            self._placed[child] = (child.rect.w, child.rect.h)
