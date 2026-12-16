import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.button import Button, RadioButton, RadioGroup
from keratin.container import Container, GridContainer
from keratin.style import StyleManager

pygame.init()
FONT = pygame.font.Font(None, 30)
SMALL = pygame.font.Font(None, 20)


def _noop(_event):
    return None


def test_cascade_matches_the_sketch():
    manager = StyleManager()
    manager.add('.main-menu button', font=FONT, padding=10)
    manager.add('.negative', color='red')
    container = manager.new(GridContainer, '.main-menu', 800, 600)
    button = manager.new_child(
        Button, '.negative', container, 'Cancel', _noop, column=0, row=0,
    )
    assert button.color == 'red'
    assert button.content.color == 'red'
    assert button.padding == (10, 10)
    assert button.font is FONT
    assert 'main-menu' in container.tags
    assert 'negative' in button.tags


def test_specificity_source_order_and_caller_kwargs():
    manager = StyleManager()
    manager.add('button', padding=2, color='white')
    manager.add('.negative', padding=4)
    manager.add('.main-menu button', padding=10, font=FONT)
    container = manager.new(GridContainer, '.main-menu', 200, 100)
    styled = manager.new_child(Button, '.negative', container, 'No', _noop, column=0, row=0)
    # (0, 1, 1) from ".main-menu button" beats (0, 1, 0) from ".negative".
    assert styled.padding == (10, 10)
    explicit = manager.new_child(
        Button, '.negative', container, 'Keep', _noop, padding=3, column=0, row=1,
    )
    assert explicit.padding == (3, 3)
    manager.add('.negative', padding=8)
    assert styled.padding == (10, 10)
    assert explicit.padding == (3, 3)


def test_parent_and_tag_changes_reapply_rules():
    manager = StyleManager()
    manager.add('.main-menu button', padding=10, font=FONT)
    manager.add('.negative', color='red')
    manager.add('.positive', color='blue')
    menu = manager.new(GridContainer, '.main-menu', 200, 100)
    other = manager.new(GridContainer, '.other', 200, 100)
    button = manager.new_child(Button, '.negative', menu, 'No', _noop, column=0, row=0)
    assert button.padding == (10, 10)
    menu.remove(button)
    other.add(button, column=0, row=0)
    assert button.padding == (0, 0)
    assert button.color == 'red'
    assert button.font is FONT
    button.tags.remove('negative')
    button.tags.add('positive')
    assert button.color == 'blue'
    button.tags.clear()
    assert button.color == (255, 255, 255)
    adopted = Button('Later', _noop, font=SMALL)
    menu.add(adopted, column=1, row=0)
    assert adopted.style_manager is manager
    assert adopted.padding == (10, 10)
    assert adopted.content.style_manager is manager


def test_child_descendant_and_sibling_combinators():
    manager = StyleManager()
    manager.add('.menu > button', padding=7, font=FONT)
    manager.add('.menu label', color='purple')
    manager.add('.first + button', bg_color='green')
    menu = manager.new(Container, '.menu', 300, 200)
    direct = manager.new_child(Button, '.first', menu, 'Top', _noop)
    second = manager.new_child(Button, '', menu, 'Next', _noop)
    nested = manager.new(Container, '', 100, 80)
    menu.add(nested)
    buried = manager.new_child(Button, '', nested, 'Deep', _noop, font=SMALL)
    assert direct.padding == (7, 7)
    assert buried.padding == (0, 0)
    assert buried.color == 'purple'
    assert direct.content.color == 'purple'
    assert second.bg_color == 'green'
    assert direct.bg_color != 'green'


def test_type_names_ids_and_not():
    manager = StyleManager()
    manager.add('grid-container', padding=6)
    manager.add('button:not(.negative)', color='black', font=SMALL)
    manager.add('#save', padding=5, font=FONT)
    grid = manager.new(GridContainer, '', 120, 80)
    assert grid.padding == (6, 6)
    group = RadioGroup()
    radio = manager.new(RadioButton, '.negative', 'A', group, font=FONT)
    plain = manager.new(Button, '#save', 'Save', _noop)
    assert radio.padding == (0, 0)
    assert radio.color == (255, 255, 255)
    assert plain.css_id == 'save'
    assert plain.padding == (5, 5)
    assert plain.color == 'black'
    plain.css_id = 'other'
    assert plain.padding == (0, 0)


def test_rejected_selectors_and_properties():
    manager = StyleManager()
    try:
        manager.add('button:hover', padding=1)
    except ValueError:
        pass
    else:
        raise AssertionError('expected :hover to be rejected')
    try:
        manager.new(GridContainer, '.menu button', 10, 10)
    except ValueError:
        pass
    else:
        raise AssertionError('expected a combinator subject to be rejected')
    menu = manager.new(GridContainer, '.menu', 40, 40)
    try:
        manager.new_child(Button, '.negative', menu, 'X', _noop, column=0, row=0)
    except TypeError:
        pass
    else:
        raise AssertionError('expected a missing font to be reported')
    manager.add('.negative', colour='red', font=FONT)
    try:
        manager.new_child(Button, '.negative', menu, 'X', _noop, column=0, row=0)
    except AttributeError:
        pass
    else:
        raise AssertionError('expected an unknown style property to be reported')
