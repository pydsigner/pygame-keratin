import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.background import fill
from keratin.button import (
    BUTTON_HOVER,
    BUTTON_NORMAL,
    BUTTON_PRESSED,
    Button,
    RadioButton,
    RadioGroup,
    TextButton,
)
from keratin.container import Container
from keratin.grid import GridContainer
from keratin.style import StyleManager
from keratin.widget import Widget

pygame.init()


def _noop(_event):
    return None


def _label(button: Button):
    return next(iter(button.children))


def test_cascade_matches_the_sketch():
    manager = StyleManager()
    manager.add('.main-menu button', font_size=22, padding=10)
    manager.add('.negative', color='red')
    container = manager.new(GridContainer, '.main-menu')(width=800, height=600)
    button = manager.new(TextButton, '.negative', container, column=0, row=0)('Cancel', _noop)
    assert button.color == 'red'
    assert _label(button).color == 'red'
    assert button.padding == (10, 10)
    assert button.font_size == 22
    assert _label(button).font_size == 22
    assert 'main-menu' in container.tags
    assert 'negative' in button.tags


def test_specificity_source_order_and_caller_kwargs():
    manager = StyleManager()
    manager.add('button', padding=2, color='white')
    manager.add('.negative', padding=4)
    manager.add('.main-menu button', padding=10, font_size=22)
    container = manager.new(GridContainer, '.main-menu')(width=200, height=100)
    styled = manager.new(TextButton, '.negative', container, column=0, row=0)('No', _noop)
    # (0, 1, 1) from ".main-menu button" beats (0, 1, 0) from ".negative".
    assert styled.padding == (10, 10)
    explicit = manager.new(
        TextButton, '.negative', container, column=0, row=1,
    )('Keep', _noop, padding=3)
    assert explicit.padding == (3, 3)
    manager.add('.negative', padding=8)
    assert styled.padding == (10, 10)
    assert explicit.padding == (3, 3)


def test_parent_and_tag_changes_reapply_rules():
    manager = StyleManager()
    manager.add('.main-menu button', padding=10, font_size=22)
    manager.add('.negative', color='red')
    manager.add('.positive', color='blue')
    menu = manager.new(GridContainer, '.main-menu')(width=200, height=100)
    other = manager.new(GridContainer, '.other')(width=200, height=100)
    button = manager.new(TextButton, '.negative', menu, column=0, row=0)('No', _noop)
    assert button.padding == (10, 10)
    menu.remove(button)
    other.add(button, column=0, row=0)
    assert button.padding == (0, 0)
    assert button.color == 'red'
    assert button.font_size == 16
    button.tags.remove('negative')
    button.tags.add('positive')
    assert button.color == 'blue'
    button.tags.clear()
    assert button.color == (255, 255, 255)
    adopted = TextButton('Later', _noop)
    menu.add(adopted, column=1, row=0)
    assert adopted.style_manager is manager
    assert adopted.padding == (10, 10)
    assert _label(adopted).style_manager is manager
    assert adopted.font_size == 22


def test_child_descendant_and_sibling_combinators():
    manager = StyleManager()
    manager.add('.menu > button', padding=7, font_size=22)
    manager.add('.menu label', color='purple')
    manager.add('.first + button', background=fill('green'))
    menu = manager.new(Container, '.menu')(width=300, height=200)
    direct = manager.new(TextButton, '.first', menu)('Top', _noop)
    second = manager.new(TextButton, '', menu)('Next', _noop)
    nested = manager.new(Container, '')(width=100, height=80)
    menu.add(nested)
    buried = manager.new(TextButton, '', nested)('Deep', _noop)
    assert direct.padding == (7, 7)
    assert buried.padding == (0, 0)
    assert buried.color == 'purple'
    assert _label(direct).color == 'purple'
    assert second.background == fill('green')
    assert direct.background != fill('green')


def test_type_names_ids_and_not():
    manager = StyleManager()
    manager.add('grid-container', padding=6)
    manager.add('button:not(.negative)', color='black', font_size=18)
    manager.add('#save', padding=5, font_size=22)
    grid = manager.new(GridContainer, '')(width=120, height=80)
    assert grid.padding == (6, 6)
    group = RadioGroup()
    radio = manager.new(RadioButton, '.negative')('A', group)
    plain = manager.new(TextButton, '#save')('Save', _noop)
    assert radio.padding == (0, 0)
    assert radio.color == (255, 255, 255)
    assert plain.css_id == 'save'
    assert plain.padding == (5, 5)
    assert plain.color == 'black'
    assert plain.font_size == 22
    plain.css_id = 'other'
    assert plain.padding == (0, 0)
    assert plain.font_size == 18


def test_rejected_selectors_and_properties():
    manager = StyleManager()
    try:
        manager.add('button:focus', padding=1)
    except ValueError:
        pass
    else:
        raise AssertionError('expected :focus to be rejected')
    try:
        manager.new(GridContainer, '.menu button')(width=10, height=10)
    except ValueError:
        pass
    else:
        raise AssertionError('expected a combinator subject to be rejected')
    menu = manager.new(GridContainer, '.menu')(width=40, height=40)
    made = manager.new(TextButton, '.negative', menu, column=0, row=0)('X', _noop)
    assert made.text == 'X'
    try:
        manager.add('.negative', colour='red')
    except AttributeError:
        pass
    else:
        raise AssertionError('expected an unknown style property to be reported')


def test_hover_and_pressed_rules_replace_the_state_dict():
    manager = StyleManager()
    manager.add('button', background=fill('white'), padding=4)
    manager.add('button:hover', background=fill('blue'))
    manager.add('button:pressed', background=fill('red'))
    manager.add('button:hover label', color='blue')
    button = manager.new(TextButton, '')('Go', _noop)
    assert button.background == fill('white')
    assert button.padding == (4, 4)
    assert _label(button).color != 'blue'
    button.state = BUTTON_HOVER
    assert button.background == fill('blue')
    assert button.padding == (4, 4)
    assert _label(button).color == 'blue'
    button.state = BUTTON_PRESSED
    assert button.background == fill('red')
    assert _label(button).color != 'blue'
    button.state = BUTTON_NORMAL
    assert button.background == fill('white')
    assert _label(button).color != 'blue'


def test_root_font_family_reaches_a_button_label():
    root = Container(width=200, height=80, font_family='freesans', font_size=19)
    button = TextButton('OK', _noop)
    root.add(button)
    assert button.font_family == 'freesans'
    assert _label(button).font_family == 'freesans'
    assert _label(button).font_size == 19
    root.font_size = 30
    assert button.font_size == 30
    assert _label(button).font_size == 30
    button.font_size = 14
    root.font_size = 30
    assert button.font_size == 14
    assert _label(button).font_size == 14


def test_button_container_hover_uses_a_pseudo_class():
    manager = StyleManager()
    manager.add('button:hover', background=fill('blue'))
    badge = Widget(rect=pygame.FRect(0, 0, 24, 16))
    button = manager.new(Button)(badge, _noop)
    assert button.background != fill('blue')
    button.state = BUTTON_HOVER
    assert button.background == fill('blue')
