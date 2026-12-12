import functools
import inspect
import typing

import pygame

from .style import TagSet

if typing.TYPE_CHECKING:
    from .container import Container
    from .style import StyleManager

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


_SIZE_KW = {
    'min_width', 'min_height', 'max_width', 'max_height', 'min_size', 'max_size',
}


class _Absent:
    """Marker for a styled property that had no value before the stylesheet."""

    def __repr__(self) -> str:
        return 'ABSENT'


_ABSENT = _Absent()


class _StyleState:
    """Per-widget stylesheet bookkeeping."""

    def __init__(self, owner: 'Widget'):
        self.manager: 'StyleManager | None' = None
        self.tags = TagSet(owner)
        self.css_id: str | None = None
        self.base: dict[str, object] = {}
        self.managed: set[str] = set()
        self.inline: set[str] = set()
        self.ready = False


@functools.cache
def _init_names(cls: type) -> frozenset[str]:
    """Explicit ``__init__`` parameter names for ``cls`` and its bases."""
    names: set[str] = set()
    for klass in cls.mro():
        init = klass.__dict__.get('__init__')
        if init is None:
            continue
        try:
            signature = inspect.signature(init)
        except (TypeError, ValueError):
            continue
        for name, param in signature.parameters.items():
            if name == 'self' or param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            names.add(name)
    return frozenset(names)


def _values_equal(left: object, right: object) -> bool:
    """Whether two style values are the same scalar, not an element-wise array."""
    compared = left == right
    return compared is True


class Widget:
    """Drawable UI element with per-axis layout limits and a cached image.

    ``min_width``, ``min_height``, ``max_width``, and ``max_height`` are the
    stored size limits. ``min_size`` and ``max_size`` are ``(width, height)``
    views of those values. A widget starts ``DIRTY_LAYOUT``. Changing a layout
    property raises that flag, and the flag propagates to ``parent``.

    ``bg_mask`` limits ``bg_color`` to the visible pixels of ``bg_image``.
    ``border_radius`` clips both the fill and ``bg_image`` to a rounded
    rectangle. Pixels outside that coverage are left transparent.

    ``focusable`` marks a widget that can take keyboard focus. ``focused``
    asks the parent containers to drop focus from every other widget.

    ``style_manager`` reapplies matching rules when ``parent``, ``tags``, or
    ``css_id`` change. ``tags`` are the names CSS class selectors match
    (``.menu`` matches the tag ``menu``). ``css_id`` is the name an id
    selector matches (``#save``).
    """

    image: pygame.Surface

    def __init__(self,
                 *,
                 visible: bool = True,
                 focusable: bool = False,
                 padding: float | tuple[float, float] = 0,
                 rect: pygame.FRect | None = None,
                 bg_color: pygame.typing.ColorLike = (0, 0, 0, 0),
                 bg_image: pygame.Surface | None = None,
                 bg_mask: bool = False,
                 border_radius: int = 0,
                 growth_rate: float | tuple[float, float] = 0.0,
                 shrink_rate: float | tuple[float, float] = 0.0,
                 **kw):
        """Create a widget.

        Size limits may be passed per axis, as pairs, or both. A per-axis
        keyword overrides the matching component of ``min_size`` or
        ``max_size``. Omitted limits default to no minimum (``0``) and a
        maximum of ``2**16 - 1``.

        Args:
            visible: Whether the widget is drawn and receives events.
            focusable: Whether this widget can take keyboard focus. Containers
                use this to decide where focus can land and where to send it.
            padding: Inset of the content area on each side. A single number
                applies to both axes; a pair is ``(x, y)``.
            rect: Initial rectangle. Left unset until a parent or subclass
                assigns one.
            bg_color: Fill color used by ``draw``.
            bg_image: Optional surface blitted over the fill at ``(0, 0)``.
            bg_mask: When true, apply ``bg_color`` only where ``bg_image`` is
                visible. Transparent image pixels, such as rounded corners,
                do not show the fill.
            border_radius: Clip ``bg_color`` and ``bg_image`` to a rounded
                rectangle of this radius, in pixels. ``0`` leaves them square.
            growth_rate: How readily a parent may grow this widget. A single
                number applies to both axes; a pair is ``(x, y)``.
            shrink_rate: How readily a parent may shrink this widget. Same
                forms as ``growth_rate``.
            **kw: ``min_width``, ``min_height``, ``max_width``, ``max_height``,
                ``min_size``, and ``max_size``. The pair arguments are
                ``(width, height)``.

        Raises:
            TypeError: If ``kw`` contains a name other than the size limits.
        """
        unknown = sorted(kw.keys() - _SIZE_KW)
        if unknown:
            if len(unknown) == 1:
                detail = f"an unexpected keyword argument {unknown[0]!r}"
            else:
                listed = ", ".join(repr(name) for name in unknown)
                detail = f"unexpected keyword arguments {listed}"
            raise TypeError(f"{type(self).__name__}.__init__() got {detail}")

        min_width, min_height = kw.pop('min_size', (0, 0))
        max_width, max_height = kw.pop('max_size', (_max_widget_size, _max_widget_size))

        self._parent = None
        self._style = _StyleState(self)
        self._dirty = DIRTY_LAYOUT
        self._visible = visible
        self._focusable = bool(focusable)
        self._focused = False
        self.padding = padding
        if rect:
            self.rect = rect
        self.bg_color = bg_color
        self.bg_image = bg_image
        self.bg_mask = bg_mask
        self.border_radius = border_radius
        self._coverage_cache: tuple[tuple[int, int], pygame.Surface, pygame.Surface] | None = None
        self._rounded_cache: tuple[tuple[int, int], int, pygame.Surface] | None = None
        self.growth_rate = growth_rate
        self.shrink_rate = shrink_rate
        self.min_width = kw.pop('min_width', min_width)
        self.min_height = kw.pop('min_height', min_height)
        self.max_width = kw.pop('max_width', max_width)
        self.max_height = kw.pop('max_height', max_height)
        self.event_handlers: dict[int, typing.Callable[[pygame.event.Event, bool], bool]] = {}
        self._style.ready = True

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
        self.dirty = max(self.dirty, DIRTY_CONTENT)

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
        self.dirty = DIRTY_LAYOUT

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
        self.dirty = DIRTY_LAYOUT

    @property
    def min_width(self) -> float:
        """Smallest width this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._min_width
    @min_width.setter
    def min_width(self, value: float):
        self._min_width = value
        self.dirty = DIRTY_LAYOUT

    @property
    def min_height(self) -> float:
        """Smallest height this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._min_height
    @min_height.setter
    def min_height(self, value: float):
        self._min_height = value
        self.dirty = DIRTY_LAYOUT

    @property
    def max_width(self) -> float:
        """Largest width this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._max_width
    @max_width.setter
    def max_width(self, value: float):
        self._max_width = value
        self.dirty = DIRTY_LAYOUT

    @property
    def max_height(self) -> float:
        """Largest height this widget may be given, in pixels.

        Setting this marks the widget ``DIRTY_LAYOUT``.
        """
        return self._max_height
    @max_height.setter
    def max_height(self, value: float):
        self._max_height = value
        self.dirty = DIRTY_LAYOUT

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

    @property
    def rect(self) -> pygame.FRect:
        """Position and size relative to the parent, or to the screen if none.

        Replacing it rebuilds ``inner_rect`` from ``padding``. A size change
        marks the widget ``DIRTY_LAYOUT`` and calls ``on_resize``.
        """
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
        """``rect`` translated into screen coordinates through ``parent``."""
        if self.parent:
            _p = self.parent.abs_rect
            return self.rect.move(_p.x, _p.y)
        else:
            return self.rect

    @property
    def parent(self) -> 'Container[typing.Any] | None':
        """Container that owns this widget, or ``None`` when it is unattached.

        Setting it marks both the previous and the new parent ``DIRTY_LAYOUT``.
        A stylesheet then restyles this widget, because ancestor selectors may
        now match a different set of rules, and restyles the siblings that
        followed it in the old parent.
        """
        return self._parent
    @parent.setter
    def parent(self, value: 'Container[typing.Any] | None'):
        if self._parent is value:
            return
        old_following = self._following_siblings()
        if self._parent is not None:
            self._parent.dirty = DIRTY_LAYOUT
        if value is not None:
            value.dirty = DIRTY_LAYOUT
        self._parent = value
        if self.style_manager is None and value is not None and value.style_manager is not None:
            self._set_style_manager(value.style_manager, restyle=False)
        if self._focused and value is not None:
            value.defocus_except(self)
        if not self._style.ready:
            return
        self.restyle_affected()
        for sibling in old_following:
            sibling.restyle()

    @property
    def style_manager(self) -> 'StyleManager | None':
        """Stylesheet that owns rules for this widget, or ``None``.

        Setting it registers the widget and its style children and reapplies
        rules. Children with no manager of their own follow this one. Clearing
        it restores properties the stylesheet had set.
        """
        return self._style.manager
    @style_manager.setter
    def style_manager(self, value: 'StyleManager | None'):
        self._set_style_manager(value, restyle=True)

    @property
    def tags(self) -> TagSet:
        """Tag names matched by CSS class selectors such as ``.menu``.

        Adding or removing a tag restyles this widget and the siblings that
        follow it. Assigning a collection replaces the whole set.
        """
        return self._style.tags
    @tags.setter
    def tags(self, values: typing.Iterable[str]):
        self._style.tags.replace(values)

    @property
    def css_id(self) -> str | None:
        """Id matched by a CSS id selector such as ``#save``, or ``None``."""
        return self._style.css_id
    @css_id.setter
    def css_id(self, value: str | None):
        if value is not None:
            value = str(value)
        if self._style.css_id == value:
            return
        self._style.css_id = value
        if self._style.ready:
            self.restyle_affected()

    @property
    def bg_color(self) -> pygame.typing.ColorLike:
        """Fill color drawn behind ``bg_image``. Changing it marks content dirty."""
        return self._bg_color
    @bg_color.setter
    def bg_color(self, value: pygame.typing.ColorLike):
        self._bg_color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def bg_image(self) -> pygame.Surface | None:
        """Optional surface blitted at ``(0, 0)`` after the fill.

        Changing it marks content dirty. With ``bg_mask``, only its visible
        pixels receive ``bg_color``.
        """
        return self._bg_image
    @bg_image.setter
    def bg_image(self, value: pygame.Surface | None):
        self._bg_image = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def bg_mask(self) -> bool:
        """Whether ``bg_color`` is limited to the visible pixels of ``bg_image``.

        Transparent parts of the image do not show the fill, which keeps
        rounded image corners from sitting on a square of color. Has no effect
        without ``bg_image``. Changing it marks content dirty.
        """
        return self._bg_mask
    @bg_mask.setter
    def bg_mask(self, value: bool):
        self._bg_mask = bool(value)
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def border_radius(self) -> int:
        """Radius, in pixels, used to clip ``bg_color`` and ``bg_image``.

        ``0`` disables the clip. Pixels outside the rounded rectangle are
        cleared. Changing it marks content dirty.
        """
        return self._border_radius
    @border_radius.setter
    def border_radius(self, value: int):
        self._border_radius = max(0, int(value))
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def visible(self) -> bool:
        """Whether ``draw`` and ``handle_event`` do any work.

        Hiding the widget clears ``image``, drops focus, and marks content dirty.
        """
        return self._visible
    @visible.setter
    def visible(self, value: bool):
        self._visible = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)
        if not value:
            self.defocus()
            self.image.fill((0, 0, 0, 0))

    @property
    def focusable(self) -> bool:
        """Whether focus can land on this widget and be sent here.

        Containers skip widgets that are not focusable when moving focus.
        Clearing this drops focus if the widget currently has it.
        """
        return self._focusable
    @focusable.setter
    def focusable(self, value: bool):
        self._focusable = bool(value)
        if not self._focusable:
            self.defocus()

    @property
    def focused(self) -> bool:
        """Whether this widget holds keyboard focus.

        Setting this true does nothing unless ``focusable`` is set. It clears
        focus from descendants, then asks each parent container to defocus
        every widget outside this branch so only one widget in the tree is
        focused.
        """
        return self._focused
    @focused.setter
    def focused(self, value: bool):
        value = bool(value)
        if value:
            if not self._focusable or self._focused:
                return
            self._defocus_descendants()
            if self.parent is not None:
                self.parent.defocus_except(self)
            self._focused = True
        else:
            if not self._focused:
                return
            self._focused = False
        self.dirty = max(self.dirty, DIRTY_CONTENT)
        self.on_focus_changed(self._focused)

    @property
    def dirty(self) -> DirtyFlag:
        """Redraw/layout flag: ``DIRTY_NONE``, ``DIRTY_CONTENT``, or ``DIRTY_LAYOUT``.

        Assigning a flag also raises the parent's flag to at least that level.
        """
        return self._dirty
    @dirty.setter
    def dirty(self, value: DirtyFlag):
        self._dirty: DirtyFlag = value
        if self.parent:
            self.parent.dirty = max(self.parent.dirty, value)

    def _coverage_mask(self) -> pygame.Surface:
        """White copy of ``bg_image`` whose alpha matches the image coverage.

        ``BLEND_RGBA_MULT`` with this mask scales the destination alpha and
        writes zero where the image is transparent. The color fill already
        replaced the previous frame, so those pixels do not need a separate
        transparent fill.
        """
        image = self.bg_image
        assert image is not None
        size = self.image.get_size()
        cached = self._coverage_cache
        if cached is not None and cached[0] == size and cached[1] is image:
            return cached[2]
        mask = pygame.Surface(size, pygame.SRCALPHA)
        mask.blit(image, (0, 0))
        mask.fill((255, 255, 255, 255), special_flags=pygame.BLEND_RGB_MAX)
        self._coverage_cache = (size, image, mask)
        return mask

    def _rounded_mask(self) -> pygame.Surface:
        """White rounded rectangle used to stencil the background.

        Corners outside the radius stay transparent. Multiplying the painted
        background by this mask clears them.
        """
        size = self.image.get_size()
        radius = self.border_radius
        cached = self._rounded_cache
        if cached is not None and cached[0] == size and cached[1] == radius:
            return cached[2]
        mask = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(
            mask, (255, 255, 255, 255), pygame.Rect((0, 0), size), border_radius=radius,
        )
        self._rounded_cache = (size, radius, mask)
        return mask

    def draw(self):
        """Paint ``bg_color`` and ``bg_image`` into ``image``, then clear ``dirty``.

        The fill replaces the previous frame. ``bg_mask`` and ``border_radius``
        then multiply by a mask (:data:`pygame.BLEND_RGBA_MULT`) so pixels
        outside the image coverage or the rounded rectangle become transparent
        without a separate clear.

        Does nothing when the widget is hidden or already clean. Subclasses
        that add content should call this first.
        """
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        self.image.fill(self.bg_color)
        if self.bg_mask and self.bg_image is not None:
            self.image.blit(self._coverage_mask(), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        if self.bg_image is not None:
            self.image.blit(self.bg_image, (0, 0))
        if self.border_radius:
            self.image.blit(self._rounded_mask(), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self.dirty = DIRTY_NONE

    def _defocus_descendants(self) -> None:
        """Drop focus from descendants. Containers override this."""

    def defocus(self) -> None:
        """Drop focus from this widget without notifying parents."""
        if not self._focused:
            return
        self._focused = False
        self.dirty = max(self.dirty, DIRTY_CONTENT)
        self.on_focus_changed(False)

    def on_focus_changed(self, focused: bool) -> None:
        """Hook called after ``focused`` changes. ``focused`` is the new state."""

    def iter_focusable(self) -> typing.Iterator['Widget']:
        """Yield this widget when it is visible and focusable.

        Containers yield their focusable descendants as well, in child order.
        """
        if self.visible and self.focusable:
            yield self

    def focusable_at(self, pos: tuple[float, float]) -> 'Widget | None':
        """Return the focusable widget at screen position ``pos``.

        A focusable widget that contains ``pos`` returns itself. Containers
        offer a descendant first, which is where a click should send focus.
        """
        if (self.visible and self.focusable and getattr(self, '_rect', None) is not None
                and self.abs_rect.collidepoint(pos)):
            return self
        return None

    def focus_target(self) -> 'Widget | None':
        """Return the widget that should receive focus offered to this one.

        Visible focusable widgets return themselves. Containers prefer the
        widget that already holds focus, then the first focusable descendant.
        """
        if self.visible and self.focusable:
            return self
        return None

    def focused_widget(self) -> 'Widget | None':
        """Return the focused widget in this subtree, or ``None``."""
        if self._focused:
            return self
        return None

    def take_focus(self) -> bool:
        """Focus ``focus_target`` and return whether a widget holds focus."""
        target = self.focus_target()
        if target is None:
            return False
        if target is not self:
            return target.take_focus()
        self.focused = True
        return self.focused

    def cycle_focus(self, reverse: bool = False) -> bool:
        """Move focus to the next focusable widget in this tree.

        The walk starts at the root. ``reverse`` moves backward. Returns
        whether a widget holds focus afterward.
        """
        root: Widget = self
        while root.parent is not None:
            root = root.parent
        items = list(root.iter_focusable())
        if not items:
            return False
        current = next((widget for widget in items if widget.focused), None)
        if current is None:
            target = items[-1] if reverse else items[0]
        else:
            step = -1 if reverse else 1
            target = items[(items.index(current) + step) % len(items)]
        target.focused = True
        return True

    def update(self, dt: float):
        """Advance the widget by ``dt`` seconds. The base implementation does nothing."""
        ...

    def on_resize(self, old_rect: pygame.FRect | None, new_rect: pygame.FRect):
        """Allocate a new ``image`` after ``rect`` changes size.

        ``old_rect`` is ``None`` the first time a rectangle is assigned.
        """
        self.image = pygame.Surface(new_rect.size, pygame.SRCALPHA)

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Dispatch ``event`` to the handler registered for its type.

        Returns ``False`` when the widget is hidden, when no handler is
        registered, or when the handler declines the event. ``received`` is
        ``True`` when an earlier widget already consumed it.
        """
        if not self.visible:
            return False
        if event.type in self.event_handlers:
            return self.event_handlers[event.type](event, received)
        return False

    def iter_style_children(self) -> typing.Iterator['Widget']:
        """Yield child widgets that selectors and the style manager should see.

        The base widget has no children. Containers yield their children, and
        ``Button`` yields its content. Override this when a subclass parents
        widgets that descendant selectors should match.
        """
        return iter(())

    def restyle(self) -> None:
        """Reapply stylesheet rules to this widget and its style children."""
        manager = self._style.manager
        if manager is not None:
            manager.apply(self)
        for child in self.iter_style_children():
            child.restyle()

    def restyle_affected(self) -> None:
        """Restyle this subtree and the siblings that follow this widget.

        Following siblings are included because ``+`` and ``~`` selectors
        depend on this widget's tags, id, and type.
        """
        if not self._style.ready:
            return
        following = self._following_siblings()
        self.restyle()
        for sibling in following:
            sibling.restyle()

    def claim_styled(self, name: str) -> None:
        """Mark ``name`` as set by the stylesheet with nothing to restore."""
        self._style.managed.add(name)
        self._style.base[name] = _ABSENT

    def apply_styles(self, styles: typing.Mapping[str, object]) -> None:
        """Set stylesheet properties, and restore any that no longer match.

        Names in ``_style.inline`` were passed by the caller when the widget
        was built and are left alone. A property the stylesheet stops setting
        goes back to the value it had before the stylesheet first set it.
        """
        self._drop_unmatched_styles(styles)
        for name, value in styles.items():
            if name in self._style.inline:
                continue
            if name not in self._style.managed:
                self._remember_style_base(name)
            current = getattr(self, name, _ABSENT)
            if not _values_equal(current, value):
                setattr(self, name, value)

    def _drop_unmatched_styles(self, styles: typing.Mapping[str, object]) -> None:
        for name in list(self._style.managed):
            if name in styles and name not in self._style.inline:
                continue
            self._style.managed.remove(name)
            previous = self._style.base.pop(name, _ABSENT)
            if previous is _ABSENT or name in self._style.inline:
                continue
            if not _values_equal(getattr(self, name, _ABSENT), previous):
                setattr(self, name, previous)

    def _remember_style_base(self, name: str) -> None:
        if not self._accepts_style(name):
            raise AttributeError(f'{type(self).__name__} cannot take style property {name!r}')
        try:
            self._style.base[name] = getattr(self, name)
        except AttributeError:
            self._style.base[name] = _ABSENT
        self._style.managed.add(name)

    def _accepts_style(self, name: str) -> bool:
        return hasattr(type(self), name) or name in self.__dict__ or name in _init_names(type(self))

    def _set_style_manager(self, value: 'StyleManager | None', *, restyle: bool) -> None:
        old = self._style.manager
        if old is value:
            if restyle and self._style.ready:
                self.restyle_affected()
            return
        if old is not None:
            old.unbind(self)
        self._style.manager = value
        if value is None:
            self.apply_styles({})
        else:
            value.bind(self)
        for child in list(self.iter_style_children()):
            if child.style_manager is None or child.style_manager is old:
                child._set_style_manager(value, restyle=False)
        if restyle and self._style.ready:
            self.restyle_affected()

    def _following_siblings(self) -> list['Widget']:
        parent = self._parent
        if parent is None:
            return []
        children = getattr(parent, 'children', None)
        if not isinstance(children, dict) or self not in children:
            return []
        ordered = list(children)
        return ordered[ordered.index(self) + 1:]
