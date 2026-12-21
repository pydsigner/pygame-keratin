import sys

import pygame

from keratin.background import Background, GradientLayer, fill
from keratin.button import BUTTON_HOVER, BUTTON_NORMAL, BUTTON_PRESSED, TextButton
from keratin.pack import FILL_BOTH, FILL_X, FILL_Y, PackContainer
from keratin.widget import (
    ALIGN_BOTTOM,
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    ALIGN_TOP,
)

# Header and footer fill the width. The rail fills the open height on the right.
# The two body buttons expand and fill both ways, sharing the leftover width.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin pack')

pack = PackContainer(
    width=screen.width, height=screen.height,
    spacing=12, padding=16,
    background=Background(GradientLayer((248, 250, 252), (220, 228, 240))),
    font_family='dejavusans', font_size=24,
)



def button(text: str, color: tuple[int, int, int]) -> TextButton:
    hover = tuple(min(255, channel + 24) for channel in color)
    pressed = tuple(max(0, channel - 28) for channel in color)
    return TextButton(
        text,
        lambda event, text=text: print(f'{text} clicked'),
        color='white',
        padding=(16, 10),
        backgrounds={
            BUTTON_NORMAL: fill(color),
            BUTTON_HOVER: fill(hover),
            BUTTON_PRESSED: fill(pressed),
        },
    )


pack.add(button('Header', (36, 99, 186)), x=ALIGN_CENTER, y=ALIGN_TOP, fill=FILL_X)
pack.add(button('Footer', (36, 99, 186)), x=ALIGN_CENTER, y=ALIGN_BOTTOM, fill=FILL_X)
pack.add(button('Rail', (176, 96, 32)), x=ALIGN_RIGHT, y=ALIGN_CENTER, fill=FILL_Y)
pack.add(
    button('Expand A', (20, 140, 96)),
    x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_BOTH, expand=True,
)
pack.add(
    button('Expand B', (20, 110, 130)),
    x=ALIGN_LEFT, y=ALIGN_CENTER, fill=FILL_BOTH, expand=True,
)

clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            pack.rect = pygame.FRect(0, 0, event.x, event.y)
        else:
            pack.handle_event(event, False)

    pack.update(1/60)
    pack.draw()
    screen.fill((0, 0, 0))
    screen.blit(pack.image, pack.rect)

    pygame.display.flip()
    clock.tick(60)
