import sys

import pygame

from keratin.background import Background, ColorLayer, ImageLayer, fill
from keratin.button import (
    BUTTON_HOVER,
    BUTTON_NORMAL,
    BUTTON_PRESSED,
    Button,
    TextButton,
)
from keratin.combo import ComboBox
from keratin.entry import Entry
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.menu import DropDownMenu
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, Widget

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin form')

grid = GridContainer(
    width=screen.width, height=screen.height,
    spacing=12, padding=16,
    background=fill('white'),
    font_family='dejavusans', font_size=24,
)
field = {
    'growth_rate': (1, 0),
    'padding': (8, 6),
    'background': fill((32, 32, 32), radius=8),
}


def caption(text: str) -> Label:
    return Label(text, (40, 40, 40), text_align=(ALIGN_LEFT, ALIGN_CENTER))


name = Entry('Ada', on_submit=lambda text: print(f'Name submitted: {text}'), **field)
note = Entry('hello', on_submit=lambda text: print(f'Note submitted: {text}'), **field)

submit = TextButton(
    'Submit',
    lambda event: print(f'Submit clicked: {name.text!r} / {note.text!r}'),
    color='white',
    padding=(12, 8),
    growth_rate=(1, 0),
    backgrounds={
        BUTTON_NORMAL: fill((36, 99, 186), radius=10),
        BUTTON_HOVER: fill((48, 120, 214), radius=10),
        BUTTON_PRESSED: fill((24, 74, 148), radius=10),
    },
)

mark = Label('Widget', (24, 24, 24), text_align=(ALIGN_CENTER, ALIGN_CENTER))
widget_button = Button(
    mark,
    lambda event: print('Widget button clicked'),
    padding=8,
    growth_rate=(1, 0),
    backgrounds={
        BUTTON_NORMAL: fill((255, 196, 64), radius=10),
        BUTTON_HOVER: fill((255, 214, 110), radius=10),
        BUTTON_PRESSED: fill((230, 160, 32), radius=10),
    },
)

badge_size = 72
badge_image = pygame.Surface((badge_size, badge_size), pygame.SRCALPHA)
pygame.draw.circle(
    badge_image,
    (255, 255, 255, 80),
    (badge_size // 2, badge_size // 2),
    badge_size // 2 - 1,
)
badge = Widget(
    rect=pygame.FRect(0, 0, badge_size, badge_size),
    background=Background(
        ColorLayer((20, 140, 190)),
        ImageLayer(badge_image, mask=True),
    ),
    min_size=(badge_size, badge_size),
    max_size=(badge_size, badge_size),
)

grid.add(caption('Name'), column=0, row=0)
grid.add(name, column=1, row=0)
grid.add(caption('Note'), column=0, row=1)
grid.add(note, column=1, row=1)
grid.add(submit, column=0, row=2)
grid.add(widget_button, column=1, row=2)
grid.add(caption('Mask'), column=0, row=3)
grid.add(badge, column=1, row=3)
grid.add(caption('Size'), column=0, row=4)
grid.add(DropDownMenu(
    ['Small', 'Medium', 'Large'],
    index=1,
    on_select=lambda index: print(f'Size index {index}'),
    color=(24, 24, 24),
    growth_rate=(1, 0),
), column=1, row=4)
grid.add(caption('Flavor'), column=0, row=5)
grid.add(ComboBox(
    ['Vanilla', 'Chocolate', 'Mint'],
    on_change=lambda text: print(f'Flavor: {text}'),
    color=(24, 24, 24),
    growth_rate=(1, 0),
), column=1, row=5)

clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            grid.rect = pygame.FRect(0, 0, event.x, event.y)
        else:
            grid.handle_event(event, False)

    grid.update(1/60)
    grid.draw()
    screen.fill((0, 0, 0))
    screen.blit(grid.image, grid.rect)

    pygame.display.flip()
    clock.tick(60)
