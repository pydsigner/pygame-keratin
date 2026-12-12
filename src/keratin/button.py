import typing

import pygame

from .label import Label
from .widget import DIRTY_LAYOUT, DIRTY_NONE, Widget

BUTTON_NORMAL = 0
BUTTON_HOVER = 1
BUTTON_PRESSED = 2
ButtonState = typing.Literal[0, 1, 2]

# Label arguments that are not also Widget arguments. Pulled out of **kw when
# a string content is turned into a Label; left alone for Widget content so
# unexpected names still fail in Widget.__init__.
_LABEL_KW = ('color', 'text_align')


class Button(Widget):
    """Clickable widget that paints a state background behind one child.

    ``content`` is a ``Widget``, or a string. A string becomes a ``Label``
    stored on ``content``. That label's ``font`` is required in ``kw``;
    ``color`` and ``text_align`` are optional and are forwarded to the label.
    Every other keyword is a ``Widget`` argument for the button itself.

    The button sizes itself around ``content`` unless ``rect`` is given. Later
    rectangle changes place ``content`` in the padded inner area.

    ``font``, ``color``, and ``text_align`` read and write those attributes on
    a label built from string ``content``, so a stylesheet can target the button.
    """

    content: Widget

    def __init__(self,
                 content: str | Widget,
                 command: typing.Callable[[pygame.event.Event], None],
                 bg_colors: dict[ButtonState, pygame.typing.ColorLike] | None = None,
                 bg_images: dict[ButtonState, pygame.Surface | None] | None = None,
                 **kw):
        """Create a button.

        Args:
            content: Child widget, or text used to build a ``Label``.
            command: Called with the mouse-up event when a press is released.
            bg_colors: Overrides for the normal, hover, and pressed fills.
            bg_images: Overrides for the normal, hover, and pressed images.
            **kw: ``Widget`` arguments for this button. When ``content`` is a
                string, ``font`` is required and is given to the label, along
                with ``color`` and ``text_align`` if present.

        Raises:
            TypeError: If ``content`` is not a string or widget, if a string
                is given without ``font``, or if ``kw`` contains an unknown name.
        """
        label_kw = self._label_kwargs(content, kw)
        super().__init__(**kw)
        if label_kw is not None:
            if hasattr(self, '_rect'):
                wrap_w = self.rect.w - self.padding[0] * 2
                wrap_h = self.rect.h - self.padding[1] * 2
            else:
                wrap_w = self.max_width - self.padding[0] * 2
                wrap_h = self.max_height - self.padding[1] * 2
            content = Label(
                label_kw.pop('text'),
                label_kw.pop('font'),
                max_width=max(0, wrap_w),
                max_height=max(0, wrap_h),
                **label_kw,
            )
        self.content = content
        self.content.parent = self
        self.command = command
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self.on_click
        self.event_handlers[pygame.MOUSEMOTION] = self.on_mouse_move
        self.event_handlers[pygame.MOUSEBUTTONUP] = self.on_mouse_release
        self.bg_colors: dict[ButtonState, pygame.typing.ColorLike] = {
            BUTTON_NORMAL: (128, 128, 128),
            BUTTON_HOVER: (96, 96, 96),
            BUTTON_PRESSED: (64, 64, 64),
        }
        if bg_colors:
            self.bg_colors.update(bg_colors)
        self.bg_images: dict[ButtonState, pygame.Surface | None] = {
            BUTTON_NORMAL: None,
            BUTTON_HOVER: None,
            BUTTON_PRESSED: None,
        }
        if bg_images:
            self.bg_images.update(bg_images)
        self.state = BUTTON_NORMAL
        if hasattr(self, '_rect'):
            self._place_content()
        else:
            self._fit_to_content()

    @classmethod
    def _label_kwargs(cls, content: str | Widget, kw: dict) -> dict | None:
        """Take label arguments out of ``kw`` when ``content`` is text.

        Returns the arguments for ``Label``, or ``None`` when ``content`` is
        already a widget. ``kw`` is mutated so the remaining names can be
        passed to ``Widget``.
        """
        if isinstance(content, str):
            try:
                font = kw.pop('font')
            except KeyError:
                raise TypeError(
                    f"{cls.__name__}.__init__() missing required keyword argument 'font'"
                ) from None
            label_kw = {'text': content, 'font': font}
            for name in _LABEL_KW:
                if name in kw:
                    label_kw[name] = kw.pop(name)
            return label_kw
        if isinstance(content, Widget):
            return None
        raise TypeError('content must be a str or Widget')

    @Widget.rect.setter
    def rect(self, value: pygame.FRect):
        Widget.rect.fset(self, value)
        if hasattr(self, 'content'):
            self._place_content()

    def _fit_to_content(self):
        """Size the button around ``content``, keeping the current origin.

        The result is clamped to the button's minimum and maximum size.
        Setting ``rect`` also places ``content`` in the inner area.
        """
        content = self.content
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

    def _place_content(self):
        """Set ``content.rect`` to the area inside ``padding``."""
        self.content.rect = pygame.FRect(
            self.padding[0],
            self.padding[1],
            max(0, self.rect.w - self.padding[0] * 2),
            max(0, self.rect.h - self.padding[1] * 2),
        )

    def iter_style_children(self) -> typing.Iterator[Widget]:
        """Yield ``content`` so selectors can match the button's label."""
        content = getattr(self, 'content', None)
        if isinstance(content, Widget):
            yield content

    @property
    def font(self) -> pygame.font.Font:
        """Font of the label built from string ``content``.

        Setting it redraws that label and resizes the button around it.
        """
        return self.content.font
    @font.setter
    def font(self, value: pygame.font.Font):
        self.content.font = value
        self._fit_to_content()

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Text color of the label built from string ``content``."""
        return self.content.color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self.content.color = value

    @property
    def text_align(self):
        """Alignment of the label built from string ``content``."""
        return self.content.text_align
    @text_align.setter
    def text_align(self, value):
        self.content.text_align = value

    @property
    def state(self) -> ButtonState:
        """``BUTTON_NORMAL``, ``BUTTON_HOVER``, or ``BUTTON_PRESSED``.

        Setting this applies the matching background color and image.
        """
        return self._state
    @state.setter
    def state(self, value: ButtonState):
        self._state: ButtonState = value
        self.bg_color = self.bg_colors[value]
        self.bg_image = self.bg_images[value]

    def on_mouse_move(self, event: pygame.event.Event, received: bool) -> bool:
        """Track hover unless a press is already in progress. Never consumes the event."""
        if self.state != BUTTON_PRESSED:
            if self.abs_rect.collidepoint(event.pos):
                self.state = BUTTON_HOVER
            else:
                self.state = BUTTON_NORMAL
        return False

    def on_mouse_release(self, event: pygame.event.Event, received: bool) -> bool:
        """Finish a press, invoke ``command``, and consume the event."""
        if self.state == BUTTON_PRESSED:
            self.state = BUTTON_NORMAL
            self.command(event)
            return True
        return False

    def on_click(self, event: pygame.event.Event, received: bool) -> bool:
        """Start a press on an unhandled left click inside the button."""
        self.on_mouse_move(event, received)
        if not received and event.button == 1 and self.abs_rect.collidepoint(event.pos):
            self.state = BUTTON_PRESSED
            return True
        return False

    def draw(self):
        """Draw the button background, then blit ``content`` onto it."""
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        super().draw()
        self.content.draw()
        self.image.blit(self.content.image, self.content.rect)

    def update(self, dt: float):
        """Update ``content`` and, when layout is dirty, size the button around it."""
        self.content.update(dt)
        if self.dirty == DIRTY_LAYOUT:
            self._fit_to_content()

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Offer ``event`` to ``content``, then to this button's handlers.

        A child that consumes the event is visible to the button handlers as
        ``received``. Returns whether the child or a button handler consumed it.
        """
        if not self.visible:
            return False
        if self.content.handle_event(event, received):
            received = True
        handler = self.event_handlers.get(event.type)
        if handler is not None:
            return bool(handler(event, received)) or received
        return received


class RadioGroup[T: Button]:
    def __init__(self, on_select: typing.Callable[[T | None], None] | None = None):
        self.on_select = on_select
        self.buttons: set[T] = set()
        self.selected: T | None = None

    def add_button(self, button: T):
        self.buttons.add(button)

    def select_button(self, button: T | None):
        if button is self.selected:
            return
        if self.selected is not None:
            self.selected.state = BUTTON_NORMAL
        self.selected = button
        if button is not None:
            button.state = BUTTON_PRESSED
        if self.on_select:
            self.on_select(button)


class RadioButton(Button):
    """A ``Button`` that selects itself in a ``RadioGroup`` when clicked."""

    def __init__(self,
                 content: str | Widget,
                 group: RadioGroup,
                 command: typing.Callable[[pygame.event.Event], None] | None = None,
                 **kw):
        """Create a radio button and register it with ``group``.

        ``command`` runs after the group selects this button. ``kw`` is the
        same set accepted by ``Button``, including ``font`` when ``content``
        is a string.
        """
        super().__init__(content, self.on_click_command, **kw)
        self.group = group
        self.group.add_button(self)
        self.user_command = command

    def on_click_command(self, event: pygame.event.Event):
        """Select this button in its group, then run the user command."""
        self.group.select_button(self)
        if self.user_command:
            self.user_command(event)
