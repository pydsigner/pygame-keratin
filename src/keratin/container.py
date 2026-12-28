"""
Base for Containers that own widgets and place them.
"""

import typing

import pygame

from .widget import DIRTY_LAYOUT, DIRTY_NONE, Widget

_POINTER_EVENTS = frozenset({
    pygame.MOUSEMOTION,
    pygame.MOUSEBUTTONDOWN,
    pygame.MOUSEBUTTONUP,
    pygame.MOUSEWHEEL,
})
_KEY_EVENTS = frozenset({
    pygame.KEYDOWN,
    pygame.KEYUP,
    pygame.TEXTINPUT,
    pygame.TEXTEDITING,
})

_LAYOUT_PASSES = 8


class _ChildLocation(typing.TypedDict):
    """Placement options for a container that does not position children."""


def _missing(owner: str, location: typing.Mapping[str, object], *names: str) -> None:
    missing = [name for name in names if name not in location]
    if not missing:
        return
    if len(missing) == 1:
        detail = f"missing keyword argument {missing[0]!r}"
    else:
        listed = ', '.join(repr(name) for name in missing)
        detail = f'missing keyword arguments {listed}'
    raise TypeError(f'{owner}() {detail}')


class Container[T = _ChildLocation](Widget):
    """Widget that owns other widgets in insertion order.

    ``T`` is the :class:`typing.TypedDict` of placement options accepted by
    :meth:`add`. A plain container does not place its children, so it accepts
    no options.
    """

    def __init__(self, **kw):
        """Create a container.

        If dimensions are not specified, the container will begin with zero
        size.

        Args:
            **kw: ``Widget`` arguments.
        """
        super().__init__(**kw)
        self.children: dict[Widget, T] = {}
        if not hasattr(self, '_rect'):
            self.rect = pygame.FRect(0, 0, 0, 0)

    def add(self, child: Widget, **location: typing.Unpack[T]):  # pyright: ignore[reportGeneralTypeIssues]
        """Add ``child`` to the Container at the specified location.

        The child is registered before its parent is set, so a stylesheet can
        see the new sibling while it restyles the child.

        Args:
            child: Widget to parent.
            **location: Placement options for this container. A plain container
                accepts none.
        """
        self.children[child] = typing.cast(T, dict(location))
        child.parent = self

    def remove(self, child: Widget | typing.Iterable[Widget]):
        """Detach ``child`` and restyle the siblings that followed it.

        Args:
            child: One widget, or an iterable of widgets, to remove. A widget
                that is not a child is still defocused and detached.
        """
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
        """Yield children in insertion order, then a held overlay."""
        yield from list(self.children)
        yield from super().iter_style_children()

    def defocus(self) -> None:
        """Drop focus from this container and every descendant."""
        super().defocus()
        for child in list(self.children):
            child.defocus()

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
        """Return the descendant focus should move to at ``pos``, if any.

        Args:
            pos: Screen coordinates of the pointer.

        Returns:
            The deepest focusable descendant at ``pos``, this container when
            it is focusable there, or ``None``.
        """
        if not self.visible:
            return None
        for child in self.children:
            found = child.focusable_at(pos)
            if found is not None:
                return found
        return super().focusable_at(pos)

    def focus_target(self) -> Widget | None:
        """Focused descendant, otherwise the first place focus can be sent.

        Returns:
            The widget that should hold focus, or ``None`` when nothing here
            can take it.
        """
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
        """The focused descendant, or this container when it holds focus.

        Returns:
            The focused widget in this subtree, or ``None``.
        """
        for child in self.children:
            found = child.focused_widget()
            if found is not None:
                return found
        return self if self._focused else None

    def draw(self):
        if not self.visible or self.dirty == DIRTY_NONE or getattr(self, '_rect', None) is None:
            return
        super().draw()
        for child in self.children:
            child.draw()
            self.image.blit(child.image, child.rect)
        self._paint_border()
        self._composite_popups()

    def update(self, dt: float):
        for child in self.children:
            child.update(dt)
        if self.parent is None:
            for popup in self.iter_popups():
                popup.update(dt)

    def layout(self) -> None:
        """Place children, then settle descendants whose size just changed.

        A parent assigns child sizes after those children have already
        updated, so a nested container lays out again at the size it was
        just given. Passes repeat until a placement changes no rectangles,
        or ``_LAYOUT_PASSES`` is reached.
        """
        before = self._layout_rects()
        for _ in range(_LAYOUT_PASSES):
            self._place_children()
            self._settle_children()
            if (new_before := self._layout_rects()) == before:
                return
            before = new_before

    def _place_children(self) -> None:
        """Assign child rectangles. A plain container leaves children where they are."""

    def _layout_children(self) -> typing.Iterable[Widget]:
        """Children that layout places and then settles."""
        return self.children

    def _settle_children(self) -> None:
        """Lay out children that a parent resize marked ``DIRTY_LAYOUT``."""
        for child in self._layout_children():
            if getattr(child, '_rect', None) is None:
                continue
            if child.dirty == DIRTY_LAYOUT:
                child.layout()

    def _layout_rects(self) -> tuple[tuple[float, float] | None, list[pygame.FRect | None]]:
        """Return this container's size and each laid-out child's rectangle."""
        own = None if getattr(self, '_rect', None) is None else self.rect.size
        children: list[pygame.FRect | None] = []
        for child in self._layout_children():
            if getattr(child, '_rect', None) is None:
                children.append(None)
            else:
                # Significantly faster than creating a tuple from the rect.
                children.append(child.rect.copy())
        return own, children

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Dispatch ``event`` to children and move focus for the root container.

        Tab cycles focus. A left click focuses the focusable widget under the
        cursor, or clears focus when the click lands on this container but not
        on one. Only the root container, the one with no parent, does this, so
        nested containers do not move focus a second time. An open overlay on
        that root receives pointer events first and paints above the children.

        Args:
            event: Event to offer to this container and its children.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            Whether this container or a child consumed ``event``.
        """
        if not self.visible:
            return False
        if self.parent is None and not received and self._offer_popups(event):
            return True
        if self.parent is None and not received:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.cycle_focus(bool(event.mod & pygame.KMOD_SHIFT))
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                target = self.focusable_at(event.pos)
                if target is not None:
                    target.focused = True
                elif getattr(self, '_rect', None) is not None and self.abs_rect.collidepoint(event.pos):
                    self.defocus()
        for child in self.children:
            if child.handle_event(event, received):
                received = True
        return received

    def _offer_popups(self, event: pygame.event.Event) -> bool:
        """Offer ``event`` to an open overlay before the rest of the tree.

        A pointer event inside an overlay is consumed, including motion, so
        widgets underneath do not hover or click. Keys go to the overlay first
        so a field inside it can type, and Escape closes the overlay when
        nothing inside consumed the key. Tab closes overlays and still moves
        focus. A left click outside every overlay and outside the widgets that
        own them dismisses the overlays and is consumed too. A click on an
        owner is left for that owner.

        Args:
            event: Event the root container is dispatching.

        Returns:
            Whether the rest of the tree should not also see ``event``.
        """
        popups = [
            popup for popup in self.iter_popups()
            if popup.visible and getattr(popup, '_rect', None) is not None
        ]
        if not popups:
            return False
        if event.type in _KEY_EVENTS:
            return _offer_keys(popups, event)
        pos = _pointer_pos(event)
        hit = _popup_at(popups, pos)
        if hit is not None and event.type in _POINTER_EVENTS:
            _focus_owner(hit, event)
            hit.handle_event(event, False)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not _owner_hit(popups, pos):
            _dismiss_popups(popups)
            # A click on another opener closes this list and still opens that one.
            return not _opener_at(self, pos)
        return False

    def _composite_popups(self) -> None:
        """Blit open overlays onto this container after its children.

        Only a parent-less container does this. That is the surface the
        application blits to the screen, so the overlay can extend outside
        the widget that opened it and still paint above its siblings.
        """
        if self.parent is not None or getattr(self, '_rect', None) is None:
            return
        origin = self.abs_rect
        for popup in self.iter_popups():
            popup.draw()
            if getattr(popup, 'image', None) is None or getattr(popup, '_rect', None) is None:
                continue
            dest = popup.abs_rect
            self.image.blit(popup.image, (dest.x - origin.x, dest.y - origin.y))


def _pointer_pos(event: pygame.event.Event) -> tuple[float, float] | None:
    if event.type == pygame.MOUSEWHEEL:
        pos = pygame.mouse.get_pos()
        return (pos[0], pos[1])
    pos = getattr(event, 'pos', None)
    if pos is None:
        return None
    return (pos[0], pos[1])


def _popup_at(popups: list[Widget], pos: tuple[float, float] | None) -> Widget | None:
    if pos is None:
        return None
    for popup in reversed(popups):
        if popup.abs_rect.collidepoint(pos):
            return popup
    return None


def _contains(widget: Widget, pos: tuple[float, float] | None) -> bool:
    if pos is None or getattr(widget, '_rect', None) is None:
        return False
    contains = getattr(widget, 'contains_point', None)
    if contains is not None:
        return bool(contains(pos))
    return widget.abs_rect.collidepoint(pos)


def _owner_hit(popups: list[Widget], pos: tuple[float, float] | None) -> bool:
    return any(popup.parent is not None and _contains(popup.parent, pos) for popup in popups)


def _offer_keys(popups: list[Widget], event: pygame.event.Event) -> bool:
    if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
        _dismiss_popups(popups)
        return False
    for popup in reversed(popups):
        if popup.handle_event(event, False):
            return True
    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
        _dismiss_popups(popups)
        return True
    return False


def _focus_owner(popup: Widget, event: pygame.event.Event) -> None:
    if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
        return
    owner = popup.parent
    if owner is not None and type(owner).dismiss_popup is not Widget.dismiss_popup:
        if owner.focusable:
            owner.focused = True
        return
    target = popup.focusable_at(event.pos)
    if target is not None:
        target.focused = True


def _dismiss_popups(popups: list[Widget]) -> None:
    owners: list[Widget] = []
    for popup in popups:
        owner = popup.parent
        if owner is None or owner in owners:
            continue
        owners.append(owner)
    for owner in owners:
        owner.dismiss_popup()


def _opener_at(root: Widget, pos: tuple[float, float] | None) -> bool:
    """Whether ``pos`` hits a widget that opens an overlay."""
    if pos is None:
        return False
    pending = [root]
    while pending:
        widget = pending.pop()
        opens = type(widget).dismiss_popup is not Widget.dismiss_popup
        holds = getattr(widget, '_popup_hold', None) is not None
        if widget.visible and (opens or holds) and _contains(widget, pos):
            return True
        pending.extend(widget.iter_style_children())
    return False
