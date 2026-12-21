"""Turn a CSS stylesheet into widget style declarations.

The subset is the properties a widget already stores: color, padding, font
fields, box size, and one background. ``width`` and ``height`` set ``rect``.
``min-size`` and ``max-size`` are width then height; the longhands
``min-width``, ``min-height``, ``max-width``, and ``max-height`` set one
axis. ``growth-rate`` and ``shrink-rate`` are one number for both axes, or
width then height. ``border``, ``border-width``, ``border-color``, and
``border-style`` set a uniform stroke. The style is ``solid`` or ``none``.
``linear-gradient()``, ``radial-gradient()``, and
``rect-gradient()`` build :class:`~keratin.background.GradientLayer`,
:class:`~keratin.background.RadialGradientLayer`, and
:class:`~keratin.background.RectGradientLayer`. Stop positions are
percentages. ``rect-gradient()`` takes an optional px corner radius before
the stops. ``border-radius`` is its own property, so a later
``:hover`` or ``:pressed`` rule can change the background and keep
the radius from an earlier rule.

Commands are not style properties and have no CSS form here.
"""

import typing

import pygame
import tinycss2
import tinycss2.ast

from .background import (
    Background,
    ColorLayer,
    ColorStop,
    GradientLayer,
    Layer,
    RadialGradientLayer,
    RectGradientLayer,
)

_Color = tuple[int, int, int, int]
_BOX = frozenset({
    'width', 'height',
    'min-width', 'min-height', 'max-width', 'max-height',
    'min-size', 'max-size',
    'growth-rate', 'shrink-rate',
})
_BORDER = frozenset({'border', 'border-width', 'border-color', 'border-style'})
_BORDER_STYLES = frozenset({'solid', 'none'})
_Token = tinycss2.ast.Node
_EXTENTS = frozenset({'closest-side', 'farthest-side', 'closest-corner', 'farthest-corner'})
_SHAPES = frozenset({'circle', 'ellipse'})
_WEIGHTS = {'normal': 400, 'bold': 700}
_SIMPLE: dict[str, typing.Callable[[list[_Token]], tuple[str, object]]] = {
    'color': lambda tokens: ('color', _color(tokens)),
    'padding': lambda tokens: ('padding', _padding(tokens)),
    'font-family': lambda tokens: ('font_family', _font_family(tokens)),
    'font-size': lambda tokens: ('font_size', _whole_pixels(_one(tokens), 'font-size')),
    'font-weight': lambda tokens: ('font_weight', _font_weight(tokens)),
    'font-style': lambda tokens: ('font_italic', _font_style(tokens)),
}


def parse_stylesheet(text: str) -> list[tuple[str, dict[str, object]]]:
    """Return ``(selector, declarations)`` pairs from a CSS stylesheet.

    Args:
        text: Stylesheet source.

    Returns:
        Rules in source order. Each declaration map uses widget attribute names.

    Raises:
        ValueError: If a rule uses a property or value outside the subset.
    """
    rules: list[tuple[str, dict[str, object]]] = []
    for node in tinycss2.parse_stylesheet(text, skip_comments=True, skip_whitespace=True):
        if node.type == 'error':
            raise ValueError(node.message)
        if node.type == 'at-rule':
            raise ValueError(f'unsupported at-rule @{node.at_keyword}')
        if node.type != 'qualified-rule' or node.content is None:
            continue
        selector = tinycss2.serialize(node.prelude).strip()
        declarations = _declarations(node.content)
        if selector and declarations:
            rules.append((selector, declarations))
    return rules


def _declarations(content: typing.Iterable[_Token]) -> dict[str, object]:
    background = _BackgroundRule()
    border = _BorderRule()
    props: dict[str, object] = {}
    parsed = tinycss2.parse_declaration_list(content, skip_comments=True, skip_whitespace=True)
    for item in parsed:
        if item.type == 'error':
            raise ValueError(item.message)
        if item.type != 'declaration':
            continue
        if item.important:
            raise ValueError(f'{item.name} does not accept !important')
        _apply_declaration(props, background, border, item.name, _bare(item.value))
    built = background.build()
    if built is not None:
        props['background'] = built
    if background.radius is not None:
        props['border_radius'] = background.radius
    border.apply(props)
    return props


def _apply_declaration(props: dict[str, object],
                       background: '_BackgroundRule',
                       border: '_BorderRule',
                       name: str,
                       tokens: list[_Token]) -> None:
    if name in _BOX:
        props.update(_box(name, tokens))
        return
    if name in _BORDER:
        border.take(name, tokens)
        return
    writer = _SIMPLE.get(name)
    if writer is not None:
        key, value = writer(tokens)
        props[key] = value
        return
    if name == 'background':
        background.shorthand(tokens)
    elif name == 'background-color':
        background.color = ColorLayer(_color(tokens))
        background.used = True
    elif name == 'background-image':
        background.images = _images(tokens)
        background.used = True
    elif name == 'border-radius':
        background.radius = _whole_pixels(_one(tokens), 'border-radius')
    else:
        raise ValueError(f'unsupported CSS property {name!r}')


class _BackgroundRule:
    """Color, images, and radius gathered from one CSS rule."""

    def __init__(self) -> None:
        self.color: ColorLayer | None = None
        self.images: list[Layer] = []
        self.radius: int | None = None
        self.used = False

    def shorthand(self, tokens: list[_Token]) -> None:
        """Replace the color and images, as the ``background`` shorthand does.

        Args:
            tokens: Declaration value of the ``background`` property.
        """
        self.used = True
        self.color, self.images = _background_layers(tokens)

    def build(self) -> Background | None:
        """Return the background this rule described, if it described one.

        Returns:
            The background for this rule, or ``None`` when it set no color or image.
        """
        if not self.used:
            return None
        layers: list[Layer] = []
        if self.color is not None:
            layers.append(self.color)
        layers.extend(self.images)
        return Background(*layers)


class _BorderRule:
    """Uniform border gathered from one CSS rule."""

    def __init__(self) -> None:
        self.width: int | None = None
        self.color: _Color | None = None
        self.style: str | None = None

    def take(self, name: str, tokens: list[_Token]) -> None:
        """Read one border declaration. A later declaration replaces that part.

        Args:
            name: ``border``, ``border-width``, ``border-color``, or ``border-style``.
            tokens: Declaration value.
        """
        if name == 'border':
            self.width, self.color, self.style = _border_shorthand(tokens)
            return
        if name == 'border-width':
            self.width = _border_width(tokens)
            return
        if name == 'border-color':
            self.color = _color(tokens)
            return
        self.style = _border_style(tokens)

    def apply(self, props: dict[str, object]) -> None:
        """Write the border parts this rule set onto ``props``.

        Args:
            props: Widget attributes collected for this rule.
        """
        if self.style == 'none':
            props['border_width'] = 0
        elif self.width is not None:
            props['border_width'] = self.width
        if self.color is not None:
            props['border_color'] = self.color


def _border_shorthand(tokens: list[_Token]) -> tuple[int | None, _Color | None, str]:
    width: int | None = None
    color: _Color | None = None
    style: str | None = None
    if _ident(tokens) == 'none':
        return 0, None, 'none'
    for token in tokens:
        if _is_border_length(token):
            if width is not None:
                raise ValueError('border takes one width')
            width = _whole_pixels(token, 'border')
            continue
        word = token.value.lower() if isinstance(token, tinycss2.ast.IdentToken) else None
        if word in _BORDER_STYLES:
            if style is not None:
                raise ValueError('border takes one style')
            style = word
            continue
        if word in ('dashed', 'dotted', 'double', 'groove', 'ridge', 'inset', 'outset', 'hidden'):
            raise ValueError(f'unsupported border style {word!r}')
        if color is not None:
            raise ValueError('border takes one color')
        color = _color([token])
    if style is None:
        raise ValueError('border needs a style of solid or none')
    if style == 'none':
        return 0, color, style
    return width, color, style


def _border_width(tokens: list[_Token]) -> int:
    if not tokens or len(tokens) > 4:
        raise ValueError('border-width takes one to four lengths')
    widths = [_whole_pixels(token, 'border-width') for token in tokens]
    if any(width != widths[0] for width in widths):
        raise ValueError('border-width must be the same on every side')
    return widths[0]


def _border_style(tokens: list[_Token]) -> str:
    word = _ident(tokens)
    if word not in _BORDER_STYLES:
        raise ValueError('border-style must be solid or none')
    return word


def _is_border_length(token: _Token) -> bool:
    if isinstance(token, tinycss2.ast.NumberToken):
        return token.value == 0
    return isinstance(token, tinycss2.ast.DimensionToken) and token.unit.lower() == 'px'


def _background_layers(tokens: list[_Token]) -> tuple[ColorLayer | None, list[Layer]]:
    groups = _groups(tokens)
    if len(groups) == 1 and _ident(groups[0]) == 'none':
        return None, []
    color: ColorLayer | None = None
    images: list[Layer] = []
    for group in groups:
        gradient = _gradient_token(group)
        if gradient is not None:
            images.append(_gradient(gradient))
            continue
        if color is not None:
            raise ValueError('a background can name only one color')
        color = ColorLayer(_color(group))
    images.reverse()
    return color, images


def _images(tokens: list[_Token]) -> list[Layer]:
    if _ident(tokens) == 'none':
        return []
    images = []
    for group in _groups(tokens):
        gradient = _gradient_token(group)
        if gradient is None:
            raise ValueError('background-image accepts linear-gradient, radial-gradient, rect-gradient, or none')
        images.append(_gradient(gradient))
    images.reverse()
    return images


_gradient_types = frozenset({'linear-gradient', 'radial-gradient', 'rect-gradient'})
def _gradient_token(tokens: list[_Token]) -> tinycss2.ast.FunctionBlock | None:
    if (len(tokens) == 1
        and isinstance(tokens[0], tinycss2.ast.FunctionBlock)
        and tokens[0].name.lower() in _gradient_types):
            return tokens[0]
    return None


def _gradient(token: tinycss2.ast.FunctionBlock) -> Layer:
    groups = _groups(_bare(token.arguments))
    name = token.name.lower()
    if name == 'linear-gradient':
        return _linear(groups)
    if name == 'radial-gradient':
        return _radial(groups)
    return _rect(groups)


def _linear(groups: list[list[_Token]]) -> GradientLayer:
    if groups and _is_direction(groups[0]):
        direction = _direction(groups[0])
        groups = groups[1:]
    else:
        direction = 'to bottom'
    return GradientLayer(*_stops(groups), direction=direction)


def _radial(groups: list[list[_Token]]) -> RadialGradientLayer:
    shape = 'ellipse'
    extent = 'farthest-corner'
    if groups and _is_radial_preamble(groups[0]):
        shape, extent = _radial_preamble(groups[0])
        groups = groups[1:]
    return RadialGradientLayer(*_stops(groups), shape=shape, extent=extent)


def _rect(groups: list[list[_Token]]) -> RectGradientLayer:
    radius = 0
    if groups and _is_length(groups[0]):
        radius = _whole_pixels(groups[0][0], 'rect-gradient radius')
        groups = groups[1:]
    return RectGradientLayer(*_stops(groups), radius=radius)


def _is_length(tokens: list[_Token]) -> bool:
    if len(tokens) != 1:
        return False
    token = tokens[0]
    if isinstance(token, tinycss2.ast.NumberToken):
        return token.value == 0
    return isinstance(token, tinycss2.ast.DimensionToken) and token.unit.lower() == 'px'


def _is_direction(tokens: list[_Token]) -> bool:
    if not tokens:
        return False
    if isinstance(tokens[0], tinycss2.ast.IdentToken) and tokens[0].value.lower() == 'to':
        return True
    return isinstance(tokens[0], tinycss2.ast.DimensionToken) and tokens[0].unit.lower() in ('deg', 'turn')


def _direction(tokens: list[_Token]) -> float | str:
    first = tokens[0]
    if isinstance(first, tinycss2.ast.DimensionToken):
        if len(tokens) != 1:
            raise ValueError('a gradient angle is a single degree or turn value')
        scale = 360.0 if first.unit.lower() == 'turn' else 1.0
        if first.unit.lower() not in ('deg', 'turn'):
            raise ValueError('gradient angles must be deg or turn')
        return float(first.value) * scale
    sides = [token.value.lower() for token in tokens[1:] if isinstance(token, tinycss2.ast.IdentToken)]
    if not sides or len(sides) != len(tokens) - 1:
        raise ValueError('gradient direction must be an angle or to <side-or-corner>')
    return 'to ' + ' '.join(sides)


def _is_radial_preamble(tokens: list[_Token]) -> bool:
    word = _ident(tokens[:1])
    return word in _SHAPES or word in _EXTENTS or word == 'at'


def _radial_preamble(tokens: list[_Token]) -> tuple[str, str]:
    shape: str | None = None
    extent: str | None = None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not isinstance(token, tinycss2.ast.IdentToken):
            raise ValueError('unsupported radial-gradient shape')  # noqa: TRY004
        word = token.value.lower()
        if word in _SHAPES:
            shape = word
        elif word in _EXTENTS:
            extent = word
        elif word == 'at':
            index += 1
            if index >= len(tokens) or _ident(tokens[index:index + 1]) != 'center':
                raise ValueError('radial-gradient position must be center')
        else:
            raise ValueError(f'unsupported radial-gradient value {word!r}')
        index += 1
    return shape or 'ellipse', extent or 'farthest-corner'


def _stops(groups: list[list[_Token]]) -> list[ColorStop]:
    stops: list[ColorStop] = []
    for group in groups:
        if not group:
            raise ValueError('expected a color stop')
        color = _color(group[:1])
        positions = _stop_positions(group[1:])
        if not positions:
            stops.append(ColorStop(color))
        else:
            stops.extend(ColorStop(color, position) for position in positions)
    return stops


def _stop_positions(tokens: list[_Token]) -> list[float]:
    positions = []
    for token in tokens:
        if not isinstance(token, tinycss2.ast.PercentageToken):
            raise ValueError('gradient stop positions must be percentages')  # noqa: TRY004
        positions.append(token.value / 100.0)
    if len(positions) > 2:
        raise ValueError('a color stop accepts at most two positions')
    return positions


def _color(tokens: list[_Token]) -> _Color:
    if len(tokens) != 1:
        raise ValueError('expected a single color')
    token = tokens[0]
    if isinstance(token, tinycss2.ast.HashToken):
        return _hex_color(token.value)
    if isinstance(token, tinycss2.ast.IdentToken):
        return _named_color(token.value)
    if isinstance(token, tinycss2.ast.FunctionBlock) and token.name.lower() in ('rgb', 'rgba'):
        return _rgb_color(token)
    raise ValueError('expected a color')


def _hex_color(text: str) -> _Color:
    raw = text
    if len(raw) in (3, 4):
        raw = ''.join(char * 2 for char in raw)
    if len(raw) == 6:
        raw += 'ff'
    if len(raw) != 8:
        raise ValueError(f'invalid color #{text}')
    try:
        number = int(raw, 16)
    except ValueError as exc:
        raise ValueError(f'invalid color #{text}') from exc
    return ((number >> 24) & 255, (number >> 16) & 255, (number >> 8) & 255, number & 255)


def _named_color(name: str) -> _Color:
    if name.lower() == 'transparent':
        return (0, 0, 0, 0)
    try:
        value = pygame.Color(name)
    except (ValueError, AttributeError) as exc:
        raise ValueError(f'invalid color {name!r}') from exc
    return (value.r, value.g, value.b, value.a)


def _rgb_color(token: tinycss2.ast.FunctionBlock) -> _Color:
    parts = _bare(token.arguments)
    slash = [index for index, item in enumerate(parts) if getattr(item, 'value', None) == '/']
    alpha_tokens = parts[slash[0] + 1:] if slash else []
    body = parts[:slash[0]] if slash else parts
    numbers = [
        item for item in body
        if not isinstance(item, tinycss2.ast.LiteralToken) or item.value != ','
    ]
    if len(numbers) == 4 and not alpha_tokens:
        alpha_tokens = numbers[3:]
        numbers = numbers[:3]
    if len(numbers) != 3 or len(alpha_tokens) > 1:
        raise ValueError('rgb() needs three channels')
    channels = [_channel(item) for item in numbers]
    alpha = 255 if not alpha_tokens else _alpha(alpha_tokens[0])
    return (channels[0], channels[1], channels[2], alpha)


def _channel(token: _Token) -> int:
    if isinstance(token, tinycss2.ast.PercentageToken):
        return _clamp(token.value / 100.0 * 255)
    if isinstance(token, tinycss2.ast.NumberToken):
        return _clamp(token.value)
    raise ValueError('rgb() channels must be numbers or percentages')


def _alpha(token: _Token) -> int:
    if isinstance(token, tinycss2.ast.PercentageToken):
        return _clamp(token.value / 100.0 * 255)
    if isinstance(token, tinycss2.ast.NumberToken):
        return _clamp(token.value * 255)
    raise ValueError('rgb() alpha must be a number or a percentage')


def _clamp(value: float) -> int:
    return max(0, min(255, round(value)))


def _box(name: str, tokens: list[_Token]) -> dict[str, object]:
    """Map one box property onto widget attributes."""
    if name in ('min-size', 'max-size'):
        width, height = _size_pair(tokens, name)
        stem = name.split('-')[0]
        return {f'{stem}_width': width, f'{stem}_height': height}
    if name in ('growth-rate', 'shrink-rate'):
        return {name.replace('-', '_'): _rate(tokens, name)}
    return {name.replace('-', '_'): _pixels(_one(tokens), name)}


def _size_pair(tokens: list[_Token], label: str) -> tuple[float, float]:
    lengths = [_pixels(token, label) for token in tokens]
    if len(lengths) == 1:
        return (lengths[0], lengths[0])
    if len(lengths) == 2:
        return (lengths[0], lengths[1])
    raise ValueError(f'{label} takes one length, or width then height')


def _rate(tokens: list[_Token], label: str) -> float | tuple[float, float]:
    if not tokens or len(tokens) > 2:
        raise ValueError(f'{label} takes one number, or width then height')
    values: list[float] = []
    for token in tokens:
        if not isinstance(token, tinycss2.ast.NumberToken):
            raise ValueError(f'{label} must be a unitless number')  # noqa: TRY004
        values.append(float(token.value))
    if len(values) == 1:
        return values[0]
    return (values[0], values[1])


def _padding(tokens: list[_Token]) -> tuple[float, float]:
    lengths = [_pixels(token, 'padding') for token in tokens]
    if len(lengths) == 1:
        return (lengths[0], lengths[0])
    if len(lengths) == 2:
        return (lengths[1], lengths[0])
    if len(lengths) == 3 and lengths[0] == lengths[2]:
        return (lengths[1], lengths[0])
    if len(lengths) == 4 and lengths[0] == lengths[2] and lengths[1] == lengths[3]:
        return (lengths[1], lengths[0])
    raise ValueError('padding must use the same inset on opposite sides')


def _font_family(tokens: list[_Token]) -> str:
    names: list[str] = []
    for token in tokens:
        if isinstance(token, tinycss2.ast.LiteralToken) and token.value == ',':
            break
        if isinstance(token, tinycss2.ast.StringToken):
            return token.value
        if isinstance(token, tinycss2.ast.IdentToken):
            names.append(token.value)
        else:
            raise ValueError('unsupported font-family')  # noqa: TRY004
    if not names:
        raise ValueError('expected a font-family')
    return ' '.join(names)


def _font_weight(tokens: list[_Token]) -> int:
    token = _one(tokens)
    if isinstance(token, tinycss2.ast.IdentToken):
        try:
            return _WEIGHTS[token.value.lower()]
        except KeyError as exc:
            raise ValueError(f'unsupported font-weight {token.value!r}') from exc
    if isinstance(token, tinycss2.ast.NumberToken) and token.value in (100, 200, 300, 400, 500, 600, 700, 800, 900):
        return int(token.value)
    raise ValueError('font-weight must be normal, bold, or a hundred from 100 to 900')


def _font_style(tokens: list[_Token]) -> bool:
    word = _ident(tokens)
    if word == 'normal':
        return False
    if word in ('italic', 'oblique'):
        return True
    raise ValueError('font-style must be normal, italic, or oblique')


def _pixels(token: _Token, label: str) -> float:
    if isinstance(token, tinycss2.ast.NumberToken) and token.value == 0:
        return 0.0
    if isinstance(token, tinycss2.ast.DimensionToken) and token.unit.lower() == 'px':
        return float(token.value)
    raise ValueError(f'{label} must be a px length')


def _whole_pixels(token: _Token, label: str) -> int:
    value = _pixels(token, label)
    if value != int(value):
        raise ValueError(f'{label} must be a whole number of pixels')
    return int(value)


def _one(tokens: list[_Token]) -> _Token:
    if len(tokens) != 1:
        raise ValueError('expected a single value')
    return tokens[0]


def _ident(tokens: list[_Token]) -> str | None:
    if len(tokens) == 1 and isinstance(tokens[0], tinycss2.ast.IdentToken):
        return tokens[0].value.lower()
    return None


def _bare(tokens: typing.Iterable[_Token]) -> list[_Token]:
    return [token for token in tokens if token.type not in ('whitespace', 'comment')]


def _groups(tokens: list[_Token]) -> list[list[_Token]]:
    groups: list[list[_Token]] = []
    current: list[_Token] = []
    for token in tokens:
        if isinstance(token, tinycss2.ast.LiteralToken) and token.value == ',':
            groups.append(current)
            current = []
        else:
            current.append(token)
    groups.append(current)
    return groups
