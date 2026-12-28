"""Editable field that can also pick from a list of options.

:class:`ComboBox` shows an entry and a chevron. Typing edits the text, and
the open list narrows to options that contain that text. The chevron, or
Down while the field is focused, opens the full list. Choosing a row, or
pressing Enter while a row is highlighted, copies that option into the
field and closes the list. Free text is allowed: ``index`` is ``None`` when
the text is not one of the options.

The list is a :class:`~keratin.menu.DropDownList`. It opens as an overlay,
the same way a drop-down menu does.

Stylesheets select the control as ``combo-box``. The inner field is an
``entry``, so ``combo-box entry`` can clear its border and face. Option rows
are text buttons under ``drop-down-list``.
"""

import typing

import pygame

from .background import fill
from .button import (
    BUTTON_HOVER,
    BUTTON_NORMAL,
    BUTTON_PRESSED,
    ButtonState,
    RoundedHitMixin,
    TextButton,
)
from .container import Container
from .entry import Entry
from .font import widget_font
from .menu import DropDownList
from .popup import paint_chevron
from .widget import DIRTY_CONTENT, DIRTY_NONE, Widget

_INK = (28, 36, 48)
_FIELD = (255, 255, 255)
_HOVER = (230, 237, 245)
_PRESSED = (213, 225, 239)
_ROW_HOVER = (213, 225, 239)
_ROW_PRESSED = (194, 210, 228)
_BORDER = (154, 173, 194)
_CHEVRON_GAP = 6.0
_CLEAR = (0, 0, 0, 0)
def _set_prop(widget: Widget, prop: property, value: object) -> None:
    setter = prop.fset
    if setter is None:
        raise RuntimeError('property has no setter')
    setter(widget, value)


_ROW_FACES = {
    BUTTON_NORMAL: fill(_FIELD, radius=4),
    BUTTON_HOVER: fill(_ROW_HOVER, radius=4),
    BUTTON_PRESSED: fill(_ROW_PRESSED, radius=4),
}


class _ComboState:
    """Options, callbacks, and whether the open list is filtered."""

    def __init__(self, options: tuple[str, ...], *, auto_width: bool, auto_height: bool):
        self.options = options
        self.callbacks: tuple[
            typing.Callable[[int], None] | None,
            typing.Callable[[str], None] | None,
            typing.Callable[[str], None] | None,
        ] = (None, None, None)
        self.auto = (auto_width, auto_height)
        self.highlight = 0
        self.filtering = False
        self.last_index: int | None = None
        self.state: ButtonState = BUTTON_NORMAL


def _option_texts(value: typing.Iterable[object]) -> tuple[str, ...]:
    if isinstance(value, str):
        raise TypeError('options must be a sequence of strings, not str')
    return tuple(str(item) for item in value)


class ComboBox(RoundedHitMixin, Container):
    """Text field with a list of suggested options.

    ``text`` is the field contents. ``index`` is the matching option, or
    ``None`` when the text is not in ``options``. ``on_change`` is called
    with the new text after an edit or a choice. ``on_select`` is called
    with the option index when that index changes. ``on_submit`` is called
    with the text when Enter is pressed and the list is closed, or when the
    open list has no row to commit.
    """

    def __init__(self,
                 options: typing.Iterable[object],
                 text: str | None = None,
                 *,
                 index: int | None = None,
                 on_select: typing.Callable[[int], None] | None = None,
                 on_change: typing.Callable[[str], None] | None = None,
                 **kw):
        """Create a combo box.

        Args:
            options: Choice strings. A bare string is rejected so it is not
                split into characters.
            text: Initial field contents. ``None`` uses ``options[index]``,
                or the first option when ``index`` is omitted.
            index: Option to show when ``text`` is omitted.
            on_select: Called with the new index when the matched option changes.
            on_change: Called with the new text after the field changes.
            **kw: ``Widget`` arguments, plus optional ``color`` and ``on_submit``.

        Raises:
            IndexError: If ``index`` does not name an option.
            TypeError: If ``options`` is a string.
        """
        choices = _option_texts(options)
        initial = _initial_text(choices, text, index)
        color = kw.pop('color', _INK)
        on_submit = kw.pop('on_submit', None)
        kw.setdefault('background', fill(_FIELD, radius=6))
        kw.setdefault('border_width', 1)
        kw.setdefault('border_color', _BORDER)
        kw.setdefault('padding', (8, 6))
        super().__init__(**kw)
        self._combo = _ComboState(
            choices, auto_width=self.min_width == 0, auto_height=self.min_height == 0,
        )
        self._combo.callbacks = (on_select, on_change, on_submit)
        self._popup = DropDownList()
        self._popup.parent = self
        self.hold_popup(self._popup)
        self.add(Entry(
            initial,
            color=color,
            background=fill(_CLEAR),
            border_width=0,
            padding=0,
            on_change=self._text_changed,
            on_submit=self._text_submitted,
        ))
        self._combo.last_index = self.index
        self._apply_metrics()
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self._on_mouse_down
        self.event_handlers[pygame.MOUSEMOTION] = self._on_mouse_move

    def _entry(self) -> Entry:
        return typing.cast(Entry, next(iter(self.children)))

    @Widget.rect.setter
    def rect(self, value: pygame.FRect):
        self._assign_rect(value)
        if getattr(self, 'children', None):
            self._place_entry()

    @property
    def options(self) -> tuple[str, ...]:
        """Choice strings, in row order."""
        return self._combo.options
    @options.setter
    def options(self, value: typing.Iterable[object]):
        self._combo.options = _option_texts(value)
        self._combo.last_index = self.index
        self._apply_metrics()
        if self.open:
            self._fill_rows()
            self._popup.show(self)
            self._show_highlight()

    @property
    def text(self) -> str:
        """Current field contents."""
        return self._entry().text
    @text.setter
    def text(self, value: str):
        self._entry().text = value

    @property
    def index(self) -> int | None:
        """Index of ``text`` in ``options``, or ``None`` when it is not an option."""
        try:
            return self._combo.options.index(self.text)
        except ValueError:
            return None
    @index.setter
    def index(self, value: int):
        if value < 0 or value >= len(self._combo.options):
            raise IndexError(f'option index {value} is outside the options')
        self._entry().text = self._combo.options[value]

    @property
    def open(self) -> bool:
        """Whether the option list is showing."""
        return self._popup.open
    @open.setter
    def open(self, value: bool):
        self._set_open(bool(value))

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Field text and chevron color."""
        return self._entry().color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self._entry().color = value
        _set_prop(self, Widget.dirty, max(self.dirty, DIRTY_CONTENT))

    @property
    def state(self) -> ButtonState:
        """``BUTTON_NORMAL``, ``BUTTON_HOVER``, or ``BUTTON_PRESSED``."""
        return self._combo.state
    @state.setter
    def state(self, value: ButtonState):
        self._set_state(value)

    def popup(self) -> Widget | None:
        """The open option list, or ``None`` while the list is closed.

        Returns:
            The list while it is open, otherwise ``None``.
        """
        if self.open:
            return self._popup
        return None

    def dismiss_popup(self) -> None:
        """Close the list. A click outside the list and this control calls this."""
        self._set_open(False)

    def on_font_changed(self) -> None:
        if hasattr(self, '_combo'):
            self._apply_metrics()

    def _padding_changed(self) -> None:
        super()._padding_changed()
        if hasattr(self, '_combo'):
            self._apply_metrics()

    def draw(self):
        """Draw the field and the chevron, then the border."""
        if not self.visible or self.dirty == DIRTY_NONE or getattr(self, '_rect', None) is None:
            return
        Widget.draw(self)
        for child in self.children:
            child.draw()
            self.image.blit(child.image, child.rect)
        self._paint_chevron()
        self._paint_border()

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Offer navigation keys to the list, then offer ``event`` to the field.

        Args:
            event: Event to dispatch.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            Whether this combo box or its field consumed ``event``.
        """
        if not self.visible:
            return False
        if event.type == pygame.KEYDOWN and not received and self._entry().focused:
            if self._on_key(event):
                return True
        received = super().handle_event(event, received)
        handler = self.event_handlers.get(event.type)
        if handler is not None:
            return bool(handler(event, received)) or received
        return received

    def _place_children(self) -> None:
        if self.children:
            self._place_entry()

    def _set_open(self, value: bool) -> None:
        if value == self.open:
            return
        if value:
            if not self._combo.options:
                return
            self._combo.filtering = False
            self._fill_rows()
            self._popup.show(self)
            self._show_highlight()
            self._set_state(BUTTON_PRESSED)
            self._entry().focused = True
            return
        self._popup.close()
        self._set_state(BUTTON_HOVER if self._pointer_inside() else BUTTON_NORMAL)

    def _set_state(self, value: ButtonState) -> None:
        if self._combo.state == value:
            return
        self._combo.state = value
        faces = {
            BUTTON_NORMAL: fill(_FIELD, radius=6),
            BUTTON_HOVER: fill(_HOVER, radius=6),
            BUTTON_PRESSED: fill(_PRESSED, radius=6),
        }
        _set_prop(self, Widget.background, faces[value])
        if self.style_manager is not None:
            self.restyle_affected()

    def _text_changed(self, text: str) -> None:
        on_select, on_change, _on_submit = self._combo.callbacks
        if on_change is not None:
            on_change(text)
        matched = self.index
        if matched != self._combo.last_index:
            self._combo.last_index = matched
            if matched is not None and on_select is not None:
                on_select(matched)
        if self.open:
            self._combo.filtering = True
            self._fill_rows()
            self._popup.show(self)
            self._show_highlight()

    def _text_submitted(self, text: str) -> None:
        on_submit = self._combo.callbacks[2]
        if on_submit is not None:
            on_submit(text)

    def _shown(self) -> tuple[str, ...]:
        shown = self._combo.options
        if self._combo.filtering and self.text:
            needle = self.text.casefold()
            shown = tuple(option for option in shown if needle in option.casefold())
        return shown

    def _fill_rows(self) -> None:
        self._popup.remove(list(self._popup.children))
        shown = self._shown()
        matched = self.text
        self._combo.highlight = shown.index(matched) if matched in shown else 0
        for option in shown:
            row = TextButton(
                option,
                lambda _event, choice=option: self._choose(choice),
                color=self.color,
                backgrounds=_ROW_FACES,
                border_width=0,
                padding=(8, 4),
            )
            self._popup.add(row)

    def _choose(self, option: str) -> None:
        self._set_open(False)
        self._entry().text = option

    def _show_highlight(self) -> None:
        rows = list(self._popup.children)
        for index, row in enumerate(rows):
            if not isinstance(row, TextButton):
                continue
            if index == self._combo.highlight:
                row.state = BUTTON_HOVER
            else:
                row.state = BUTTON_NORMAL
        if rows and self._combo.highlight < len(rows):
            self._popup.reveal(rows[self._combo.highlight])

    def _apply_metrics(self) -> None:
        natural_w, natural_h = self._natural_size()
        auto_w, auto_h = self._combo.auto
        if auto_w:
            _set_prop(self, Widget.min_width, natural_w)
        if auto_h:
            _set_prop(self, Widget.min_height, natural_h)
        if getattr(self, '_rect', None) is None:
            self._assign_rect(pygame.FRect(0, 0, self.min_width, self.min_height))
            self._place_entry()
            return
        width = min(max(self.rect.w, self.min_width), self.max_width)
        height = min(max(self.rect.h, self.min_height), self.max_height)
        if width != self.rect.w or height != self.rect.h:
            self._assign_rect(pygame.FRect(self.rect.x, self.rect.y, width, height))
            self._place_entry()

    def _natural_size(self) -> tuple[float, float]:
        entry = self._entry() if self.children else self
        font = widget_font(entry)
        widest = font.size('00000000')[0]
        for option in self._combo.options:
            widest = max(widest, font.size(option)[0])
        gap = self._chevron_span() + _CHEVRON_GAP
        width = widest + self.padding[0] * 2 + gap
        height = font.get_height() + self.padding[1] * 2
        return width, height

    def _chevron_span(self) -> float:
        size = self._entry().font_size if self.children else self.font_size
        return max(8.0, round(size * 0.55))

    def _place_entry(self) -> None:
        if not self.children or getattr(self, '_rect', None) is None:
            return
        gap = self._chevron_span() + _CHEVRON_GAP
        target = pygame.FRect(
            self.padding[0],
            self.padding[1],
            max(0.0, self.rect.w - self.padding[0] * 2 - gap),
            max(0.0, self.rect.h - self.padding[1] * 2),
        )
        entry = self._entry()
        if getattr(entry, '_rect', None) is None or entry.rect != target:
            entry.rect = target

    def _paint_chevron(self) -> None:
        paint_chevron(self, self.open, self._chevron_span())

    def _pointer_inside(self) -> bool:
        if getattr(self, '_rect', None) is None:
            return False
        return self.contains_point(pygame.mouse.get_pos())

    def _on_mouse_down(self, event: pygame.event.Event, received: bool) -> bool:
        if received or event.button != 1 or not self.contains_point(event.pos):
            return False
        self._set_open(not self.open)
        return True

    def _on_mouse_move(self, event: pygame.event.Event, received: bool) -> bool:
        if self.open or received:
            return False
        self._set_state(BUTTON_HOVER if self.contains_point(event.pos) else BUTTON_NORMAL)
        return False

    def _on_key(self, event: pygame.event.Event) -> bool:
        if event.key == pygame.K_ESCAPE and self.open:
            self._set_open(False)
            return True
        if event.key in (pygame.K_DOWN, pygame.K_UP):
            self._step_key(1 if event.key == pygame.K_DOWN else -1)
            return True
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.open:
            self._commit_key()
            return True
        return False

    def _step_key(self, step: int) -> None:
        if not self.open:
            self._set_open(True)
            return
        shown = self._shown()
        if not shown:
            return
        last = len(shown) - 1
        self._combo.highlight = min(max(self._combo.highlight + step, 0), last)
        self._show_highlight()

    def _commit_key(self) -> None:
        shown = self._shown()
        if shown:
            self._choose(shown[self._combo.highlight])
            return
        self._set_open(False)
        self._text_submitted(self.text)


def _initial_text(options: tuple[str, ...], text: str | None, index: int | None) -> str:
    if text is not None:
        return str(text)
    if index is None:
        return options[0] if options else ''
    if index < 0 or index >= len(options):
        raise IndexError(f'option index {index} is outside the options')
    return options[index]
