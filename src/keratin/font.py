"""Resolve cascaded font fields and draw outlined text.

Widgets store their own family, size, weight, italic, and outline fields.
A field left unset is read from the parent, so a family set on a root
container reaches the labels inside it. Pygame itself only has a bold flag,
so a weight of 600 or more is bold and anything lighter is regular.
"""

import pygame

_BOLD_WEIGHT = 600

_fonts: dict[tuple[str, int, bool, bool], pygame.font.Font] = {}


def widget_font(widget) -> pygame.font.Font:
    """The pygame font described by ``widget``'s cascaded font fields."""
    return pygame_font(widget.font_family, widget.font_size, widget.font_weight, widget.font_italic)


def pygame_font(family: str, size: int, weight: int, italic: bool) -> pygame.font.Font:
    """Return a cached SysFont for these choices."""
    key = (family, size, weight >= _BOLD_WEIGHT, italic)
    font = _fonts.get(key)
    if font is None:
        font = pygame.font.SysFont(key[0], key[1], bold=key[2], italic=key[3])
        _fonts[key] = font
    return font


def render_text(font: pygame.font.Font,
                text: str,
                color: pygame.typing.ColorLike,
                *,
                outline_color: pygame.typing.ColorLike | None = None,
                outline_width: int = 0,
                wraplength: int = 0) -> pygame.Surface:
    """Render ``text``, stroking it by ``outline_width`` when that is positive.

    The call uses ``font.align`` for wrapped and multiline lines. Cached fonts
    are shared, so this restores ``pygame.FONT_LEFT`` afterwards.

    The glyph origin stays ``outline_width`` pixels in from the surface origin,
    so a caret measured with ``font.size`` still lines up when the surface is
    blitted that far up and left.
    """
    try:
        fill = font.render(text, True, color, wraplength=wraplength)
        width = int(outline_width)
        if width <= 0 or outline_color is None:
            return fill
        outline = font.render(text, True, outline_color, wraplength=wraplength)
        surface = pygame.Surface(
            (fill.get_width() + width * 2, fill.get_height() + width * 2),
            pygame.SRCALPHA,
        )
        for dy in range(-width, width + 1):
            for dx in range(-width, width + 1):
                if dx * dx + dy * dy <= width * width and (dx or dy):
                    surface.blit(outline, (width + dx, width + dy))
        surface.blit(fill, (width, width))
        return surface
    finally:
        font.align = pygame.FONT_LEFT
