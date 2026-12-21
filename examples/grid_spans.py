import sys

import pygame

from keratin.background import fill
from keratin.button import TextButton
from keratin.grid import GridContainer

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)

# Banner covers the whole top row. Tall covers two rows. Wide covers the
# two cells under North and East. Resize the window to see the spans grow.
grid = GridContainer(
    width=screen.width, height=screen.height,
    spacing=10, padding=10,
    background=fill('white'),
    font_family='dejavusans', font_size=24,
)



def button(text: str, max_size: tuple[int, int]) -> TextButton:
    return TextButton(
        text,
        lambda event, text=text: print(f'{text} clicked'),
        growth_rate=1.0,
        shrink_rate=1.0,
        min_size=(50, 50),
        max_size=max_size,
    )


grid.add(button('Banner', (900, 80)), column=0, row=0, columnspan=3)
grid.add(button('Tall', (180, 400)), column=0, row=1, rowspan=2)
grid.add(button('North', (280, 160)), column=1, row=1)
grid.add(button('East', (280, 160)), column=2, row=1)
grid.add(button('Wide', (700, 140)), column=1, row=2, columnspan=2)

clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            print(event)
            grid.rect = pygame.FRect(0, 0, event.x, event.y)
        else:
            grid.handle_event(event, False)

    grid.update(1/60)
    grid.draw()
    screen.fill((0, 0, 0))
    screen.blit(grid.image, grid.rect)

    pygame.display.flip()
    clock.tick(60)
