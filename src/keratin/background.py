"""Painting layers for a widget background.

A :class:`Background` is a stack of layers drawn from bottom to top, then
clipped to ``radius``. Generated layers use the owning widget's rectangle, so
a resize paints again at the new size.
"""

import typing

import numpy as np
import pygame

if typing.TYPE_CHECKING:
    from .widget import Widget


def _rgba(color: pygame.typing.ColorLike) -> tuple[int, int, int, int]:
    value = pygame.Color(color)
    return (value.r, value.g, value.b, value.a)


class ColorLayer:
    """Solid fill of ``color`` across the widget."""

    def __init__(self, color: pygame.typing.ColorLike):
        self.color = color

    def copy(self) -> 'ColorLayer':
        return ColorLayer(self.color)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ColorLayer) and self.color == other.color


class GradientLayer:
    """Linear blend from ``start`` to ``end``.

    ``vertical`` runs top to bottom. Otherwise the blend runs left to right.
    """

    def __init__(self,
                 start: pygame.typing.ColorLike,
                 end: pygame.typing.ColorLike,
                 *,
                 vertical: bool = True):
        self.start = start
        self.end = end
        self.vertical = vertical

    def copy(self) -> 'GradientLayer':
        return GradientLayer(self.start, self.end, vertical=self.vertical)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, GradientLayer)
            and self.start == other.start
            and self.end == other.end
            and self.vertical == other.vertical
        )


class RadialGradientLayer:
    """Blend from ``start`` at the center to ``end`` on a fitted ellipse.

    The ellipse touches the middle of each widget edge. Corners lie outside
    it and use ``end``.
    """

    def __init__(self, start: pygame.typing.ColorLike, end: pygame.typing.ColorLike):
        self.start = start
        self.end = end

    def copy(self) -> 'RadialGradientLayer':
        return RadialGradientLayer(self.start, self.end)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, RadialGradientLayer) and self.start == other.start and self.end == other.end


class RectGradientLayer:
    """Blend from ``start`` at the center to ``end`` on a rounded rectangle.

    The rectangle is the widget itself. ``radius`` is its corner radius in
    pixels; ``0`` keeps the corners square. Pixels outside the rounded shape
    use ``end``. This radius is the gradient's shape, separate from
    :attr:`Background.radius`, which clips the finished stack.
    """

    def __init__(self,
                 start: pygame.typing.ColorLike,
                 end: pygame.typing.ColorLike,
                 *,
                 radius: int = 0):
        self.start = start
        self.end = end
        self.radius = max(0, int(radius))

    def copy(self) -> 'RectGradientLayer':
        return RectGradientLayer(self.start, self.end, radius=self.radius)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, RectGradientLayer)
            and self.start == other.start
            and self.end == other.end
            and self.radius == other.radius
        )


class ImageLayer:
    """Surface blitted at the widget origin.

    With ``mask``, layers already painted show through only where this image
    is opaque. The image itself is then drawn on top.
    """

    def __init__(self, image: pygame.Surface, *, mask: bool = False):
        self.image = image
        self.mask = mask

    def copy(self) -> 'ImageLayer':
        return ImageLayer(self.image, mask=self.mask)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ImageLayer) and self.image is other.image and self.mask == other.mask


Layer = ColorLayer | GradientLayer | RadialGradientLayer | RectGradientLayer | ImageLayer


def fill(color: pygame.typing.ColorLike, *, radius: int = 0) -> 'Background':
    """A one-color background, optionally clipped to ``radius``."""
    return Background(ColorLayer(color), radius=radius)


class Background:
    """Layer stack painted into a widget's image.

    Assigning ``layers`` or ``radius`` drops the paint cache and asks the
    bound widget to redraw. ``paint`` reads that widget's rectangle when it
    builds gradients and the rounded clip.
    """

    def __init__(self, *layers: Layer, radius: int = 0):
        self._layers = list(layers)
        self._radius = max(0, int(radius))
        self._owner: 'Widget | None' = None
        self._on_change: typing.Callable[[], None] | None = None
        self._cache: dict[tuple, pygame.Surface] = {}

    def bind(self, owner: 'Widget', on_change: typing.Callable[[], None]) -> None:
        """Remember the widget that should redraw when this background changes."""
        self._owner = owner
        self._on_change = on_change

    def copy(self) -> 'Background':
        """Return an unbound background with the same layers and radius."""
        return Background(*(layer.copy() for layer in self._layers), radius=self._radius)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Background)
            and self._radius == other._radius
            and self._layers == other._layers
        )

    @property
    def layers(self) -> tuple[Layer, ...]:
        """Layers drawn from bottom to top."""
        return tuple(self._layers)
    @layers.setter
    def layers(self, value: typing.Iterable[Layer]):
        self._layers = list(value)
        self._touch()

    @property
    def radius(self) -> int:
        """Corner radius in pixels. ``0`` leaves the stack square."""
        return self._radius
    @radius.setter
    def radius(self, value: int):
        self._radius = max(0, int(value))
        self._touch()

    def paint(self, target: pygame.Surface) -> None:
        """Replace ``target`` with this stack at the owner's current size."""
        target.fill((0, 0, 0, 0))
        size = self._size(target)
        if size[0] <= 0 or size[1] <= 0:
            return
        for layer in self._layers:
            self._paint_layer(target, size, layer)
        if self._radius:
            target.blit(self._rounded(size), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    def _touch(self) -> None:
        self._cache.clear()
        if self._on_change is not None:
            self._on_change()

    def _size(self, target: pygame.Surface) -> tuple[int, int]:
        rect = getattr(self._owner, '_rect', None)
        if rect is None:
            return target.get_size()
        return (max(0, int(rect.w)), max(0, int(rect.h)))

    def _paint_layer(self, target: pygame.Surface, size: tuple[int, int], layer: Layer) -> None:
        if isinstance(layer, ColorLayer):
            target.fill(layer.color)
            return
        if isinstance(layer, ImageLayer):
            if layer.mask:
                target.blit(self._coverage(size, layer.image), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            target.blit(layer.image, (0, 0))
            return
        target.blit(self._gradient(size, layer), (0, 0))

    def _gradient(self,
                  size: tuple[int, int],
                  layer: GradientLayer | RadialGradientLayer | RectGradientLayer) -> pygame.Surface:
        key = _gradient_key(size, layer)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        surface = _surface(_gradient_pixels(size, layer), size)
        self._cache[key] = surface
        return surface

    def _coverage(self, size: tuple[int, int], image: pygame.Surface) -> pygame.Surface:
        key = ('coverage', size, id(image))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        mask = pygame.Surface(size, pygame.SRCALPHA)
        mask.blit(image, (0, 0))
        mask.fill((255, 255, 255, 255), special_flags=pygame.BLEND_RGB_MAX)
        self._cache[key] = mask
        return mask

    def _rounded(self, size: tuple[int, int]) -> pygame.Surface:
        key = ('rounded', size, self._radius)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        mask = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(
            mask, (255, 255, 255, 255), pygame.Rect((0, 0), size), border_radius=self._radius,
        )
        self._cache[key] = mask
        return mask


def _surface(pixels: np.ndarray, size: tuple[int, int]) -> pygame.Surface:
    return pygame.image.frombuffer(pixels.tobytes(), size, 'RGBA').convert_alpha()


def _gradient_key(size: tuple[int, int],
                  layer: GradientLayer | RadialGradientLayer | RectGradientLayer) -> tuple:
    start, end = _rgba(layer.start), _rgba(layer.end)
    if isinstance(layer, GradientLayer):
        return ('linear', size, start, end, layer.vertical)
    if isinstance(layer, RadialGradientLayer):
        return ('radial', size, start, end)
    return ('rect', size, start, end, layer.radius)


def _gradient_pixels(size: tuple[int, int],
                     layer: GradientLayer | RadialGradientLayer | RectGradientLayer) -> np.ndarray:
    start = np.array(_rgba(layer.start), dtype=np.float64)
    end = np.array(_rgba(layer.end), dtype=np.float64)
    if isinstance(layer, GradientLayer):
        amount = _linear_amount(size, layer.vertical)
    elif isinstance(layer, RadialGradientLayer):
        amount = _radial_amount(size)
    else:
        amount = _rect_amount(size, layer.radius)
    pixels = start + (end - start) * amount[..., None]
    return np.ascontiguousarray(np.clip(pixels, 0, 255), dtype=np.uint8)


def _linear_amount(size: tuple[int, int], vertical: bool) -> np.ndarray:
    width, height = size
    count = height if vertical else width
    stops = np.linspace(0.0, 1.0, count)
    if vertical:
        return np.repeat(stops[:, None], width, axis=1)
    return np.repeat(stops[None, :], height, axis=0)


def _radial_amount(size: tuple[int, int]) -> np.ndarray:
    """0 at the center, 1 on the ellipse that touches the widget edges."""
    width, height = size
    ys, xs = _centered(size)
    horizontal = max(width / 2, 1e-6)
    vertical = max(height / 2, 1e-6)
    distance = np.sqrt((xs / horizontal) ** 2 + (ys / vertical) ** 2)
    return np.clip(distance, 0.0, 1.0)


def _rect_amount(size: tuple[int, int], radius: int) -> np.ndarray:
    """0 at the center, 1 on the rounded rectangle, and 1 outside it."""
    width, height = size
    half_w = width / 2
    half_h = height / 2
    corner = min(float(radius), half_w, half_h)
    ys, xs = _centered(size)
    qx = np.abs(xs) - (half_w - corner)
    qy = np.abs(ys) - (half_h - corner)
    outside = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2)
    inside = np.minimum(np.maximum(qx, qy), 0.0)
    distance = outside + inside - corner
    center = -min(half_w, half_h)
    if center == 0:
        return np.zeros((height, width))
    # ``distance`` is 0 on the edge and ``center`` (negative) in the middle.
    return np.clip(1.0 - distance / center, 0.0, 1.0)


def _centered(size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    width, height = size
    ys = np.arange(height)[:, None] + 0.5 - height / 2
    xs = np.arange(width)[None, :] + 0.5 - width / 2
    return ys, xs
