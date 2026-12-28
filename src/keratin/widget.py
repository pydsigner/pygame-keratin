"""Drawable widgets, focus, and the style properties they share."""

import functools
import inspect
import typing

import pygame

from .background import Background
from .geometry import DIRTY_CONTENT, DIRTY_LAYOUT, DIRTY_NONE, BoxMixin, DirtyFlag
from .style import TagSet

if typing.TYPE_CHECKING:
    from .style import StyleManager

MAX_WIDGET_SIZE = 2**16 - 1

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
        self.manager: StyleManager | None = None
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


class Widget(BoxMixin):
    """Drawable UI element with per-axis layout limits and a cached image.

    ``min_width``, ``min_height``, ``max_width``, and ``max_height`` are the
    stored size limits. ``min_size`` and ``max_size`` are ``(width, height)``
    views of those values. A widget starts ``DIRTY_LAYOUT``. Changing a layout
    property raises that flag, and the flag propagates to ``parent``.

    ``background`` paints the widget: color, gradient, and image layers, plus
    the corner radius. An image layer can mask the layers under it. The
    background follows ``rect``, so a resize is painted at the new size.
    ``border_width`` and ``border_color`` draw a stroke inside that same
    rounded rectangle. The stroke does not inset the content.

    Font fields (``font_family``, ``font_size``, ``font_weight``,
    ``font_italic``, ``outline_color``, and ``outline_width``) inherit from
    ``parent`` when they are left unset. Setting a family on a root container
    therefore reaches the text inside it. Weight of 600 or more is bold.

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
                 padding_x: float | None = None,
                 padding_y: float | None = None,
                 rect: pygame.FRect | None = None,
                 pos: tuple[float, float] | None = None,
                 size: tuple[float, float] | None = None,
                 x: float | None = None,
                 y: float | None = None,
                 width: float | None = None,
                 height: float | None = None,
                 background: Background | None = None,
                 border_width: int = 0,
                 border_color: pygame.typing.ColorLike = (0, 0, 0),
                 growth_rate: float | tuple[float, float] = 0.0,
                 shrink_rate: float | tuple[float, float] = 0.0,
                 font_family: str | None = None,
                 font_size: int | None = None,
                 font_weight: int | None = None,
                 font_italic: bool | None = None,
                 outline_color: pygame.typing.ColorLike | None = None,
                 outline_width: int | None = None,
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
            padding_x: Horizontal inset. Overrides the x component of ``padding``.
            padding_y: Vertical inset. Overrides the y component of ``padding``.
            rect: Initial rectangle. Left unset until a parent or subclass
                assigns one.
            pos: Initial ``(x, y)``. Overrides ``rect`` position.
            size: Initial ``(width, height)``. Overrides ``rect`` size.
            x: Left edge of ``rect``. Overrides ``pos`` and ``rect.x``.
            y: Top edge of ``rect``. Overrides ``pos`` and ``rect.y``.
            width: Width of ``rect``. Overrides ``size`` and ``rect.w``.
            height: Height of ``rect``. Overrides ``size`` and ``rect.h``.
            background: Layers and corner radius painted by ``draw``. The
                default is an empty stack, which leaves the widget transparent.
            border_width: Stroke width in pixels, drawn inside ``rect`` along
                the background's corner radius. ``0`` draws no border.
            border_color: Color of that stroke.
            growth_rate: How readily a parent may grow this widget. A single
                number applies to both axes; a pair is ``(x, y)``.
            shrink_rate: How readily a parent may shrink this widget. Same
                forms as ``growth_rate``.
            font_family: Typeface name. ``None`` inherits from ``parent``.
            font_size: Size in pixels. ``None`` inherits from ``parent``.
            font_weight: ``400`` is regular and ``600`` or more is bold.
                ``None`` inherits from ``parent``.
            font_italic: Whether the typeface is italic. ``None`` inherits.
            outline_color: Color of the text stroke. ``None`` inherits.
            outline_width: Stroke width in pixels. ``0`` draws no stroke.
                ``None`` inherits from ``parent``.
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
        max_width, max_height = kw.pop('max_size', (MAX_WIDGET_SIZE, MAX_WIDGET_SIZE))

        self._parent = None
        self._popup_hold = None
        self._style = _StyleState(self)
        self._dirty = DIRTY_LAYOUT
        self._visible = visible
        self._focusable = bool(focusable)
        self._focused = False
        self.padding = padding
        if padding_x is not None:
            self.padding_x = padding_x
        if padding_y is not None:
            self.padding_y = padding_y
        if pos is not None:
            x = pos[0] if x is None else x
            y = pos[1] if y is None else y
        if size is not None:
            width = size[0] if width is None else width
            height = size[1] if height is None else height
        self._place_initial(rect, x, y, width, height)
        self.background = background if background is not None else Background()
        self.border_width = border_width
        self.border_color = border_color
        self._font_family = font_family
        self._font_size = font_size
        self._font_weight = font_weight
        self._font_italic = font_italic
        self._outline_color = outline_color
        self._outline_width = outline_width
        self.growth_rate = growth_rate
        self.shrink_rate = shrink_rate
        self.min_width = kw.pop('min_width', min_width)
        self.min_height = kw.pop('min_height', min_height)
        self.max_width = kw.pop('max_width', max_width)
        self.max_height = kw.pop('max_height', max_height)
        self.event_handlers: dict[int, typing.Callable[[pygame.event.Event, bool], bool]] = {}
        self._scale = 1.0
        self._style.ready = True

    @property
    def rect(self) -> pygame.FRect:
        """Position and size relative to the parent, or to the screen if none.

        Replacing it rebuilds ``inner_rect`` from ``padding``. A size change
        marks the widget ``DIRTY_LAYOUT`` and calls ``on_resize``.
        """
        return self._rect
    @rect.setter
    def rect(self, value: pygame.FRect):
        self._assign_rect(value)

    def _assign_rect(self, value: pygame.FRect) -> None:
        """Store ``value`` as ``rect`` and refresh ``inner_rect``.

        A size change marks the widget ``DIRTY_LAYOUT`` and calls ``on_resize``.
        Subclasses that replace the ``rect`` property call this to keep that
        behavior, then do their own follow-up work.
        """
        old_rect = getattr(self, '_rect', None)
        self._rect = value
        self.inner_rect = value.inflate(self.padding[0] * -2, self.padding[1] * -2)
        if old_rect is None or self._rect.size != old_rect.size:
            self.dirty = DIRTY_LAYOUT
            self.on_resize(old_rect, self._rect)

    @property
    def abs_rect(self) -> pygame.FRect:
        """``rect`` translated into screen coordinates through ``parent``."""
        if self.parent:
            _p = self.parent.abs_rect
            return self.rect.move(_p.x, _p.y)
        return self.rect

    @property
    def parent(self) -> 'Widget | None':
        """Widget that owns this one, or ``None`` when it is unattached.

        A container parent places this widget. A button parent owns its
        content. Setting the parent marks both the previous and the new parent
        ``DIRTY_LAYOUT``. A stylesheet then restyles this widget, because
        ancestor selectors may now match a different set of rules, and restyles
        the siblings that followed it in the old parent.
        """
        return self._parent
    @parent.setter
    def parent(self, value: 'Widget | None'):
        if self._parent is value:
            return
        old_following = self._following_siblings()
        if self._parent is not None:
            self._parent.dirty = DIRTY_LAYOUT
        if value is not None:
            value.dirty = DIRTY_LAYOUT
        self._parent = value
        self._notify_font()
        if self.style_manager is None and value is not None and value.style_manager is not None:
            self._set_style_manager(value.style_manager, restyle=False)
        if self._focused and value is not None:
            value.defocus_except(self)
        if value is not None and self._scale != value._scale:
            self.scale = value._scale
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
    def background(self) -> Background:
        """Layers and corner radius painted by ``draw``.

        Assigning a background copies it onto this widget. Later changes to
        the assigned object do not affect the widget; change ``layers`` or
        ``radius`` on the returned object instead.
        """
        return self._background
    @background.setter
    def background(self, value: Background):
        self._background = value.copy()
        self._background.bind(self, self._background_changed)
        self._background_changed()

    def _background_changed(self) -> None:
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def border_radius(self) -> int:
        """Corner radius of ``background``, in pixels."""
        return self.background.radius
    @border_radius.setter
    def border_radius(self, value: int):
        self.background.radius = value

    @property
    def border_width(self) -> int:
        """Border stroke width in pixels. ``0`` draws no border.

        The stroke is painted inside ``rect`` and follows ``background.radius``.
        It does not change ``padding`` or ``inner_rect``.
        """
        return self._border_width
    @border_width.setter
    def border_width(self, value: int):
        self._border_width = max(0, int(value))
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def border_color(self) -> tuple[int, int, int, int]:
        """Border stroke color as ``(r, g, b, a)``."""
        return self._border_color
    @border_color.setter
    def border_color(self, value: pygame.typing.ColorLike):
        color = pygame.Color(value)
        self._border_color = (color.r, color.g, color.b, color.a)
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    def _paint_border(self) -> None:
        width = self._border_width
        if width <= 0 or getattr(self, '_rect', None) is None:
            return
        size = self.image.get_size()
        if size[0] <= 0 or size[1] <= 0:
            return
        radius = min(self.background.radius, size[0] // 2, size[1] // 2)
        stroke = min(width, max(1, size[0] // 2), max(1, size[1] // 2))
        pygame.draw.rect(
            self.image,
            self._border_color,
            pygame.Rect((0, 0), size),
            width=stroke,
            border_radius=radius,
        )

    def _inherited(self, name: str, default: typing.Any) -> typing.Any:
        widget: Widget | None = self
        while widget is not None:
            if name in widget.__dict__ and widget.__dict__[name] is not None:
                return widget.__dict__[name]
            widget = widget.parent
        return default

    def _set_font_field(self, name: str, value: typing.Any) -> None:
        if self.__dict__.get(name) == value:
            return
        self.__dict__[name] = value
        self._notify_font()

    def _notify_font(self) -> None:
        self.on_font_changed()
        for child in list(self.iter_style_children()):
            child._notify_font()

    def on_font_changed(self) -> None:
        """Redraw after a local or inherited font field changes.

        Text widgets override this to render again. The base widget only
        marks its content dirty.
        """
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def font_family(self) -> str:
        """Typeface name. Unset values come from ``parent``, then the default
        Pygame font."""
        return self._inherited('_font_family', None)
    @font_family.setter
    def font_family(self, value: str | None):
        self._set_font_field('_font_family', None if value is None else str(value))

    @property
    def scale(self) -> float:
        """Multiplier applied to this widget's pixel sizes, including stylesheet pixels."""
        return self._scale

    @scale.setter
    def scale(self, value: float):
        """Resize this widget and its style children by ``scale``.

        ``scale`` is measured from the widget's unscaled size of 1. Stylesheet
        rules keep using their original pixel values; applying them multiplies
        those pixels by this scale. Text is rendered again at the scaled font
        size.

        Args:
            value: New scale. ``1`` is the size the widget was built at.

        Raises:
            ValueError: If ``value`` is not positive.
        """
        if value <= 0:
            raise ValueError(f'scale must be positive, not {value!r}')
        if value != self._scale:
            ratio = value / self._scale
            self._scale = value
            self._scale_metrics(ratio)
        for child in self.iter_style_children():
            child.scale = value

    def _scale_metrics(self, ratio: float) -> None:
        """Multiply this widget's current pixel metrics by ``ratio``."""
        self.padding = (self.padding[0] * ratio, self.padding[1] * ratio)
        if self.border_width:
            self.border_width = max(1, round(self.border_width * ratio))
        if self.background.radius:
            self.background.radius = max(1, round(self.background.radius * ratio))
        if self._font_size is not None:
            self.font_size = max(1, round(self._font_size * ratio))
        if self._outline_width:
            self._outline_width = max(1, round(self._outline_width * ratio))
        if self.min_width:
            self.min_width *= ratio
        if self.min_height:
            self.min_height *= ratio
        if self.max_width < MAX_WIDGET_SIZE:
            self.max_width *= ratio
        if self.max_height < MAX_WIDGET_SIZE:
            self.max_height *= ratio
        if getattr(self, '_rect', None) is not None:
            self.rect = pygame.FRect(self.rect.x, self.rect.y, self.rect.w * ratio, self.rect.h * ratio)
        spacing = getattr(self, 'spacing', None)
        if isinstance(spacing, (int, float)):
            self.spacing = spacing * ratio
        bar_size = getattr(self, 'bar_size', None)
        if isinstance(bar_size, (int, float)):
            self.bar_size = bar_size * ratio
        self._scale_style_bases(ratio)
        self.dirty = max(self.dirty, DIRTY_LAYOUT)

    def _scale_style_bases(self, ratio: float) -> None:
        for name, value in list(self._style.base.items()):
            if value is _ABSENT:
                continue
            self._style.base[name] = self._scaled_style(name, value, ratio)

    def _scaled_style(self, name: str, value: object, scale: float | None = None) -> object:
        """Return ``value`` with pixel amounts multiplied by ``scale``."""
        factor = self._scale if scale is None else scale
        if factor == 1 or value is _ABSENT:
            return value
        if name == 'padding' and isinstance(value, tuple):
            return (value[0] * factor, value[1] * factor)
        if name in {'font_size', 'border_width', 'border_radius', 'outline_width'} and isinstance(value, (int, float)):
            scaled = max(1, round(value * factor)) if value else 0
            return scaled
        if name in {
            'width', 'height', 'min_width', 'min_height', 'max_width', 'max_height',
        } and isinstance(value, (int, float)):
            return value * factor
        if name in {'min_size', 'max_size'} and isinstance(value, tuple):
            return (value[0] * factor, value[1] * factor)
        if name == 'background' and isinstance(value, Background) and value.radius:
            scaled = value.copy()
            scaled.radius = max(1, round(value.radius * factor))
            return scaled
        return value

    @property
    def font_size(self) -> int:
        """Font size in pixels. Unset values come from ``parent``, then ``16``."""
        return self._inherited('_font_size', 16)
    @font_size.setter
    def font_size(self, value: int | None):
        self._set_font_field('_font_size', None if value is None else int(value))

    @property
    def font_weight(self) -> int:
        """Font weight. ``600`` and above is bold. Unset values inherit, then ``400``."""
        return self._inherited('_font_weight', 400)
    @font_weight.setter
    def font_weight(self, value: int | None):
        self._set_font_field('_font_weight', None if value is None else int(value))

    @property
    def font_italic(self) -> bool:
        """Whether text is italic. Unset values inherit, then ``False``."""
        return self._inherited('_font_italic', False)
    @font_italic.setter
    def font_italic(self, value: bool | None):
        self._set_font_field('_font_italic', None if value is None else bool(value))

    @property
    def outline_color(self) -> pygame.typing.ColorLike | None:
        """Text stroke color. Unset values inherit, then no stroke color."""
        return self._inherited('_outline_color', None)
    @outline_color.setter
    def outline_color(self, value: pygame.typing.ColorLike | None):
        self._set_font_field('_outline_color', value)

    @property
    def outline_width(self) -> int:
        """Text stroke width in pixels. Unset values inherit, then ``0``."""
        return self._inherited('_outline_width', 0)
    @outline_width.setter
    def outline_width(self, value: int | None):
        self._set_font_field('_outline_width', None if value is None else max(0, int(value)))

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

    def draw(self):
        """Paint ``background`` into ``image``, then clear ``dirty``.

        Does nothing when the widget is hidden or already clean. Subclasses
        that add content should call this first.
        """
        if not self.visible or self.dirty == DIRTY_NONE or getattr(self, '_rect', None) is None:
            return
        self.background.paint(self.image)
        self._paint_border()
        self.dirty = DIRTY_NONE

    def _defocus_descendants(self) -> None:
        """Drop focus from descendants. Containers override this."""

    def defocus_except(self, keep: 'Widget') -> None:
        """Defocus every descendant except ``keep``, then tell our parent.

        Descendants are the widgets ``iter_style_children`` yields. Parent
        widgets repeat the same exclusion so the rest of the tree loses focus.

        Args:
            keep: Widget that is taking focus, or an ancestor of it.
        """
        for child in list(self.iter_style_children()):
            if child is not keep:
                child.defocus()
        if self.parent is not None:
            self.parent.defocus_except(self)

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

        Args:
            pos: Screen coordinates of the pointer.

        Returns:
            This widget when it is focusable and contains ``pos``, or ``None``.
        """
        if (self.visible and self.focusable and getattr(self, '_rect', None) is not None
                and self.abs_rect.collidepoint(pos)):
            return self
        return None

    def focus_target(self) -> 'Widget | None':
        """Return the widget that should receive focus offered to this one.

        Visible focusable widgets return themselves. Containers prefer the
        widget that already holds focus, then the first focusable descendant.

        Returns:
            The widget that should take focus, or ``None``.
        """
        if self.visible and self.focusable:
            return self
        return None

    def focused_widget(self) -> 'Widget | None':
        """Return the focused widget in this subtree, or ``None``.

        Returns:
            This widget when it holds focus, or ``None``.
        """
        if self._focused:
            return self
        return None

    def take_focus(self) -> bool:
        """Focus ``focus_target`` and return whether a widget holds focus.

        Returns:
            Whether a widget in this subtree holds focus after the call.
        """
        target = self.focus_target()
        if target is None:
            return False
        if target is not self:
            return target.take_focus()
        self.focused = True
        return self.focused

    def cycle_focus(self, reverse: bool = False) -> bool:
        """Move focus to the next focusable widget in this tree.

        The walk starts at the root.

        Args:
            reverse: Move backward through the focusable widgets.

        Returns:
            Whether a widget holds focus afterward.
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

    def update(self, dt: float, /):
        """
        Advance the widget by ``dt`` seconds. The base implementation does nothing.
        """

    def layout(self) -> None:
        """Arrange this widget's contents for the current ``rect``.

        The base widget has nothing to place. Containers override this to
        place children, then settle any descendant whose size just changed.
        """

    def on_resize(self, old_rect: pygame.FRect | None, new_rect: pygame.FRect):
        """Allocate a new ``image`` after ``rect`` changes size.

        Args:
            old_rect: Previous rectangle, or ``None`` the first time one is assigned.
            new_rect: Rectangle that was just assigned.
        """
        self.image = pygame.Surface(new_rect.size, pygame.SRCALPHA)

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Dispatch ``event`` to the handler registered for its type.

        Args:
            event: Event to dispatch.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            ``False`` when the widget is hidden, when no handler is registered,
            or when the handler declines the event. Otherwise the handler's result.
        """
        if not self.visible:
            return False
        if event.type in self.event_handlers:
            return self.event_handlers[event.type](event, received)
        return False

    def iter_style_children(self) -> typing.Iterator['Widget']:
        """Yield child widgets that selectors and the style manager should see.

        The base widget yields the overlay it holds, if any. Containers also
        yield their children. Override this when a subclass parents widgets
        that descendant selectors should match.

        Yields:
            The held overlay, when this widget holds one.
        """
        if self._popup_hold is not None:
            yield self._popup_hold

    def hold_popup(self, popup: 'Widget | None') -> None:
        """Remember ``popup`` as the overlay this widget opens.

        The overlay is not a layout child. Style walks include it, and
        ``iter_popups`` yields it while it is visible.

        Args:
            popup: Overlay to hold, or ``None`` to drop the current one.
        """
        self._popup_hold = popup

    def held_popup(self) -> 'Widget | None':
        """Overlay this widget holds, or ``None``.

        Returns:
            The overlay passed to ``hold_popup``, or ``None``.
        """
        return self._popup_hold

    def dismiss_popup(self) -> None:
        """Close an overlay this widget opened.

        The base widget closes a held :class:`~keratin.popup.Popup`. A control
        that opens its own list, such as a drop-down menu, overrides this. A
        click outside that list calls it on the control that opened the list.
        """
        popup = self._popup_hold
        close = getattr(popup, 'close', None)
        if callable(close):
            close()

    def iter_popups(self) -> typing.Iterator['Widget']:
        """Yield open overlays in this subtree, front-most last.

        Hidden widgets are skipped, and so are their descendants. The overlay
        is not a layout child. A container with no parent draws these after
        its own children and offers them pointer events first.

        Yields:
            Open overlays from this widget and its style children.
        """
        if not self.visible:
            return
        yield from self._own_popups()
        for child in self.iter_style_children():
            yield from child.iter_popups()

    def _own_popups(self) -> typing.Iterator['Widget']:
        """Yield the overlay this widget itself has open, if any."""
        popup = self._popup_hold
        if popup is None or not popup.visible or getattr(popup, '_rect', None) is None:
            return
        yield popup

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
        """Mark ``name`` as set by the stylesheet with nothing to restore.

        Args:
            name: Widget attribute the stylesheet now owns.
        """
        self._style.managed.add(name)
        self._style.base[name] = _ABSENT

    def apply_styles(self, styles: typing.Mapping[str, object]) -> None:
        """Set stylesheet properties, and restore any that no longer match.

        Names in ``_style.inline`` were passed by the caller when the widget
        was built and are left alone. A property the stylesheet stops setting
        goes back to the value it had before the stylesheet first set it.

        Args:
            styles: Property names and the values the stylesheet wants set.

        Raises:
            TypeError: If ``border_radius`` is not a number.
        """
        self._drop_unmatched_styles(styles)
        pending = dict(styles)
        radius = pending.pop('border_radius', _ABSENT)
        for name, value in pending.items():
            if name in self._style.inline:
                continue
            if name not in self._style.managed:
                self._remember_style_base(name)
            value = self._scaled_style(name, value)
            current = getattr(self, name, _ABSENT)
            if not _values_equal(current, value):
                setattr(self, name, value)
        if radius is _ABSENT or 'background' in self._style.inline or 'border_radius' in self._style.inline:
            return
        if 'border_radius' not in self._style.managed:
            self._remember_style_base('border_radius')
        scaled = self._scaled_style('border_radius', radius)
        if isinstance(scaled, bool) or not isinstance(scaled, (int, float)):
            raise TypeError(f'border_radius must be an int, not {scaled!r}')
        if not _values_equal(self.border_radius, scaled):
            self.border_radius = int(scaled)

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
