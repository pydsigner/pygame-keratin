"""Single-line text field."""

import typing

import pygame

from .background import Background, ColorLayer
from .font import render_text, widget_font
from .widget import DIRTY_CONTENT, DIRTY_NONE, Widget

_BLINK_SECONDS = 0.5
_SHORTCUT_MODS = pygame.KMOD_CTRL | pygame.KMOD_META


class Entry(Widget):
    """Single-line text field.

    The entry is focusable unless ``focusable`` is passed as false. Clicking
    it places the caret and takes focus. While focused, text input and editing
    keys change ``text``. Tab is left for the root container to move focus.
    """

    def __init__(self,
                 text: str = '',
                 *,
                 color: pygame.typing.ColorLike = (255, 255, 255),
                 on_change: typing.Callable[[str], None] | None = None,
                 on_submit: typing.Callable[[str], None] | None = None,
                 **kw):
        """Create a text field.

        The typeface, size, weight, italic, and outline come from the font
        fields on this entry or, when unset, from its parents.

        Args:
            text: Initial contents. Newlines are removed.
            color: Text and caret color.
            on_change: Called with the new text after an edit.
            on_submit: Called with the text when Enter is pressed.
            **kw: ``Widget`` arguments. ``focusable`` defaults to true and
                ``background`` defaults to a dark field color.
        """
        kw.setdefault('focusable', True)
        kw.setdefault('background', Background(ColorLayer((32, 32, 32, 255))))
        super().__init__(**kw)
        self._color = color
        self._text = _single_line(text)
        self._cursor = len(self._text)
        self._scroll = 0.0
        self._blink = 0.0
        self._cursor_on = True
        self.on_change = on_change
        self.on_submit = on_submit
        self._auto_height = self.min_height == 0
        self._auto_width = self.min_width == 0
        self._render_text()
        self._apply_font_metrics()
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self.on_click
        self.event_handlers[pygame.KEYDOWN] = self.on_key
        self.event_handlers[pygame.TEXTINPUT] = self.on_text
        if not hasattr(self, '_rect'):
            self.rect = pygame.FRect(0, 0, self.min_width, self.min_height)
        self._ensure_cursor_visible()

    @property
    def text(self) -> str:
        """Current field contents, without newlines."""
        return self._text
    @text.setter
    def text(self, value: str):
        value = _single_line(value)
        if value == self._text:
            return
        self._text = value
        self._cursor = min(self._cursor, len(value))
        self._render_text()
        self._ensure_cursor_visible()
        self._restart_cursor()
        if self.on_change is not None:
            self.on_change(self._text)

    @property
    def cursor(self) -> int:
        """Caret index, from ``0`` through ``len(text)``."""
        return self._cursor
    @cursor.setter
    def cursor(self, value: int):
        self._cursor = min(max(0, int(value)), len(self._text))
        self._ensure_cursor_visible()
        self._restart_cursor()

    def on_font_changed(self) -> None:
        if hasattr(self, '_text'):
            self._render_text()
            self._apply_font_metrics()

    def _padding_changed(self) -> None:
        super()._padding_changed()
        if hasattr(self, '_auto_height'):
            self._apply_font_metrics()

    def _scale_metrics(self, ratio: float) -> None:
        natural_width = (
            hasattr(self, '_rect') and self._auto_width and self.rect.w == self.min_width
        )
        natural_height = (
            hasattr(self, '_rect') and self._auto_height and self.rect.h == self.min_height
        )
        super()._scale_metrics(ratio)
        if hasattr(self, '_text'):
            self._apply_font_metrics()
            self._render_text()
            if getattr(self, '_rect', None) is None:
                return
            width = self.min_width if natural_width else self.rect.w
            height = self.min_height if natural_height else self.rect.h
            if width != self.rect.w or height != self.rect.h:
                self.rect = pygame.FRect(self.rect.x, self.rect.y, width, height)

    def _apply_font_metrics(self) -> None:
        font = widget_font(self)
        if self._auto_height:
            self.min_height = font.get_height() + self.padding[1] * 2
        if self._auto_width:
            self.min_width = font.size('00000000')[0] + self.padding[0] * 2
        self._fit_to_minimum()

    def _fit_to_minimum(self) -> None:
        """Grow an auto-sized field so the current minimum still fits."""
        if getattr(self, '_rect', None) is None:
            return
        width = self.rect.w
        height = self.rect.h
        if self._auto_width:
            width = max(width, self.min_width)
        if self._auto_height:
            height = max(height, self.min_height)
        if width != self.rect.w or height != self.rect.h:
            self.rect = pygame.FRect(self.rect.x, self.rect.y, width, height)

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Text and caret color."""
        return self._color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self._color = value
        self._render_text()

    def on_resize(self, old_rect: pygame.FRect | None, new_rect: pygame.FRect):
        """Rebuild ``image`` and keep the caret inside the field.

        Args:
            old_rect: Previous rectangle, or ``None`` the first time one is assigned.
            new_rect: Rectangle that was just assigned.
        """
        super().on_resize(old_rect, new_rect)
        if hasattr(self, '_scroll'):
            self._ensure_cursor_visible()

    def on_focus_changed(self, focused: bool) -> None:
        """Show the caret and enable text input, or hide the caret when blurred.

        Args:
            focused: Whether this field now holds keyboard focus.
        """
        self._restart_cursor()
        self._set_text_input(focused)

    def on_click(self, event: pygame.event.Event, received: bool) -> bool:
        """Focus the field and move the caret to the click.

        Args:
            event: Mouse button-down event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this field takes the click.
        """
        if received or event.button != 1 or not self.abs_rect.collidepoint(event.pos):
            return False
        self.focused = True
        self.cursor = self._index_at(event.pos[0] - self.abs_rect.x)
        return True

    def on_key(self, event: pygame.event.Event, received: bool) -> bool:
        """Edit the field when it is focused. Printable text arrives via ``TEXTINPUT``.

        Args:
            event: Key-down event.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when this field is focused and the key was not already consumed.
        """
        if not self.focused or received:
            return False
        key = event.key
        mods = event.mod
        if key == pygame.K_BACKSPACE:
            self._delete_backward()
        elif key == pygame.K_DELETE:
            self._delete_forward()
        elif key == pygame.K_LEFT:
            self.cursor -= 1
        elif key == pygame.K_RIGHT:
            self.cursor += 1
        elif key == pygame.K_HOME:
            self.cursor = 0
        elif key == pygame.K_END:
            self.cursor = len(self._text)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.on_submit is not None:
                self.on_submit(self._text)
        elif key == pygame.K_v and mods & _SHORTCUT_MODS:
            self._paste()
        return True

    def on_text(self, event: pygame.event.Event, received: bool) -> bool:
        """Insert ``TEXTINPUT`` text at the caret.

        Args:
            event: Text-input event. ``event.text`` is the characters to insert.
            received: Whether an earlier handler already consumed ``event``.

        Returns:
            ``True`` when the characters were inserted.
        """
        if not self.focused or received:
            return False
        self._insert(event.text)
        return True

    def update(self, dt: float):
        """Blink the caret while this field is focused.

        Args:
            dt: Seconds since the previous update.
        """
        if not self.focused:
            return
        self._blink += dt
        if self._blink >= _BLINK_SECONDS:
            self._blink %= _BLINK_SECONDS
            self._cursor_on = not self._cursor_on
            self.dirty = max(self.dirty, DIRTY_CONTENT)

    def draw(self):
        """Draw the background, text, and caret."""
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        super().draw()
        y = self._text_y()
        pad = self.outline_width
        self.image.blit(self.text_image, (self.padding[0] - self._scroll - pad, y - pad))
        if self.focused and self._cursor_on:
            font = widget_font(self)
            caret_x = self.padding[0] + font.size(self._text[:self._cursor])[0] - self._scroll
            pygame.draw.rect(
                self.image,
                self._color,
                pygame.Rect(int(caret_x), int(y), 1, font.get_height()),
            )
        self._paint_border()

    def _render_text(self) -> None:
        self.text_image = render_text(
            widget_font(self),
            self._text,
            self._color,
            outline_color=self.outline_color,
            outline_width=self.outline_width,
        )
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    def _restart_cursor(self) -> None:
        self._cursor_on = True
        self._blink = 0.0
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    def _text_y(self) -> float:
        inner_h = self.rect.h - self.padding[1] * 2
        return self.padding[1] + max(0, (inner_h - widget_font(self).get_height()) / 2)

    def _ensure_cursor_visible(self) -> None:
        if not hasattr(self, '_rect'):
            return
        caret = widget_font(self).size(self._text[:self._cursor])[0]
        view = max(1, self.rect.w - self.padding[0] * 2)
        if caret - self._scroll > view - 1:
            self._scroll = caret - (view - 1)
        self._scroll = min(self._scroll, caret)
        self._scroll = max(self._scroll, 0)

    def _index_at(self, local_x: float) -> int:
        target = local_x - self.padding[0] + self._scroll
        if target <= 0:
            return 0
        previous = 0
        for index in range(1, len(self._text) + 1):
            width = widget_font(self).size(self._text[:index])[0]
            if target < (previous + width) / 2:
                return index - 1
            previous = width
        return len(self._text)

    def _insert(self, text: str) -> None:
        text = ''.join(ch for ch in text if ch.isprintable())
        if not text:
            return
        index = self._cursor
        # Set the caret before assigning text so ``on_change`` sees its new index.
        self._cursor = index + len(text)
        self.text = self._text[:index] + text + self._text[index:]

    def _delete_backward(self) -> None:
        if self._cursor <= 0:
            return
        index = self._cursor
        self._cursor = index - 1
        self.text = self._text[:index - 1] + self._text[index:]

    def _delete_forward(self) -> None:
        if self._cursor >= len(self._text):
            return
        index = self._cursor
        self.text = self._text[:index] + self._text[index + 1:]

    def _paste(self) -> None:
        try:
            pasted = pygame.scrap.get_text()
        except pygame.error:
            return
        self._insert(pasted)

    def _set_text_input(self, focused: bool) -> None:
        if not pygame.get_init():
            return
        try:
            if focused:
                pygame.key.start_text_input()
                if getattr(self, '_rect', None) is not None:
                    pygame.key.set_text_input_rect(self.abs_rect)
            else:
                pygame.key.stop_text_input()
        except pygame.error:
            return


def _single_line(value: str) -> str:
    return str(value).replace('\n', '').replace('\r', '')
