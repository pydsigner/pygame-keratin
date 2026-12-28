"""Closed control that opens a list of choices above the other widgets.

:class:`DropDownMenu` shows the selected option. Clicking it, or pressing
Enter or Space while it is focused, opens a :class:`DropDownList` under the
control, or above it when there is more room that way. The list is an
overlay: the root container paints it after its children and sends it
pointer events first, so the rows are not clipped by the menu's parents.

Choosing a row, pressing Enter, or pressing Space sets ``index`` and closes
the list. Escape, or a click outside the list and the control, closes it
without a new choice. Up and Down change the selection while the list is
closed, and move the highlight while it is open. Home and End jump to the
ends. A typed letter jumps to the next option that starts with it.

Stylesheets select the control as ``drop-down-menu`` and the open list as
``drop-down-list``. Each row is a ``text-button``, so
``drop-down-list button`` styles the options. ``:hover`` and ``:pressed``
follow ``state``, the same values buttons use.
"""

import typing

import pygame

from .background import Background, fill
from .button import (
    BUTTON_HOVER,
    BUTTON_NORMAL,
    BUTTON_PRESSED,
    ButtonState,
    RoundedHitMixin,
    TextButton,
)
from .container import Container
from .font import widget_font
from .label import Label
from .popup import Popup, paint_chevron
from .widget import (
    ALIGN_CENTER,
    ALIGN_LEFT,
    DIRTY_CONTENT,
    DIRTY_NONE,
    AlignHorizontal,
    AlignVertical,
    Widget,
)

_INK = (28, 36, 48)
_FIELD = (255, 255, 255)
_MENU_HOVER = (230, 237, 245)
_MENU_PRESSED = (213, 225, 239)
_ROW_HOVER = (213, 225, 239)
_ROW_PRESSED = (194, 210, 228)
_BORDER = (154, 173, 194)
_CHEVRON_GAP = 6.0
_OPTION_FACES = {
    BUTTON_NORMAL: fill(_FIELD, radius=4),
    BUTTON_HOVER: fill(_ROW_HOVER, radius=4),
    BUTTON_PRESSED: fill(_ROW_PRESSED, radius=4),
}


class _Caption(Label):
    """Menu caption that refits the control when its font changes."""

    def on_font_changed(self) -> None:
        super().on_font_changed()
        parent = self.parent
        if isinstance(parent, DropDownMenu) and hasattr(parent, '_selection'):
            parent.on_font_changed()


class _Selection:
    """The option list and which row is selected or highlighted."""

    def __init__(self,
                 options: tuple[str, ...],
                 index: int,
                 on_select: typing.Callable[[int], None] | None,
                 auto_width: bool,
                 auto_height: bool):
        self.options = options
        self.index = index
        self.highlight = index
        self.is_open = False
        self.on_select = on_select
        self.auto = (auto_width, auto_height)


class DropDownList(Popup):
    """Option list shown while a drop-down or combo box is open.

    Stylesheets select it as ``drop-down-list``. Each option is a text
    button, so ``drop-down-list button`` styles the rows. The control owns
    the list without placing it: the root container paints the list above
    the other widgets.
    """

    def __init__(self, **kw):
        """Create an empty list. The control fills and places it when it opens.

        Args:
            **kw: ``Popup`` arguments. The defaults are a white rounded panel
                with a one-pixel border and tighter padding than a plain popup.
        """
        kw.setdefault('padding', 4)
        super().__init__(**kw)


def _option_texts(value: typing.Iterable[object]) -> tuple[str, ...]:
    if isinstance(value, str):
        raise TypeError('options must be a sequence of strings, not str')
    return tuple(str(item) for item in value)


def _check_index(options: tuple[str, ...], index: int) -> int:
    index = int(index)
    if not options:
        if index != 0:
            raise IndexError('DropDownMenu has no options')
        return 0
    if index < 0 or index >= len(options):
        last = len(options) - 1
        raise IndexError(f'option index {index} is outside 0..{last}')
    return index


def _faces(value: typing.Mapping[ButtonState, Background] | None,
           normal: Background | None) -> dict[ButtonState, Background]:
    faces: dict[ButtonState, Background] = {
        BUTTON_NORMAL: fill(_FIELD, radius=6),
        BUTTON_HOVER: fill(_MENU_HOVER, radius=6),
        BUTTON_PRESSED: fill(_MENU_PRESSED, radius=6),
    }
    if value:
        for state, background in value.items():
            if not isinstance(background, Background):
                raise TypeError(f'background for state {state} must be a Background')
            faces[state] = background
        return faces
    if normal is None:
        return faces
    custom: dict[ButtonState, Background] = {
        BUTTON_NORMAL: normal,
        BUTTON_HOVER: normal.copy(),
        BUTTON_PRESSED: normal.copy(),
    }
    return custom


class DropDownMenu(RoundedHitMixin, Container):
    """Control that shows one option and opens a list of the rest.

    ``options`` are the choice strings. ``index`` is the selected row, and
    ``value`` is that string, or ``None`` when there are no options.
    ``on_select`` is called with the new index when the selection changes.
    Setting ``index`` to the value it already has does not call it. The menu
    is focusable unless ``focusable`` is passed as false.

    ``backgrounds`` maps ``BUTTON_NORMAL``, ``BUTTON_HOVER``, and
    ``BUTTON_PRESSED`` to the closed control's face. Omitted states keep the
    white, hover, and pressed defaults. A stylesheet can replace those with
    ``drop-down-menu``, ``drop-down-menu:hover``, and
    ``drop-down-menu:pressed``. Opening the list uses the pressed face.
    ``background``, when passed instead of ``backgrounds``, is used for every
    state so a later hover does not wipe it.
    """

    def __init__(self,
                 options: typing.Iterable[object],
                 *,
                 index: int = 0,
                 on_select: typing.Callable[[int], None] | None = None,
                 color: pygame.typing.ColorLike = _INK,
                 text_align: tuple[AlignHorizontal, AlignVertical] = (ALIGN_LEFT, ALIGN_CENTER),
                 **kw):
        """Create a menu showing ``options[index]``.

        Args:
            options: Choice strings. A bare string is rejected so it is not
                split into characters.
            index: Selected row. ``0`` when ``options`` is empty.
            on_select: Called with the new index when the selection changes.
            color: Caption and chevron color. The caption is a label, so a
                ``label`` color rule replaces this once a stylesheet is applied.
            text_align: Caption alignment inside the control.
            **kw: ``Widget`` arguments, plus optional ``backgrounds``.

        Raises:
            IndexError: If ``index`` does not name an option.
            TypeError: If ``options`` is a string, or a state background is
                not a :class:`~keratin.background.Background`.
        """
        choices = _option_texts(options)
        chosen = _check_index(choices, index)
        backgrounds = kw.pop('backgrounds', None)
        custom_background = 'background' in kw
        kw.setdefault('focusable', True)
        kw.setdefault('border_width', 1)
        kw.setdefault('border_color', _BORDER)
        super().__init__(**kw)
        self._selection = _Selection(
            choices, chosen, on_select, self.min_width == 0, self.min_height == 0,
        )
        self._popup = DropDownList()
        self._popup.parent = self
        self.hold_popup(self._popup)
        self.add(_Caption('' if not choices else choices[chosen], color, text_align=text_align))
        normal = self.background if custom_background else None
        self._store_faces(_faces(backgrounds, normal))
        self._apply_metrics()
        self._set_state(BUTTON_NORMAL)
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self._on_mouse_down
        self.event_handlers[pygame.MOUSEMOTION] = self._on_mouse_move
        self.event_handlers[pygame.KEYDOWN] = self._on_key

    @Widget.rect.setter
    def rect(self, value: pygame.FRect):
        self._set_rect(value)

    def _set_rect(self, value: pygame.FRect) -> None:
        self._assign_rect(value)
        if getattr(self, 'children', None):
            self._place_label()

    def _label(self) -> _Caption:
        return typing.cast(_Caption, next(iter(self.children)))

    @property
    def options(self) -> tuple[str, ...]:
        """Choice strings, in row order."""
        return self._selection.options
    @options.setter
    def options(self, value: typing.Iterable[object]):
        self._selection.options = _option_texts(value)
        count = len(self._selection.options)
        if count == 0:
            self._selection.index = 0
            self._set_open(False)
        elif self._selection.index >= count:
            self._selection.index = count - 1
        self._selection.highlight = min(self._selection.highlight, max(count - 1, 0))
        self._refresh_label()
        self._apply_metrics()
        if self.open:
            self._place_popup()

    @property
    def index(self) -> int:
        """Selected row. ``0`` when there are no options."""
        return self._selection.index
    @index.setter
    def index(self, value: int):
        self._set_index(value)

    def _set_index(self, value: int) -> None:
        value = _check_index(self._selection.options, value)
        if value == self._selection.index:
            return
        self._selection.index = value
        self._selection.highlight = value
        self._refresh_label()
        if self.open:
            self._show_highlight()
        if self._selection.on_select is not None:
            self._selection.on_select(value)

    @property
    def value(self) -> str | None:
        """Selected option text, or ``None`` when there are no options."""
        if not self._selection.options:
            return None
        return self._selection.options[self._selection.index]
    @value.setter
    def value(self, text: str):
        try:
            found = self._selection.options.index(str(text))
        except ValueError:
            raise ValueError(f'{text!r} is not an option') from None
        self._set_index(found)

    @property
    def open(self) -> bool:
        """Whether the option list is showing above the other widgets."""
        return self._selection.is_open
    @open.setter
    def open(self, value: bool):
        self._set_open(value)

    def _set_open(self, value: bool) -> None:
        value = bool(value) and bool(self._selection.options)
        if value == self._selection.is_open:
            return
        if value:
            self._open_list()
            return
        self._selection.is_open = False
        self._popup.close()
        self._set_state(BUTTON_HOVER if self._pointer_inside() else BUTTON_NORMAL)

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Caption and chevron color."""
        return self._label().color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self._label().color = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def text_align(self) -> tuple[AlignHorizontal, AlignVertical]:
        """Caption alignment inside the closed control."""
        return self._label().text_align
    @text_align.setter
    def text_align(self, value: tuple[AlignHorizontal, AlignVertical]):
        self._label().text_align = value
        self.dirty = max(self.dirty, DIRTY_CONTENT)
    @property
    def backgrounds(self) -> dict[ButtonState, Background]:
        """Face used for each ``BUTTON_NORMAL``, ``BUTTON_HOVER``, and ``BUTTON_PRESSED`` state."""
        return self._backgrounds
    @backgrounds.setter
    def backgrounds(self, value: typing.Mapping[ButtonState, Background]):
        self._store_faces(_faces(value, None))

    def _store_faces(self, value: dict[ButtonState, Background]) -> None:
        self._backgrounds = value
        if hasattr(self, '_state'):
            self._show_state()

    @property
    def state(self) -> ButtonState:
        """``BUTTON_NORMAL``, ``BUTTON_HOVER``, or ``BUTTON_PRESSED``.

        The open list uses ``BUTTON_PRESSED``. A stylesheet's ``:hover`` and
        ``:pressed`` rules replace the face from ``backgrounds``.
        """
        return self._state
    @state.setter
    def state(self, value: ButtonState):
        self._set_state(value)

    def _set_state(self, value: ButtonState) -> None:
        if getattr(self, '_state', None) == value:
            return
        self._state: ButtonState = value
        self._show_state()

    def popup(self) -> Widget | None:
        """The open option list, or ``None`` while the menu is closed.

        Returns:
            The list while it is open, otherwise ``None``.
        """
        if self._selection.is_open:
            return self._popup
        return None

    def dismiss_popup(self) -> None:
        """Close the list. A click outside the list and this control calls this."""
        self._set_open(False)

    def on_font_changed(self) -> None:
        if hasattr(self, '_selection'):
            self._apply_metrics()

    def _padding_changed(self) -> None:
        super()._padding_changed()
        if hasattr(self, '_selection'):
            self._apply_metrics()

    def draw(self):
        """Draw the caption and the chevron, then the border."""
        if not self.visible or self.dirty == DIRTY_NONE or getattr(self, '_rect', None) is None:
            return
        Widget.draw(self)
        for child in self.children:
            child.draw()
            self.image.blit(child.image, child.rect)
        self._paint_chevron()
        self._paint_border()

    def handle_event(self, event: pygame.event.Event, received: bool) -> bool:
        """Offer ``event`` to the caption, then to this menu.

        Option rows are not children. The root container offers them the
        event through the open list before this menu sees it.

        Args:
            event: Event to dispatch.
            received: Whether an earlier widget already consumed ``event``.

        Returns:
            Whether the caption or this menu consumed ``event``.
        """
        if not self.visible:
            return False
        received = super().handle_event(event, received)
        handler = self.event_handlers.get(event.type)
        if handler is not None:
            return bool(handler(event, received)) or received
        return received

    def _place_children(self) -> None:
        if self.children:
            self._place_label()

    def _show_state(self) -> None:
        """Paint the face for the current state, then reapply styles."""
        self.background = self._backgrounds[self._state]
        if self.style_manager is not None:
            self.restyle_affected()

    def _open_list(self) -> None:
        self._selection.is_open = True
        self._selection.highlight = self._selection.index
        self._place_popup()
        self._set_state(BUTTON_PRESSED)

    def _refresh_label(self) -> None:
        if not self.children:
            return
        if self._selection.options:
            text = self._selection.options[self._selection.index]
        else:
            text = ''
        self._label().text = text

    def _apply_metrics(self) -> None:
        """Grow the closed control so the widest option and the caption fit."""
        natural_w, natural_h = self._natural_size()
        auto_w, auto_h = self._selection.auto
        if auto_w:
            self.min_width = natural_w
        if auto_h:
            self.min_height = natural_h
        if getattr(self, '_rect', None) is None:
            self._set_rect(pygame.FRect(0, 0, self.min_width, self.min_height))
            return
        width = min(max(self.rect.w, self.min_width), self.max_width)
        height = min(max(self.rect.h, self.min_height), self.max_height)
        if width != self.rect.w or height != self.rect.h:
            self._set_rect(pygame.FRect(self.rect.x, self.rect.y, width, height))

    def _natural_size(self) -> tuple[float, float]:
        label = self._label() if self.children else self
        font = widget_font(label)
        widest = 0
        for option in self._selection.options:
            widest = max(widest, font.size(option)[0])
        outline = label.outline_width * 2
        gap = self._chevron_span() + _CHEVRON_GAP
        width = widest + outline + self.padding[0] * 2 + gap
        height = font.get_height() + outline + self.padding[1] * 2
        return width, height

    def _chevron_span(self) -> float:
        size = self._label().font_size if self.children else self.font_size
        return max(8.0, round(size * 0.55))

    def _place_label(self) -> None:
        if not self.children or getattr(self, '_rect', None) is None:
            return
        gap = self._chevron_span() + _CHEVRON_GAP
        target = pygame.FRect(
            self.padding[0],
            self.padding[1],
            max(0.0, self.rect.w - self.padding[0] * 2 - gap),
            max(0.0, self.rect.h - self.padding[1] * 2),
        )
        label = self._label()
        if getattr(label, '_rect', None) is None or label.rect != target:
            label.rect = target

    def _paint_chevron(self) -> None:
        paint_chevron(self, self.open, self._chevron_span())

    def _place_popup(self) -> None:
        self._rebuild_rows()
        if getattr(self, '_rect', None) is None:
            self._popup.close()
            return
        self._popup.show(self)
        self._show_highlight()

    def _rebuild_rows(self) -> None:
        self._popup.remove(list(self._popup.children))
        align = (self.text_align[0], ALIGN_CENTER)
        for index, text in enumerate(self._selection.options):
            row = TextButton(
                text,
                lambda _event, choice=index: self._choose(choice),
                color=self.color,
                text_align=align,
                backgrounds=_OPTION_FACES,
                border_width=0,
                padding=(8, 4),
            )
            self._popup.add(row)

    def _choose(self, index: int) -> None:
        self._set_open(False)
        self._set_index(index)

    def _show_highlight(self) -> None:
        rows = list(self._popup.children)
        selected = self._selection.index
        for index, row in enumerate(rows):
            if not isinstance(row, TextButton):
                continue
            if index == self._selection.highlight:
                row.state = BUTTON_PRESSED if index == selected else BUTTON_HOVER
            elif index == selected:
                row.state = BUTTON_PRESSED
            else:
                row.state = BUTTON_NORMAL
        if rows:
            self._popup.reveal(rows[self._selection.highlight])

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

    def _on_key(self, event: pygame.event.Event, received: bool) -> bool:
        if received or not self.focused:
            return False
        return self._key_command(event)

    def _key_command(self, event: pygame.event.Event) -> bool:
        if event.key == pygame.K_ESCAPE:
            return self._close_from_key()
        if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self._confirm_key()
            return True
        if event.key in (pygame.K_DOWN, pygame.K_UP):
            self._step_key(1 if event.key == pygame.K_DOWN else -1)
            return True
        if event.key in (pygame.K_HOME, pygame.K_END):
            last = len(self._selection.options) - 1
            self._jump_key(0 if event.key == pygame.K_HOME else last)
            return True
        mods = event.mod & (pygame.KMOD_CTRL | pygame.KMOD_ALT | pygame.KMOD_META)
        text = getattr(event, 'unicode', '')
        if text and not mods:
            self._seek(text)
            return True
        return False

    def _close_from_key(self) -> bool:
        if not self.open:
            return False
        self._set_open(False)
        return True

    def _confirm_key(self) -> None:
        if self.open:
            self._choose(self._selection.highlight)
            return
        self._set_open(True)

    def _step_key(self, step: int) -> None:
        if not self._selection.options:
            return
        if self.open:
            limit = len(self._selection.options) - 1
            self._selection.highlight = min(max(self._selection.highlight + step, 0), limit)
            self._show_highlight()
            return
        self._move_index(self._selection.index + step)

    def _jump_key(self, index: int) -> None:
        if not self._selection.options:
            return
        if self.open:
            self._selection.highlight = min(max(index, 0), len(self._selection.options) - 1)
            self._show_highlight()
            return
        self._move_index(index)

    def _move_index(self, index: int) -> None:
        if not self._selection.options:
            return
        last = len(self._selection.options) - 1
        self._set_index(min(max(index, 0), last))

    def _seek(self, text: str) -> None:
        if len(text) != 1 or not text.isprintable() or text.isspace() or not self._selection.options:
            return
        folded = text.casefold()
        start = self._selection.highlight if self.open else self._selection.index
        count = len(self._selection.options)
        for step in range(1, count + 1):
            index = (start + step) % count
            if self._selection.options[index].casefold().startswith(folded):
                if self.open:
                    self._selection.highlight = index
                    self._show_highlight()
                else:
                    self._set_index(index)
                return
