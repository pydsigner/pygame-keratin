"""Painting layers for a widget background.

A :class:`Background` is a stack of :class:`Layer` objects drawn from bottom
to top, then clipped to ``radius``. Each layer paints itself. Generated
layers use the owning widget's rectangle, so a resize paints again at the
new size. Gradients take CSS-style color stops: a fraction from ``0`` to
``1``, or omitted and spaced evenly.
"""

import abc
import math
import typing

import numpy as np
import pygame

if typing.TYPE_CHECKING:
    from .widget import Widget

_Cache = dict[tuple[object, ...], pygame.Surface]


def _rgba(color: pygame.typing.ColorLike) -> tuple[int, int, int, int]:
    value = pygame.Color(color)
    return (value.r, value.g, value.b, value.a)


class Layer(abc.ABC):
    """One painter in a :class:`Background` stack.

    Subclass this and implement :meth:`copy` and :meth:`paint`. ``paint``
    draws into ``target`` at ``size``. ``cache`` is cleared when the
    background's layers or radius change; include ``size`` and every value
    the paint depends on in its keys.
    """

    @abc.abstractmethod
    def copy(self) -> 'Layer':
        """Return a detached copy of this layer."""

    @abc.abstractmethod
    def paint(self,
              target: pygame.Surface,
              size: tuple[int, int],
              cache: _Cache) -> None:
        """Draw this layer into ``target``."""


class ColorLayer(Layer):
    """Solid fill of ``color`` across the widget."""

    def __init__(self, color: pygame.typing.ColorLike):
        """Create a solid fill.

        Args:
            color: Color painted across the widget.
        """
        self.color = color

    def copy(self) -> 'ColorLayer':
        """Return a detached copy of this layer.

        Returns:
            A new :class:`ColorLayer` with the same color.
        """
        return ColorLayer(self.color)

    def paint(self, target: pygame.Surface, size: tuple[int, int], cache: _Cache) -> None:
        target.fill(self.color)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ColorLayer) and self.color == other.color


class ColorStop:
    """A color and where it sits along a gradient.

    ``position`` is a fraction of the gradient line, ``0`` at the start and
    ``1`` at the end, the same scale as a CSS percentage. ``None`` is spaced
    evenly between the neighboring stops that do have positions. The first
    stop defaults to ``0`` and the last to ``1``.
    """

    def __init__(self, color: pygame.typing.ColorLike, position: float | None = None):
        """Create a stop.

        Args:
            color: Color of this stop.
            position: Fraction from ``0`` to ``1``, or ``None`` to space this
                stop evenly between its neighbors.
        """
        self.color = color
        self.position = None if position is None else float(position)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ColorStop) and self.color == other.color and self.position == other.position


StopLike = ColorStop | pygame.typing.ColorLike
Direction = float | str


class GradientLayer(Layer):
    """Linear blend through color stops, like CSS ``linear-gradient``.

    ``direction`` is a CSS angle in degrees (``0`` points up, ``90`` points
    right) or a side or corner such as ``'to bottom'`` or ``'to top right'``.
    The default, ``'to bottom'``, runs from the top edge to the bottom edge.
    ``vertical=False`` is ``'to right'``. A corner direction follows the
    diagonal of the widget, so its angle depends on the box.
    """

    def __init__(self, *stops: StopLike, vertical: bool | None = None, direction: Direction = 'to bottom'):
        """Create a linear gradient.

        Args:
            *stops: Colors or :class:`ColorStop` values, in order.
            vertical: ``True`` is ``'to bottom'`` and ``False`` is ``'to right'``.
                ``None`` leaves ``direction`` in charge.
            direction: CSS angle in degrees, or a side or corner such as
                ``'to bottom'``.
        """
        if vertical is not None:
            direction = 'to bottom' if vertical else 'to right'
        self.direction = _linear_direction(direction)
        self.stops = _normalize_stops(stops)

    def copy(self) -> 'GradientLayer':
        """Return a detached copy of this layer.

        Returns:
            A new :class:`GradientLayer` with the same stops and direction.
        """
        return GradientLayer(*self.stops, direction=self.direction)

    def paint(self, target: pygame.Surface, size: tuple[int, int], cache: _Cache) -> None:
        amount = _linear_amount(size, self.direction)
        _blit_gradient(target, size, cache, ('linear', size, self.direction), self.stops, amount=amount)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, GradientLayer) and self.stops == other.stops and self.direction == other.direction


class RadialGradientLayer(Layer):
    """Blend through color stops on a centered circle or ellipse.

    This is CSS ``radial-gradient`` with ``at center``. ``shape`` is
    ``'ellipse'`` or ``'circle'``. ``extent`` is ``closest-side``,
    ``farthest-side``, ``closest-corner``, or ``farthest-corner``. The default
    ellipse meets the middle of each edge (``closest-side``). On a centered
    gradient the two side keywords describe the same shape, and so do the two
    corner keywords. CSS itself defaults to ``farthest-corner``; pass that
    extent to get it.
    """

    def __init__(self, *stops: StopLike, shape: str = 'ellipse', extent: str = 'closest-side'):
        """Create a radial gradient centered on the widget.

        Args:
            *stops: Colors or :class:`ColorStop` values, from the center outward.
            shape: ``'ellipse'`` or ``'circle'``.
            extent: ``closest-side``, ``farthest-side``, ``closest-corner``, or
                ``farthest-corner``.
        """
        self.shape = _choice('shape', shape, _SHAPES)
        self.extent = _choice('extent', extent, _EXTENTS)
        self.stops = _normalize_stops(stops)

    def copy(self) -> 'RadialGradientLayer':
        """Return a detached copy of this layer.

        Returns:
            A new :class:`RadialGradientLayer` with the same stops, shape, and extent.
        """
        return RadialGradientLayer(*self.stops, shape=self.shape, extent=self.extent)

    def paint(self, target: pygame.Surface, size: tuple[int, int], cache: _Cache) -> None:
        amount = _radial_amount(size, self.shape, self.extent)
        kind = ('radial', size, self.shape, self.extent)
        _blit_gradient(target, size, cache, kind, self.stops, amount=amount)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, RadialGradientLayer)
            and self.stops == other.stops
            and self.shape == other.shape
            and self.extent == other.extent
        )


class RectGradientLayer(Layer):
    """Blend through color stops from the center onto a rounded rectangle.

    CSS writes this as ``rect-gradient()``. An optional px length before the
    stops is ``radius``; omitting it keeps the corners square.

    The rectangle is the widget itself. ``radius`` is its corner radius in
    pixels; ``0`` keeps the corners square. Pixels outside the rounded shape
    use the last stop. This radius is the gradient's shape, separate from
    :attr:`Background.radius`, which clips the finished stack. Stop positions
    run from the center to that edge, on the same ``0`` to ``1`` scale as a
    CSS percentage.
    """

    def __init__(self, *stops: StopLike, radius: int = 0):
        """Create a gradient that ends on a rounded rectangle.

        Args:
            *stops: Colors or :class:`ColorStop` values, from the center outward.
            radius: Corner radius of the gradient shape, in pixels. ``0`` keeps
                the corners square.
        """
        self.stops = _normalize_stops(stops)
        self.radius = max(0, int(radius))

    def copy(self) -> 'RectGradientLayer':
        """Return a detached copy of this layer.

        Returns:
            A new :class:`RectGradientLayer` with the same stops and radius.
        """
        return RectGradientLayer(*self.stops, radius=self.radius)

    def paint(self, target: pygame.Surface, size: tuple[int, int], cache: _Cache) -> None:
        amount = _rect_amount(size, self.radius)
        _blit_gradient(target, size, cache, ('rect', size, self.radius), self.stops, amount=amount)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, RectGradientLayer)
            and self.stops == other.stops
            and self.radius == other.radius
        )


class ImageLayer(Layer):
    """Surface blitted at the widget origin.

    With ``mask``, layers already painted show through only where this image
    is opaque. The image itself is then drawn on top.
    """

    def __init__(self, image: pygame.Surface, *, mask: bool = False):
        """Create an image layer.

        Args:
            image: Surface blitted at the widget origin.
            mask: When true, layers already painted show through only where
                ``image`` is opaque.
        """
        self.image = image
        self.mask = mask

    def copy(self) -> 'ImageLayer':
        """Return a detached copy of this layer.

        Returns:
            A new :class:`ImageLayer` using the same surface and mask flag.
        """
        return ImageLayer(self.image, mask=self.mask)

    def paint(self, target: pygame.Surface, size: tuple[int, int], cache: _Cache) -> None:
        """Blit this image, masking lower layers first when ``mask`` is set.

        Args:
            target: Surface the layer paints into.
            size: Width and height of the widget image, in pixels.
            cache: Surfaces reused across paints of this background.
        """
        if self.mask:
            target.blit(_coverage(size, self.image, cache), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        target.blit(self.image, (0, 0))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ImageLayer) and self.image is other.image and self.mask == other.mask


def fill(color: pygame.typing.ColorLike, *, radius: int = 0) -> 'Background':
    """A one-color background, optionally clipped to ``radius``.

    Args:
        color: Fill color of the single layer.
        radius: Corner radius in pixels. ``0`` leaves the background square.

    Returns:
        A :class:`Background` containing one :class:`ColorLayer`.
    """
    return Background(ColorLayer(color), radius=radius)


class Background:
    """Layer stack painted into a widget's image.

    Assigning ``layers`` or ``radius`` drops the paint cache and asks the
    bound widget to redraw. ``paint`` reads that widget's rectangle when it
    builds gradients and the rounded clip.
    """

    def __init__(self, *layers: Layer, radius: int = 0):
        """Create a layer stack.

        Args:
            *layers: Painters drawn from bottom to top.
            radius: Corner radius in pixels. ``0`` leaves the stack square.
        """
        self._layers = list(layers)
        self._radius = max(0, int(radius))
        self._owner: Widget | None = None
        self._on_change: typing.Callable[[], None] | None = None
        self._cache: _Cache = {}

    def bind(self, owner: 'Widget', on_change: typing.Callable[[], None]) -> None:
        """Remember the widget that should redraw when this background changes.

        Args:
            owner: Widget whose rectangle generated layers follow.
            on_change: Called after ``layers`` or ``radius`` is replaced.
        """
        self._owner = owner
        self._on_change = on_change

    def copy(self) -> 'Background':
        """Return an unbound background with the same layers and radius.

        Returns:
            A new :class:`Background` that is not bound to a widget.
        """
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
        """Replace ``target`` with this stack at the owner's current size.

        Args:
            target: Surface to clear and paint into.
        """
        target.fill((0, 0, 0, 0))
        size = self._size(target)
        if size[0] <= 0 or size[1] <= 0:
            return
        for layer in self._layers:
            layer.paint(target, size, self._cache)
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


def _blit_gradient(target: pygame.Surface,
                   size: tuple[int, int],
                   cache: _Cache,
                   kind: tuple[object, ...],
                   stops: tuple[ColorStop, ...],
                   *,
                   amount: np.ndarray) -> None:
    # ``kind`` identifies the shape. Stops stay beside it so a changed color
    # misses the cache without the layer having to clear it.
    key = kind + tuple((_rgba(stop.color), stop.position) for stop in stops)
    cached = cache.get(key)
    if cached is None:
        cached = _surface(_blend_stops(stops, amount), size)
        cache[key] = cached
    target.blit(cached, (0, 0))


def _blend_stops(stops: tuple[ColorStop, ...], amount: np.ndarray) -> np.ndarray:
    positions = np.array([_placed(stop) for stop in stops], dtype=np.float64)
    colors = np.array([_rgba(stop.color) for stop in stops], dtype=np.float64)
    index = np.searchsorted(positions, amount, side='right') - 1
    index = np.clip(index, 0, len(stops) - 2)
    start = positions[index]
    end = positions[index + 1]
    span = end - start
    local = np.ones(amount.shape, dtype=np.float64)
    np.divide(amount - start, span, out=local, where=span > 0)
    local = np.clip(local, 0.0, 1.0)
    pixels = colors[index] + (colors[index + 1] - colors[index]) * local[..., None]
    return np.ascontiguousarray(np.clip(pixels, 0, 255), dtype=np.uint8)


def _placed(stop: ColorStop) -> float:
    if stop.position is None:
        raise ValueError('gradient stop has no position')
    return stop.position


_SHAPES = frozenset({'circle', 'ellipse'})
_EXTENTS = frozenset({'closest-side', 'farthest-side', 'closest-corner', 'farthest-corner'})
_SIDE_ANGLES = {'to top': 0.0, 'to right': 90.0, 'to bottom': 180.0, 'to left': 270.0}
_CORNERS = {
    frozenset({'top', 'right'}): 'to top right',
    frozenset({'bottom', 'right'}): 'to bottom right',
    frozenset({'bottom', 'left'}): 'to bottom left',
    frozenset({'top', 'left'}): 'to top left',
}


def _choice(label: str, value: str, options: frozenset[str]) -> str:
    text = value.lower()
    if text not in options:
        listed = ', '.join(sorted(options))
        raise ValueError(f'unknown gradient {label} {value!r}; expected one of {listed}')
    return text


def _linear_direction(value: Direction) -> Direction:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise TypeError(f'gradient direction must be an angle or a side, not {value!r}')
    if isinstance(value, (int, float)):
        return float(value) % 360.0
    text = ' '.join(value.lower().split())
    if text in _SIDE_ANGLES:
        return _SIDE_ANGLES[text]
    parts = text.split()
    if len(parts) == 3 and parts[0] == 'to' and frozenset(parts[1:]) in _CORNERS:
        return _CORNERS[frozenset(parts[1:])]
    raise ValueError(f'unknown gradient direction {value!r}')


def _normalize_stops(values: tuple[StopLike, ...]) -> tuple[ColorStop, ...]:
    """Place omitted stop positions the way CSS does."""
    stops = [value if isinstance(value, ColorStop) else ColorStop(value) for value in values]
    if len(stops) < 2:
        raise ValueError('a gradient needs at least two color stops')
    if stops[0].position is None:
        stops[0] = ColorStop(stops[0].color, 0.0)
    if stops[-1].position is None:
        stops[-1] = ColorStop(stops[-1].color, 1.0)
    index = 0
    while index < len(stops):
        if stops[index].position is not None:
            index += 1
            continue
        start = index - 1
        while index < len(stops) and stops[index].position is None:
            index += 1
        end = index
        start_at = _placed(stops[start])
        end_at = _placed(stops[end])
        count = end - start
        for step in range(1, count):
            stops[start + step] = ColorStop(stops[start + step].color, start_at + (end_at - start_at) * step / count)
    placed: list[ColorStop] = []
    last = stops[0].position if stops[0].position is not None else 0.0
    for stop in stops:
        position = last if stop.position is None else max(last, stop.position)
        last = position
        placed.append(ColorStop(stop.color, position))
    return tuple(placed)


def _surface(pixels: np.ndarray, size: tuple[int, int]) -> pygame.Surface:
    return pygame.image.frombuffer(pixels.tobytes(), size, 'RGBA').convert_alpha()


def _coverage(size: tuple[int, int], image: pygame.Surface, cache: _Cache) -> pygame.Surface:
    key = ('coverage', size, id(image))
    cached = cache.get(key)
    if cached is not None:
        return cached
    mask = pygame.Surface(size, pygame.SRCALPHA)
    mask.blit(image, (0, 0))
    mask.fill((255, 255, 255, 255), special_flags=pygame.BLEND_RGB_MAX)
    cache[key] = mask
    return mask


def _linear_amount(size: tuple[int, int], direction: Direction) -> np.ndarray:
    """0 at the start of the CSS gradient line and 1 at its end."""
    width, height = size
    ys, xs = _centered(size)
    angle = _corner_angle(direction, width, height) if isinstance(direction, str) else direction
    theta = math.radians(angle)
    dx = math.sin(theta)
    # CSS 0deg points up. ``ys`` grows downward, so up is negative.
    dy = -math.cos(theta)
    half = abs(width / 2 * dx) + abs(height / 2 * dy)
    if half < 1e-6:
        return np.zeros((height, width))
    return (xs * dx + ys * dy) / (2 * half) + 0.5


def _corner_angle(direction: str, width: float, height: float) -> float:
    """CSS angle of the diagonal named by ``direction``, in degrees."""
    vector = {
        'to top right': (width, height),
        'to bottom right': (width, -height),
        'to bottom left': (-width, -height),
        'to top left': (-width, height),
    }[direction]
    return math.degrees(math.atan2(vector[0], vector[1])) % 360.0


def _radial_amount(size: tuple[int, int], shape: str, extent: str) -> np.ndarray:
    """0 at the center and 1 on the ending shape. Farther pixels stay at 1."""
    width, height = size
    ys, xs = _centered(size)
    half_w = max(width / 2, 1e-6)
    half_h = max(height / 2, 1e-6)
    if shape == 'circle':
        if extent == 'closest-side':
            radius = min(half_w, half_h)
        elif extent == 'farthest-side':
            radius = max(half_w, half_h)
        else:
            radius = math.hypot(half_w, half_h)
        distance = np.sqrt(xs ** 2 + ys ** 2) / radius
    else:
        scale = math.sqrt(2.0) if extent in ('closest-corner', 'farthest-corner') else 1.0
        distance = np.sqrt((xs / (half_w * scale)) ** 2 + (ys / (half_h * scale)) ** 2)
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
