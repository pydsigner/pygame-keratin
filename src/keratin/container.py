import typing

import numpy as np
import pygame

from .widget import (
    ALIGN_BOTTOM,
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    ALIGN_TOP,
    DIRTY_LAYOUT,
    DIRTY_NONE,
    AlignHorizontal,
    AlignVertical,
    Widget,
)


class Container[T = None](Widget):
    def __init__(self, w: float, h: float, **kw):
        super().__init__(**kw)
        self.rect = pygame.FRect(0, 0, w, h)
        self.children: dict[Widget, T] = {}

    def add(self, child: Widget | typing.Iterable[Widget], location: T = None):
        if isinstance(child, Widget):
            # Register before setting parent so sibling selectors can see the
            # new child when the stylesheet restyles it.
            self.children[child] = location
            child.parent = self
        else:
            for c in child:
                self.add(c, location)

    def remove(self, child: Widget | typing.Iterable[Widget]):
        if isinstance(child, Widget):
            followers: list[Widget] = []
            if child in self.children:
                ordered = list(self.children)
                followers = ordered[ordered.index(child) + 1:]
                del self.children[child]
            child.defocus()
            child.parent = None
            for sibling in followers:
                sibling.restyle()
        else:
            for c in child:
                self.remove(c)

    def iter_style_children(self) -> typing.Iterator[Widget]:
        """Yield children in insertion order so descendant selectors can walk them."""
        yield from list(self.children)

    def defocus(self) -> None:
        """Drop focus from this container and every descendant."""
        super().defocus()
        for child in list(self.children):
            child.defocus()

    def defocus_except(self, keep: Widget) -> None:
        """Defocus every descendant except ``keep``, then tell our parent.

        ``keep`` is the widget that is taking focus, or an ancestor of it.
        Parent containers repeat the same exclusion so the rest of the tree
        loses focus.
        """
        for child in list(self.children):
            if child is not keep:
                child.defocus()
        if self.parent is not None:
            self.parent.defocus_except(self)

    def _defocus_descendants(self) -> None:
        for child in list(self.children):
            child.defocus()

    def iter_focusable(self) -> typing.Iterator[Widget]:
        """Yield visible focusable widgets in this container, parents before children."""
        if not self.visible:
            return
        yield from super().iter_focusable()
        for child in self.children:
            yield from child.iter_focusable()

    def focusable_at(self, pos: tuple[float, float]) -> Widget | None:
        """Return the descendant focus should move to at ``pos``, if any."""
        if not self.visible:
            return None
        for child in self.children:
            found = child.focusable_at(pos)
            if found is not None:
                return found
        return super().focusable_at(pos)

    def focus_target(self) -> Widget | None:
        """Focused descendant, otherwise the first place focus can be sent."""
        if not self.visible:
            return None
        current = self.focused_widget()
        if current is not None:
            return current
        for child in self.children:
            target = child.focus_target()
            if target is not None:
                return target
        return super().focus_target()

    def focused_widget(self) -> Widget | None:
        """The focused descendant, or this container when it holds focus."""
        for child in self.children:
            found = child.focused_widget()
            if found is not None:
                return found
        return self if self._focused else None

    def draw(self):
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        super().draw()
        for child in self.children:
            child.draw()
            self.image.blit(child.image, child.rect)

    def update(self, dt: float):
        for child in self.children:
            child.update(dt)

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Dispatch ``event`` to children and move focus for the root container.

        Tab cycles focus. A left click focuses the focusable widget under the
        cursor, or clears focus when the click lands on this container but not
        on one. Only the root container, the one with no parent, does this, so
        nested containers do not move focus a second time.
        """
        if not self.visible:
            return False
        if self.parent is None and not received:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.cycle_focus(bool(event.mod & pygame.KMOD_SHIFT))
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                target = self.focusable_at(event.pos)
                if target is not None:
                    target.focused = True
                elif self.abs_rect.collidepoint(event.pos):
                    self.defocus()
        for child in self.children:
            if child.handle_event(event, received):
                received = True
        return received


class PackContainer(Container[tuple[AlignHorizontal, AlignVertical]]):
    def __init__(self, w: float, h: float, spacing: float = 0, **kw):
        super().__init__(w, h, **kw)
        self.spacing = spacing

    def update(self, dt: float):
        super().update(dt)
        if self.dirty != DIRTY_LAYOUT:
            return

        # Pack children based on their location
        left = self.padding[0]
        right = self.rect.w - self.padding[0]
        top = self.padding[1]
        bottom = self.rect.h - self.padding[1]
        center_x = self.rect.w / 2
        center_y = self.rect.h / 2
        for child, location in self.children.items():
            x_pack, y_pack = location

            if x_pack == ALIGN_LEFT:
                child.rect.left = left
                left += child.rect.w + self.spacing
            elif x_pack == ALIGN_CENTER:
                child.rect.centerx = center_x
            elif x_pack == ALIGN_RIGHT:
                child.rect.right = right
                right -= child.rect.w + self.spacing

            if y_pack == ALIGN_TOP:
                child.rect.top = top
                top += child.rect.h + self.spacing
            elif y_pack == ALIGN_CENTER:
                child.rect.centery = center_y
            elif y_pack == ALIGN_BOTTOM:
                child.rect.bottom = bottom
                bottom -= child.rect.h + self.spacing


class GridContainer(Container[tuple[int, int]]):
    def __init__(self,
                 w: float,
                 h: float,
                 spacing: float = 0,
                 h_align: AlignHorizontal = ALIGN_CENTER,
                 v_align: AlignVertical = ALIGN_CENTER,
                 **kw):
        super().__init__(w, h, **kw)
        self.spacing = spacing
        self.h_align: AlignHorizontal = h_align
        self.v_align: AlignVertical = v_align

    def update(self, dt: float):
        super().update(dt)
        if self.dirty != DIRTY_LAYOUT:
            return

        n_columns = max([loc[0]+1 for loc in self.children.values()], default=0)
        n_rows = max([loc[1]+1 for loc in self.children.values()], default=0)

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

        for child, location in self.children.items():
            col, row = location

            # The current size of a row is determined by its largest child.
            rows_curr[row] = max(rows_curr[row], child.rect.h)
            # Take the max here because a row can't shrink below the largest
            # child.
            rows_min[row] = max(rows_min[row], child.min_height)
            # Take the max here because a row should continue to grow until the
            # largest child is satisfied.
            rows_max[row] = max(rows_max[row], child.max_height)
            # Shrink as fast as the slowest shrinking child.
            rows_shrink[row] = min(rows_shrink[row], child.shrink_rate[1])
            # Grow as fast as the fastest growing child.
            rows_grow[row] = max(rows_grow[row], child.growth_rate[1])

            # Columns work just like the rows.
            columns_curr[col] = max(columns_curr[col], child.rect.w)
            columns_min[col] = max(columns_min[col], child.min_width)
            columns_max[col] = max(columns_max[col], child.max_width)
            columns_shrink[col] = min(columns_shrink[col], child.shrink_rate[0])
            columns_grow[col] = max(columns_grow[col], child.growth_rate[0])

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
        elif adj_width < 0 and columns_shrink.sum() > 0:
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
        elif adj_height < 0 and rows_shrink.sum() > 0:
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
        new_rect = self.rect.copy()

        if content_width > self.inner_rect.w and self.max_width > self.rect.w:
            new_rect.w = min(content_width + self.padding[0] * 2, self.max_width)
        elif content_width < self.inner_rect.w and self.min_width < self.rect.w:
            new_rect.w = max(content_width + self.padding[0] * 2, self.min_width)

        if content_height > self.inner_rect.h and self.max_height > self.rect.h:
            new_rect.h = min(content_height + self.padding[1] * 2, self.max_height)
        elif content_height < self.inner_rect.h and self.min_height < self.rect.h:
            new_rect.h = max(content_height + self.padding[1] * 2, self.min_height)

        self.rect = new_rect

        # Move/resize children to fit the grid
        for child, location in self.children.items():
            col, row = location

            cell_x = self.padding[0] + sum(column_sizes[:col]) + self.spacing * col
            cell_y = self.padding[1] + sum(row_sizes[:row]) + self.spacing * row
            child_w = min(column_sizes[col], child.max_width)
            child_h = min(row_sizes[row], child.max_height)

            if self.h_align == ALIGN_LEFT:
                child_x = cell_x
            elif self.h_align == ALIGN_CENTER:
                child_x = cell_x + (column_sizes[col] - child_w) / 2
            else:
                child_x = cell_x + (column_sizes[col] - child_w)

            if self.v_align == ALIGN_TOP:
                child_y = cell_y
            elif self.v_align == ALIGN_CENTER:
                child_y = cell_y + (row_sizes[row] - child_h) / 2
            else:
                child_y = cell_y + (row_sizes[row] - child_h)

            child.rect = pygame.FRect(
                child_x,
                child_y,
                child_w,
                child_h
            )
