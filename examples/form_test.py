import sys

import pygame

from keratin.button import BUTTON_HOVER, BUTTON_NORMAL, BUTTON_PRESSED, Button
from keratin.entry import Entry
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, Widget

# Click a field or press Tab to move focus. Type, then Enter to submit.
# Submit is a string button; Widget is a button whose content is another
# widget. The circle keeps its color only where bg_image is opaque.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin form')

grid = GridContainer(screen.width, screen.height, spacing=12, padding=16, bg_color='white')
font = pygame.font.SysFont('dejavusans', 24)
field = {'growth_rate': (1, 0), 'border_radius': 8, 'padding': (8, 6)}


def caption(text: str) -> Label:
    return Label(text, font, (40, 40, 40), text_align=(ALIGN_LEFT, ALIGN_CENTER))


name = Entry(font, 'Ada', on_submit=lambda text: print(f'Name submitted: {text}'), **field)
note = Entry(font, 'hello', on_submit=lambda text: print(f'Note submitted: {text}'), **field)

submit = Button(
    'Submit',
    lambda event: print(f'Submit clicked: {name.text!r} / {note.text!r}'),
    font=font,
    color='white',
    border_radius=10,
    padding=(12, 8),
    growth_rate=(1, 0),
    bg_colors={
        BUTTON_NORMAL: (36, 99, 186),
        BUTTON_HOVER: (48, 120, 214),
        BUTTON_PRESSED: (24, 74, 148),
    },
)

mark = Label('Widget', font, (24, 24, 24), text_align=(ALIGN_CENTER, ALIGN_CENTER))
widget_button = Button(
    mark,
    lambda event: print('Widget button clicked'),
    border_radius=10,
    padding=8,
    growth_rate=(1, 0),
    bg_colors={
        BUTTON_NORMAL: (255, 196, 64),
        BUTTON_HOVER: (255, 214, 110),
        BUTTON_PRESSED: (230, 160, 32),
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
    bg_color=(20, 140, 190),
    bg_image=badge_image,
    bg_mask=True,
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
