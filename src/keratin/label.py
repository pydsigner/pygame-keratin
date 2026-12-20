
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
    AlignHorizontal,
    AlignVertical,
    Widget,
)


class Label(Widget):
    """Text drawn with the cascaded font fields.

    ``font_family``, ``font_size``, ``font_weight``, ``font_italic``,
    ``outline_color``, and ``outline_width`` come from this label when set,
    and otherwise from its parents.
    """

    def __init__(self,
                 text: str,
                 color: pygame.typing.ColorLike = (255, 255, 255),
                 *,
                 text_align: tuple[AlignHorizontal, AlignVertical] = (ALIGN_LEFT, ALIGN_TOP),
                 **kw):
        super().__init__(**kw)
        self._text = text
        self._color = color
        self._text_align = text_align
        self._render_text()

    def on_font_changed(self) -> None:
        if hasattr(self, '_text'):
            self._render_text()

    def _render_text(self) -> None:
        # If the text contains newlines, the image width is wraplength even
        # when the lines themselves are shorter. The outline sits inside the
        # returned surface, around the glyphs.
        self.text_image = render_text(
            widget_font(self),
            self.text,
            self.color,
            outline_color=self.outline_color,
            outline_width=self.outline_width,
            wraplength=int(self.max_width - self.padding[0] * 2),
        )
        self.inner_rect = self.text_image.get_frect()
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    @property
    def rect(self) -> pygame.FRect:
        return self._rect
    @rect.setter
    def rect(self, value: pygame.FRect):
        old_rect = getattr(self, '_rect', None)
        self._rect = value
        if old_rect is None or self._rect.size != old_rect.size:
            self.dirty = DIRTY_LAYOUT
            self.on_resize(old_rect, self._rect)
        self._align_text()

    @property
    def inner_rect(self) -> pygame.FRect:
        return self._inner_rect
    @inner_rect.setter
    def inner_rect(self, value: pygame.FRect):
        old_inner_rect = getattr(self, '_inner_rect', None)
        self._inner_rect = value
        if old_inner_rect is None or self._inner_rect.size != old_inner_rect.size:
            new_rect = value.inflate(self.padding[0] * 2, self.padding[1] * 2)
            new_rect.w = min(max(new_rect.w, self.min_size[0]), self.max_size[0])
            new_rect.h = min(max(new_rect.h, self.min_size[1]), self.max_size[1])
            self.rect = new_rect

    @property
    def text_align(self) -> tuple[AlignHorizontal, AlignVertical]:
        return self._text_align
    @text_align.setter
    def text_align(self, value: tuple[AlignHorizontal, AlignVertical]):
        self._text_align = value
        self._align_text()
        self.dirty = max(self.dirty, DIRTY_CONTENT)

    def _align_text(self):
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
        return self._text
    @text.setter
    def text(self, value: str):
        if self._text == value:
            return
        self._text = value
        self._render_text()

    @property
    def color(self):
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
