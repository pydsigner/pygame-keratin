"""Clickable widgets.

:class:`Button` holds one child and paints a background for the normal, hover,
and pressed states. It does not pack or grid that child: the child sits in the
padded area, and the button sizes itself around the child until a parent
assigns a rectangle.

:class:`TextButton` is that container with a single
:class:`~keratin.label.Label`, for the common case of a text label.
"""

import typing

import pygame

from .background import Background, fill
from .container import Container
from .label import Label
from .widget import (
    ALIGN_LEFT,
    ALIGN_TOP,
    DIRTY_CONTENT,
    DIRTY_LAYOUT,
    AlignHorizontal,
    AlignVertical,
    Widget,
)

ButtonState = typing.Literal[0, 1, 2]
BUTTON_NORMAL: ButtonState = 0
BUTTON_HOVER: ButtonState = 1
BUTTON_PRESSED: ButtonState = 2


class RoundedHitMixin:
    """Hit test that follows the widget's rounded background.

    A point inside ``rect`` but outside ``background.radius`` is not a hit.
    Radius ``0`` keeps the plain rectangle test.
    """

    def contains_point(self, pos: tuple[float, float]) -> bool:
        """Whether screen position ``pos`` lies inside the rounded rectangle.

        Args:
            pos: Screen coordinates to test.

        Returns:
            ``True`` when ``pos`` is inside the rounded background.
        """
        widget = typing.cast(Widget, self)
        if getattr(widget, '_rect', None) is None:
            return False
        rect = widget.abs_rect
        if not rect.collidepoint(pos):
            return False
        radius = min(float(widget.background.radius), rect.w / 2, rect.h / 2)
        if radius <= 0:
            return True
        x = pos[0] - rect.x
        y = pos[1] - rect.y
        cx = radius if x < radius else min(x, rect.w - radius)
        cy = radius if y < radius else min(y, rect.h - radius)
        dx = x - cx
        dy = y - cy
        return dx * dx + dy * dy <= radius * radius


def _state_backgrounds(
        value: typing.Mapping[ButtonState, Background] | None,
) -> dict[ButtonState, Background]:
    backgrounds: dict[ButtonState, Background] = {
        BUTTON_NORMAL: fill((128, 128, 128)),
        BUTTON_HOVER: fill((96, 96, 96)),
        BUTTON_PRESSED: fill((64, 64, 64)),
    }
    if not value:
        return backgrounds
    for state, background in value.items():
        if not isinstance(background, Background):
            raise TypeError(f'background for state {state} must be a Background')
        backgrounds[state] = background
    return backgrounds


class Button(RoundedHitMixin, Container):
    """Button that displays one child widget.

    ``backgrounds`` maps ``BUTTON_NORMAL``, ``BUTTON_HOVER``, and
    ``BUTTON_PRESSED`` to the background shown in that state. Omitted states
    keep the gray defaults. A stylesheet can override those with ``:hover``
    and ``:pressed`` instead of filling this map. Hover and clicks use the
    rounded rectangle from ``background.radius``. ``command`` is called with
    the mouse-up event when a press is released over that shape.
    """

    def __init__(self,
                 content: Widget,
                 command: typing.Callable[[pygame.event.Event], None],
                 backgrounds: typing.Mapping[ButtonState, Background] | None = None,
                 **kw):
        """Create a button that displays ``content``.

        Args:
            content: The single child. The button sizes itself around this
                widget until a parent assigns a rectangle.
            command: Called with the mouse-up event when a press is released
                over the button.
            backgrounds: Background for ``BUTTON_NORMAL``, ``BUTTON_HOVER``,
                and ``BUTTON_PRESSED``. Omitted states keep the gray defaults.
            **kw: ``Widget`` arguments. ``rect``, when passed, is applied after
                the button has been sized to ``content``.
        """
        given_rect = kw.pop('rect', None)
        super().__init__(**kw)
        self.add(content)
        self.command = command
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self.on_click
        self.event_handlers[pygame.MOUSEMOTION] = self.on_mouse_move
        self.event_handlers[pygame.MOUSEBUTTONUP] = self.on_mouse_release
        self.backgrounds = _state_backgrounds(backgrounds)
        self.state = BUTTON_NORMAL
        if given_rect is None:
            self._fit_to_content()
        else:
            self.rect = given_rect

    @Widget.rect.setter
    def rect(self, value: pygame.FRect):
        self._assign_rect(value)
        if self.children:
            self._place_content()

    def _child(self) -> Widget:
        return next(iter(self.children))

    def _fit_to_content(self) -> None:
        """Size the button around its child, keeping the current origin."""
        content = self._child()
        if hasattr(content, '_rect'):
            content_w, content_h = content.rect.size
        else:
            content_w, content_h = content.min_width, content.min_height
        width = min(max(content_w + self.padding[0] * 2, self.min_width), self.max_width)
        height = min(max(content_h + self.padding[1] * 2, self.min_height), self.max_height)
        if hasattr(self, '_rect'):
            x, y = self.rect.topleft
        else:
            x, y = 0, 0
        self.rect = pygame.FRect(x, y, width, height)

    def _place_content(self) -> None:
        """Move the child into the area inside ``padding``."""
        self._child().rect = pygame.FRect(
            self.padding[0],
            self.padding[1],
            max(0, self.rect.w - self.padding[0] * 2),
            max(0, self.rect.h - self.padding[1] * 2),
        )

    @property
    def backgrounds(self) -> dict[ButtonState, Background]:
        """Background used for each button state."""
        return self._backgrounds
    @backgrounds.setter
    def backgrounds(self, value: typing.Mapping[ButtonState, Background]):
        self._backgrounds = _state_backgrounds(value)
        if hasattr(self, '_state'):
            self._show_state()

    def _show_state(self) -> None:
        """Paint the background for the current state, then reapply styles.

        ``button:hover`` and ``button:pressed`` rules override this fallback.
        """
        self.background = self._backgrounds[self._state]
        if self.style_manager is not None:
            self.restyle_affected()

    @property
    def state(self) -> ButtonState:
        """``BUTTON_NORMAL``, ``BUTTON_HOVER``, or ``BUTTON_PRESSED``."""
        return self._state
    @state.setter
    def state(self, value: ButtonState):
        if getattr(self, '_state', None) == value:
            return
        self._state: ButtonState = value
        self._show_state()

    def on_mouse_move(self, event: pygame.event.Event, received: bool) -> bool:
        """Track hover unless a press is already in progress. Never consumes the event.

        Args:
            event: Mouse motion event. ``event.pos`` is the pointer.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``False``. Hover is updated and the event stays available.
        """
        if self.state != BUTTON_PRESSED:
            if self.contains_point(event.pos):
                self.state = BUTTON_HOVER
            else:
                self.state = BUTTON_NORMAL
        return False

    def on_mouse_release(self, event: pygame.event.Event, received: bool) -> bool:
        """Finish a press, invoke ``command`` when released over the button, and consume the event.

        Args:
            event: Mouse button-up event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when a press was in progress, including a release outside
            the button. ``False`` when the button was not pressed.
        """
        if self.state != BUTTON_PRESSED:
            return False
        inside = self.contains_point(event.pos)
        self.state = BUTTON_HOVER if inside else BUTTON_NORMAL
        if inside:
            self.command(event)
        return True

    def on_click(self, event: pygame.event.Event, received: bool) -> bool:
        """Start a press on an unhandled left click inside the rounded button.

        Args:
            event: Mouse button-down event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this button starts a press.
        """
        self.on_mouse_move(event, received)
        if not received and event.button == 1 and self.contains_point(event.pos):
            self.state = BUTTON_PRESSED
            return True
        return False

    def update(self, dt: float):
        """Update the child and, when layout is dirty, size the button around it.

        Args:
            dt: Seconds since the previous update.
        """
        super().update(dt)
        if not self.children:
            return
        if self.dirty == DIRTY_LAYOUT:
            self._fit_to_content()
            self.layout()
        elif self.dirty == DIRTY_CONTENT:
            self._place_content()

    def _place_children(self) -> None:
        """Keep the child in the padded area after a parent assigns a size."""
        if self.children:
            self._place_content()

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Offer ``event`` to the child, then to this button's handlers.

        Args:
            event: Event to dispatch.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            Whether the child or this button consumed ``event``.
        """
        if not self.visible:
            return False
        received = super().handle_event(event, received)
        handler = self.event_handlers.get(event.type)
        if handler is not None:
            return bool(handler(event, received)) or received
        return received


class TextButton(Button):
    """Button whose child is a label built from ``text``.

    ``color`` and ``text_align`` belong to that label. Font fields set here,
    or inherited from a parent, decide how the label is drawn.
    """

    def __init__(self,
                 text: str,
                 command: typing.Callable[[pygame.event.Event], None],
                 *,
                 color: pygame.typing.ColorLike = (255, 255, 255),
                 text_align: tuple[AlignHorizontal, AlignVertical] = (ALIGN_LEFT, ALIGN_TOP),
                 **kw):
        """Create a button whose child is a label.

        Args:
            text: Label text.
            command: Called with the mouse-up event when a press is released
                over the button.
            color: Label color.
            text_align: Label alignment.
            **kw: ``Button`` and ``Widget`` arguments, including ``backgrounds``.
        """
        super().__init__(Label(text, color, text_align=text_align), command, **kw)

    def _label(self) -> Label:
        child = self._child()
        if not isinstance(child, Label):
            raise TypeError('Button content is not a label')
        return child

    @property
    def text(self) -> str:
        """Label text."""
        return self._label().text
    @text.setter
    def text(self, value: str):
        self._label().text = value
        self.dirty = DIRTY_LAYOUT

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Label color."""
        return self._label().color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self._label().color = value

    @property
    def text_align(self) -> tuple[AlignHorizontal, AlignVertical]:
        """Label alignment."""
        return self._label().text_align
    @text_align.setter
    def text_align(self, value: tuple[AlignHorizontal, AlignVertical]):
        self._label().text_align = value


class RadioGroup[T: TextButton]:
    """Set of radio buttons, of which at most one is pressed."""

    def __init__(self, on_select: typing.Callable[[T | None], None] | None = None):
        """Create an empty group.

        Args:
            on_select: Called with the newly selected button, or ``None`` when
                the selection is cleared.
        """
        self.on_select = on_select
        self.buttons: set[T] = set()
        self.selected: T | None = None

    def add_button(self, button: T):
        """Register ``button`` so it can be selected.

        Args:
            button: Radio button that belongs to this group.
        """
        self.buttons.add(button)

    def select_button(self, button: T | None):
        """Press ``button`` and release the previous selection.

        Args:
            button: Button to press, or ``None`` to clear the selection.
        """
        if button is self.selected:
            return
        if self.selected is not None:
            self.selected.state = BUTTON_NORMAL
        self.selected = button
        if button is not None:
            button.state = BUTTON_PRESSED
        if self.on_select:
            self.on_select(button)


class RadioButton(TextButton):
    """A ``Button`` that selects itself in a ``RadioGroup`` when clicked."""

    def __init__(self,
                 text: str,
                 group: RadioGroup,
                 command: typing.Callable[[pygame.event.Event], None] | None = None,
                 **kw):
        """Create a radio button and register it with ``group``.

        ``command`` runs after the group selects this button.

        Args:
            text: Label text.
            group: Group this button selects itself in.
            command: Called with the mouse-up event after this button is
                selected. ``None`` only updates the group.
            **kw: ``TextButton`` arguments.
        """
        super().__init__(text, self.on_click_command, **kw)
        self.group = group
        self.group.add_button(self)
        self.user_command = command

    def on_click_command(self, event: pygame.event.Event):
        """Select this button in its group, then run the user command.

        Args:
            event: Mouse-up event passed to ``command``.
        """
        self.group.select_button(self)
        if self.user_command:
            self.user_command(event)
