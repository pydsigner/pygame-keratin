"""Text drawn with the cascaded font fields."""

import pygame

from .font import render_text, widget_font
from .widget import (
    ALIGN_BOTTOM,
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    ALIGN_TOP,
    DIRTY_CONTENT,
    DIRTY_LAYOUT,
    DIRTY_NONE,
    MAX_WIDGET_SIZE,
    AlignHorizontal,
    AlignVertical,
    Widget,
)

_FONT_ALIGN = {
    ALIGN_LEFT: pygame.FONT_LEFT,
    ALIGN_CENTER: pygame.FONT_CENTER,
    ALIGN_RIGHT: pygame.FONT_RIGHT,
}


class Label(Widget):
    """Text drawn with the cascaded font fields.

    ``font_family``, ``font_size``, ``font_weight``, ``font_italic``,
    ``outline_color``, and ``outline_width`` come from this label when set,
    and otherwise from its parents. Horizontal ``text_align`` is applied with
    ``Font.align`` inside the label's wrap width.
    """

    def __init__(self,
                 text: str,
                 color: pygame.typing.ColorLike = (255, 255, 255),
                 *,
                 text_align: tuple[AlignHorizontal, AlignVertical] = (ALIGN_LEFT, ALIGN_TOP),
                 **kw):
        """Create a label.

        Args:
            text: Text to draw. Newlines stay on their own lines.
            color: Text color.
            text_align: Horizontal and vertical alignment inside the label.
            **kw: ``Widget`` arguments, including the font fields.
        """
        super().__init__(**kw)
        self._text = text
        self._color = color
        self._text_align = text_align
        self._render_text()

    def on_font_changed(self) -> None:
        if hasattr(self, '_text'):
            self._render_text()

    def _scale_metrics(self, ratio: float) -> None:
        assigned = getattr(self, '_assigned_width', 0.0)
        self._scaling = True
        try:
            super()._scale_metrics(ratio)
        finally:
            self._scaling = False
        if assigned:
            self._assigned_width = assigned * ratio
        if hasattr(self, '_text'):
            self._render_text()
            self._fit_to_text()

    def _fit_to_text(self) -> None:
        """Resize the label to the rendered text, within min and max size.

        A parent font change can fit the label before this widget's own
        ``set_scale`` multiplies that fitted rectangle. Rendering again leaves
        the text size unchanged, so the rectangle has to be fitted explicitly.
        """
        if not hasattr(self, 'text_image') or getattr(self, '_rect', None) is None:
            return
        width = self.text_image.get_width() + self.padding[0] * 2
        height = self.text_image.get_height() + self.padding[1] * 2
        width = min(max(width, self.min_width), self.max_width)
        height = min(max(height, self.min_height), self.max_height)
        if self.rect.w == width and self.rect.h == height:
            return
        self._fitting = True
        try:
            self.rect = pygame.FRect(self.rect.x, self.rect.y, width, height)
        finally:
            self._fitting = False

    def _align_box(self) -> int:
        """Content width used to align wrapped or multiline lines, or ``0``."""
        pad = self.padding[0] * 2
        width = getattr(self, '_assigned_width', 0.0) or self.min_width
        if self.max_width < MAX_WIDGET_SIZE:
            width = self.max_width if width <= 0 else min(width, self.max_width)
        if width <= pad:
            return 0
        return int(width - pad)

    def _natural_width(self) -> int:
        """Unwrapped width of the widest line, ignoring ``Font.align``."""
        font = widget_font(self)
        widest = 0
        for line in self._text.split('\n'):
            widest = max(widest, font.size(line)[0])
        return widest

    def _wraplength(self) -> int:
        """Wrap width, or ``0`` when the text should stay on its own lines.

        Single-line text wraps only when it exceeds ``max_width``. A parent
        size or a later font change does not wrap it. Multiline text uses the
        alignment box so ``Font.align`` can place each line.
        """
        limit = int(self.max_width - self.padding[0] * 2) if self.max_width < MAX_WIDGET_SIZE else 0
        if '\n' in self._text:
            box = self._align_box()
            if limit > 0:
                return limit if box <= 0 else min(box, limit)
            return box
        if 0 < limit < self._natural_width():
            return limit
        return 0

    def _font_align(self) -> int:
        return _FONT_ALIGN.get(self._text_align[0], pygame.FONT_LEFT)

    def _render_text(self) -> None:
        # Font.align only affects a positive wraplength. Use that box for
        # multiline text and for lines that already exceed max_width. Leave
        # ordinary single-line text unwrapped so a tight parent size or a
        # later font change cannot split it.
        self._rendering = True
        try:
            wraplength = None
            for _ in range(4):
                next_wrap = self._wraplength()
                if next_wrap == wraplength:
                    break
                wraplength = next_wrap
                font = widget_font(self)
                font.align = self._font_align()
                self.text_image = render_text(
                    font,
                    self.text,
                    self.color,
                    outline_color=self.outline_color,
                    outline_width=self.outline_width,
                    wraplength=wraplength,
                )
                self.inner_rect = self.text_image.get_frect()
            # A same-size text change replaces inner_rect at the origin and does
            # not resize the label, so alignment has to be applied again here.
            self._align_text()
            self.dirty = max(self.dirty, DIRTY_CONTENT)
        finally:
            self._rendering = False

    @property
    def rect(self) -> pygame.FRect:
        """Position and size. Assigning a size records the wrap width and redraws."""
        return self._rect
    @rect.setter
    def rect(self, value: pygame.FRect):
        old_rect = getattr(self, '_rect', None)
        self._rect = value
        if not getattr(self, '_fitting', False) and not getattr(self, '_scaling', False):
            self._assigned_width = value.w
        size_changed = old_rect is None or self._rect.size != old_rect.size
        if size_changed:
            self.dirty = DIRTY_LAYOUT
            self.on_resize(old_rect, self._rect)
        if not hasattr(self, '_text'):
            return
        if size_changed and not getattr(self, '_rendering', False):
            self._render_text()
        else:
            self._align_text()

    @property
    def inner_rect(self) -> pygame.FRect:
        """Rectangle of the rendered text. Assigning it resizes the label to fit."""
        return self._inner_rect
    @inner_rect.setter
    def inner_rect(self, value: pygame.FRect):
        old_inner_rect = getattr(self, '_inner_rect', None)
        self._inner_rect = value
        if old_inner_rect is None or self._inner_rect.size != old_inner_rect.size:
            new_rect = value.inflate(self.padding[0] * 2, self.padding[1] * 2)
            new_rect.w = min(max(new_rect.w, self.min_size[0]), self.max_size[0])
            new_rect.h = min(max(new_rect.h, self.min_size[1]), self.max_size[1])
            self._fitting = True
            try:
                self.rect = new_rect
            finally:
                self._fitting = False

    @property
    def text_align(self) -> tuple[AlignHorizontal, AlignVertical]:
        """Horizontal and vertical alignment of the text inside the label."""
        return self._text_align
    @text_align.setter
    def text_align(self, value: tuple[AlignHorizontal, AlignVertical]):
        self._text_align = value
        self._render_text()

    def _align_text(self):
        if not hasattr(self, '_inner_rect') or getattr(self, '_rect', None) is None:
            return
        if self.text_align[0] == ALIGN_LEFT:
            self.inner_rect.left = self.padding[0]
        elif self.text_align[0] == ALIGN_CENTER:
            self.inner_rect.centerx = self.rect.w / 2
        elif self.text_align[0] == ALIGN_RIGHT:
            self.inner_rect.right = self.rect.w - self.padding[0]

        if self.text_align[1] == ALIGN_TOP:
            self.inner_rect.top = self.padding[1]
        elif self.text_align[1] == ALIGN_CENTER:
            self.inner_rect.centery = self.rect.h / 2
        elif self.text_align[1] == ALIGN_BOTTOM:
            self.inner_rect.bottom = self.rect.h - self.padding[1]

    @property
    def text(self) -> str:
        """The label's text, including newlines."""
        return self._text
    @text.setter
    def text(self, value: str):
        if self._text == value:
            return
        self._text = value
        self._render_text()

    @property
    def color(self) -> pygame.typing.ColorLike:
        """Text color."""
        return self._color
    @color.setter
    def color(self, value: pygame.typing.ColorLike):
        self._color = value
        self._render_text()

    def draw(self):
        if not self.visible or self.dirty == DIRTY_NONE:
            return
        super().draw()
        self.image.blit(self.text_image, self.inner_rect)
        self._paint_border()
