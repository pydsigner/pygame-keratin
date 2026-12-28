"""Stylesheet rules that set widget properties from CSS selectors.

Selectors are parsed with ``cssselect``. A type name matches a widget class
and its subclasses, case-insensitively, and a ``PascalCase`` name also matches
its hyphenated form (``grid-container`` matches ``GridContainer``). CSS classes
are tags: ``.menu`` matches a widget whose ``tags`` contain ``menu``. ``#save``
matches ``css_id``. ``:not()``, ``:hover``, and ``:pressed`` are supported,
along with the combinators `` `` (descendant), ``>``, ``+``, and ``~``.
``:hover`` and ``:pressed`` match while a widget's ``state`` is hover or
pressed. Buttons, drop-down menus, and combo boxes set that state.

When several rules set the same property, the one with the higher CSS
specificity wins. Equal specificity keeps the later rule. Properties passed
straight to the widget constructor stay as the caller set them.

:meth:`StyleManager.parse` and :meth:`StyleManager.load` read a CSS file for
the same properties, including ``width``, ``height``, ``min-size``,
``max-size``, ``growth-rate``, ``shrink-rate``, and a uniform ``border``.
Gradients use ``linear-gradient()``, ``radial-gradient()``, and
``rect-gradient()``. :meth:`StyleManager.load_defaults` appends the bundled
``defaults.css``.
"""

import inspect
import pathlib
import re
import typing
import weakref
from collections.abc import Iterable, Iterator, Mapping, MutableSet
from importlib.resources import files

from cssselect.parser import (
    Attrib,
    Class,
    CombinedSelector,
    Element,
    Function,
    Hash,
    Negation,
    Pseudo,
    SelectorSyntaxError,
    parse,
)

from .css import parse_stylesheet

if typing.TYPE_CHECKING:
    from .container import Container
    from .widget import Widget

_COMBINATORS = (' ', '>', '+', '~')
_KEBAB = re.compile(r'(?<=[a-z0-9])(?=[A-Z])')
# Same values as ButtonState. Kept here so style matching does not import button.
_STATE_PSEUDOS = {'hover': 1, 'pressed': 2}
_Tree = Element | Class | Hash | CombinedSelector | Negation | Pseudo


class TagSet(MutableSet[str]):
    """Set of tag names that restyles its widget when the members change."""

    def __init__(self, owner: 'Widget'):
        self._owner = owner
        self._data: set[str] = set()

    def __contains__(self, value: object) -> bool:
        return value in self._data

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        names = ', '.join(sorted(self._data))
        return f'{{{names}}}'

    def add(self, value: str) -> None:
        """Add ``value`` and restyle when it was not already present.

        Args:
            value: Tag name. An empty name or one with spaces is rejected.
        """
        tag = _tag_name(value)
        if tag in self._data:
            return
        self._data.add(tag)
        self._changed()

    def discard(self, value: object) -> None:
        """Remove ``value`` and restyle when it was present.

        Args:
            value: Tag name. Other types are ignored.
        """
        if not isinstance(value, str):
            return
        if value not in self._data:
            return
        self._data.remove(value)
        self._changed()

    def replace(self, values: Iterable[str]) -> None:
        """Replace the contents with ``values`` and restyle once if they differ.

        Args:
            values: Tag names that replace the current set.
        """
        new = {_tag_name(value) for value in values}
        if new == self._data:
            return
        self._data.clear()
        self._data.update(new)
        self._changed()

    def _changed(self) -> None:
        if self._owner._style.ready:
            self._owner.restyle_affected()


class _Rule:
    def __init__(self, tree: _Tree, declarations: dict[str, object], order: int):
        self.tree = tree
        self.declarations = declarations
        self.order = order
        self.specificity = tree.specificity()


class _Subject:
    """Widget stand-in used to match rules before the instance exists."""

    def __init__(self,
                 cls: type,
                 tags: set[str],
                 css_id: str | None,
                 parent: 'Widget | None'):
        self.cls = cls
        self.tags = tags
        self.css_id = css_id
        self.parent = parent


def element_names(cls: type) -> frozenset[str]:
    """Type names that select ``cls``, including superclasses and hyphenated forms.

    Returns:
        Lowercase type names and their hyphenated forms, such as ``textbutton``
        and ``text-button``.
    """
    names: set[str] = set()
    for klass in cls.mro():
        if klass is object:
            break
        name = klass.__name__
        names.add(name.lower())
        names.add(_KEBAB.sub('-', name).lower())
    return frozenset(names)


def _tag_name(value: object) -> str:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        raise ValueError(f'tag must be a non-empty string without spaces, not {value!r}')
    return value


def _names_of(node: 'Widget | _Subject') -> frozenset[str]:
    cls = node.cls if isinstance(node, _Subject) else type(node)
    return element_names(cls)


def _siblings_of(node: 'Widget | _Subject') -> list['Widget']:
    if isinstance(node, _Subject) or node.parent is None:
        return []
    children = getattr(node.parent, 'children', None)
    if not isinstance(children, dict) or node not in children:
        return []
    return list(children)


def _validate(tree: object) -> None:
    if isinstance(tree, CombinedSelector):
        if tree.combinator not in _COMBINATORS:
            raise ValueError(f'unsupported combinator {tree.combinator!r}')
        _validate(tree.selector)
        _validate(tree.subselector)
        return
    if isinstance(tree, (Class, Hash)):
        _validate(tree.selector)
        return
    if isinstance(tree, Negation):
        _validate(tree.selector)
        _validate(tree.subselector)
        return
    if isinstance(tree, Element):
        if tree.namespace not in (None, '*'):
            raise ValueError('namespaces are not supported in selectors')
        return
    if isinstance(tree, Pseudo):
        if tree.ident not in _STATE_PSEUDOS:
            supported = ', '.join(f':{name}' for name in _STATE_PSEUDOS)
            raise ValueError(f'unsupported pseudo-class :{tree.ident}; supported are {supported}')
        _validate(tree.selector)
        return
    if isinstance(tree, (Function, Attrib)):
        feature = type(tree).__name__.lower()
        raise ValueError(  # noqa: TRY004
            f'unsupported selector feature ({feature}); use type names, tags, ids, '
            ':not(), :hover, :pressed, and the combinators " ", ">", "+", "~"'
        )
    raise ValueError(f'unsupported selector {tree!r}')


def _parse_rules(selector: str) -> list:
    try:
        parsed = parse(selector)
    except SelectorSyntaxError as exc:
        raise ValueError(str(exc)) from exc
    if not parsed:
        raise ValueError(f'empty selector {selector!r}')
    trees = []
    for item in parsed:
        if item.pseudo_element is not None:
            raise ValueError('pseudo-elements are not supported')
        _validate(item.parsed_tree)
        trees.append(item.parsed_tree)
    return trees


def parse_subject(selector: str) -> tuple[str | None, set[str], str | None]:
    """Read the type, tags, and id from a selector that describes one widget.

    ``""`` and ``"*"`` describe any widget and add no tags. Combinators are
    rejected; use them in :meth:`StyleManager.add`, not when constructing.

    Args:
        selector: Simple selector such as ``".menu"`` or ``"button#save"``.

    Returns:
        The type name, or ``None``; the tag names; and the id, or ``None``.
    """
    if selector in ('', '*'):
        return None, set(), None
    trees = _parse_rules(selector)
    if len(trees) != 1:
        raise ValueError(f'{selector!r} must describe a single widget')
    return _read_subject(selector, trees[0])


def _read_subject(selector: str, tree: object) -> tuple[str | None, set[str], str | None]:
    element = None
    tags: set[str] = set()
    css_id = None
    while True:
        if isinstance(tree, Class):
            tags.add(tree.class_name)
            tree = tree.selector
        elif isinstance(tree, Hash):
            if css_id is not None:
                raise ValueError(f'{selector!r} has more than one id')
            css_id = tree.id
            tree = tree.selector
        elif isinstance(tree, Element):
            if tree.namespace not in (None, '*'):
                raise ValueError('namespaces are not supported in selectors')
            element = tree.element
            break
        else:
            raise ValueError(  # noqa: TRY004
                f'{selector!r} must describe one widget, without combinators; '
                'for example ".menu" or "button.negative#save"'
            )
    return element, tags, css_id


def matches(tree: object, node: 'Widget | _Subject') -> bool:
    """Whether ``tree`` matches ``node`` in its parent chain.

    Args:
        tree: Parsed selector tree.
        node: Widget or subject to test.

    Returns:
        ``True`` when ``node`` matches ``tree``, walking ancestors for a
        descendant combinator and previous siblings for ``+`` and ``~``.
    """
    if isinstance(tree, CombinedSelector):
        return _matches_combined(tree, node)
    if isinstance(tree, Negation):
        return matches(tree.selector, node) and not matches(tree.subselector, node)
    if isinstance(tree, Class):
        return tree.class_name in node.tags and matches(tree.selector, node)
    if isinstance(tree, Hash):
        return node.css_id == tree.id and matches(tree.selector, node)
    if isinstance(tree, Element):
        if tree.namespace not in (None, '*'):
            return False
        if tree.element is None:
            return True
        return tree.element.lower() in _names_of(node)
    if isinstance(tree, Pseudo):
        return _in_pseudo_state(tree.ident, node) and matches(tree.selector, node)
    return False


def _in_pseudo_state(ident: str, node: 'Widget | _Subject') -> bool:
    """Whether ``node`` is currently in the ``:hover`` or ``:pressed`` state."""
    if isinstance(node, _Subject):
        return False
    return getattr(node, 'state', 0) == _STATE_PSEUDOS[ident]


def _matches_combined(tree: CombinedSelector, node: 'Widget | _Subject') -> bool:
    if not matches(tree.subselector, node):
        return False
    combinator = tree.combinator
    if combinator == ' ':
        parent = node.parent
        while parent is not None:
            if matches(tree.selector, parent):
                return True
            parent = parent.parent
        return False
    if combinator == '>':
        parent = node.parent
        return parent is not None and matches(tree.selector, parent)
    siblings = _siblings_of(node)
    if node not in siblings:
        return False
    index = siblings.index(node)
    if combinator == '+':
        return index > 0 and matches(tree.selector, siblings[index - 1])
    if combinator == '~':
        return any(matches(tree.selector, sibling) for sibling in siblings[:index])
    return False


def _missing_required(cls: type, args: tuple, kwargs: dict) -> set[str]:
    signature = inspect.signature(cls.__init__)
    bound = set(kwargs)
    positional = [
        param for name, param in signature.parameters.items()
        if name != 'self' and param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    if len(args) <= len(positional):
        for param, _arg in zip(positional, args):
            bound.add(param.name)
    missing = set()
    for name, param in signature.parameters.items():
        if name == 'self' or param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        if name in bound or param.default is not inspect.Parameter.empty:
            continue
        missing.add(name)
    return missing


def _injected_kwargs(cls: type, args: tuple, kwargs: dict, styles: Mapping[str, object]) -> dict:
    """Style values required to construct ``cls`` and absent from the call."""
    missing = _missing_required(cls, args, kwargs)
    return {
        name: styles[name]
        for name in missing
        if name in styles and name not in kwargs
    }


class StyleManager:
    """Builds widgets from CSS-like rules and updates them as the tree changes.

    A widget keeps a reference to the manager that created it. Moving it to
    another parent, or changing its tags or id, matches the rules again and
    writes the winning properties. Properties the caller passed in are not
    overwritten. When a rule stops matching, the property returns to the value
    it had before the stylesheet set it.

    ``subject`` is the new widget's own simple selector: tags (``.menu``), an
    id (``#save``), and optionally a type (``button.negative``). Pass ``""``
    when the widget has none. Ancestor and sibling selectors belong in
    :meth:`add`, not in ``subject``.

    ::

        sm = StyleManager()
        sm.load_defaults()
        sm.add('.main-menu button', font_size=22, padding=10)
        sm.add('.negative', color='red')
        menu = sm.new(GridContainer, '.main-menu')(width=800, height=600)
        button = sm.new(Button, '.negative', menu, column=0, row=0)('Cancel', command)
        button.color, button.padding  # 'red', (10, 10)
    """

    def __init__(self):
        self._rules: list[_Rule] = []
        self._widgets: weakref.WeakSet[Widget] = weakref.WeakSet()
        self._order = 0

    def add(self, selector: str, **declarations: object) -> None:
        """Append a rule and restyle widgets already using this manager.

        ``declarations`` are widget attribute names, such as ``padding`` or
        ``font_size``. A single number for ``padding`` is still normalized by the
        widget to ``(padding, padding)``.

        Args:
            selector: CSS selector. Combinators and selector groups are allowed.
            **declarations: Widget attribute names and the values to set.

        Raises:
            ValueError: If ``selector`` is invalid or uses an unsupported feature.
        """
        trees = _parse_rules(selector)
        stored = dict(declarations)
        for tree in trees:
            self._rules.append(_Rule(tree, stored, self._order))
            self._order += 1
        self._refresh()

    def parse(self, stylesheet: str) -> None:
        """Append every rule in a CSS ``stylesheet``.

        Args:
            stylesheet: CSS source.

        Raises:
            ValueError: If a selector or declaration is outside the supported subset.
        """
        for selector, declarations in parse_stylesheet(stylesheet):
            self.add(selector, **declarations)

    def load(self, path: str | pathlib.Path) -> None:
        """Read CSS from ``path`` and append its rules.

        Args:
            path: Filesystem path of a CSS file, read as UTF-8.
        """
        self.parse(pathlib.Path(path).read_text(encoding='utf-8'))

    def load_defaults(self) -> None:
        """Append the rules from the bundled ``defaults.css``.

        Call this before application rules so later :meth:`add`, :meth:`parse`,
        and :meth:`load` calls can override the defaults.
        """
        self.parse(files('keratin').joinpath('defaults.css').read_text(encoding='utf-8'))

    def new[T, W](self,
               cls: type[W],
               subject: str = '',
               parent: 'Container[T] | None' = None,
               **location: typing.Unpack[T]) -> typing.Callable[..., W]:  # pyright: ignore[reportGeneralTypeIssues]
        """Create a ``cls`` described by ``subject`` and apply matching rules.

        The returned callable's arguments are the widget constructor arguments.
        They override stylesheet values of the same name. The widget and the
        children it already owns use this manager.

        Args:
            cls: Widget class to construct.
            subject: Simple selector for the new widget, such as ``".menu"``
                or ``"button.negative"``. ``""`` adds no tags or id.
            parent: Container that receives the widget, or ``None``.
            **location: Keywords forwarded to ``parent.add``, for example
                ``column`` and ``row`` on a grid.

        Returns:
            A callable that builds the widget and applies the matching rules.

        Raises:
            TypeError: If ``subject`` names a type ``cls`` is not.
            ValueError: If ``subject`` is not a simple selector.
        """
        element, tags, css_id = parse_subject(subject)
        if element is not None and element.lower() not in element_names(cls):
            raise TypeError(f'{cls.__name__} does not match selector element {element!r}')

        def _create(*args: object, **kwargs: object) -> W:
            styles = self.styles_for(_Subject(cls, tags, css_id, parent))
            user_keys = set(kwargs)
            kwargs.update(_injected_kwargs(cls, args, kwargs, styles))
            widget = cls(*args, **kwargs)
            self._attach(
                typing.cast('Widget', widget), tags, css_id, user_keys,
                set(kwargs) - user_keys, parent, location,
            )
            return widget

        return _create

    def styles_for(self, widget: 'Widget | _Subject') -> dict[str, object]:
        """Return the winning declaration for each property that matches ``widget``.

        Args:
            widget: Widget or subject to match.

        Returns:
            The winning value of each property, using specificity and source order.
        """
        chosen: dict[str, tuple[tuple[int, int, int], int, object]] = {}
        for rule in self._rules:
            if not matches(rule.tree, widget):
                continue
            rank = (rule.specificity, rule.order)
            for name, value in rule.declarations.items():
                previous = chosen.get(name)
                if previous is None or rank >= (previous[0], previous[1]):
                    chosen[name] = (rule.specificity, rule.order, value)
        return {name: item[2] for name, item in chosen.items()}

    def apply(self, widget: 'Widget') -> None:
        """Write :meth:`styles_for` onto ``widget``.

        Args:
            widget: Widget to restyle.
        """
        widget.apply_styles(self.styles_for(widget))

    def bind(self, widget: 'Widget') -> None:
        """Register ``widget`` so later :meth:`add` calls restyle it.

        Args:
            widget: Widget to track.
        """
        self._widgets.add(widget)

    def unbind(self, widget: 'Widget') -> None:
        """Stop restyling ``widget`` when rules change.

        Args:
            widget: Widget to stop tracking.
        """
        self._widgets.discard(widget)

    def _refresh(self) -> None:
        for widget in list(self._widgets):
            self.apply(widget)

    def _attach(self,
                widget: 'Widget',
                tags: set[str],
                css_id: str | None,
                user_keys: set[str],
                injected: set[str],
                parent: 'Container[typing.Any] | None',
                location: Mapping[str, object]) -> None:
        state = widget._style
        state.ready = False
        state.inline = user_keys
        try:
            if css_id is not None:
                widget.css_id = css_id
            if tags:
                widget.tags.replace(tags)
            for name in injected:
                widget.claim_styled(name)
            widget._set_style_manager(self, restyle=False)
            if parent is not None:
                parent.add(widget, **location)
        finally:
            state.ready = True
        widget.restyle_affected()
