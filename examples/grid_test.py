import sys

import pygame

from keratin.button import Button
from keratin.container import GridContainer

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)

grid = GridContainer(screen.width, screen.height, spacing=10, padding=10, bg_color='white')
font = pygame.font.SysFont('dejavusans', 24)
for i in range(9):
    x = i // 3
    y = i % 3
    label = Button(
        f'Label {i+1}: {x}, {y}',
        font=font,
        command=lambda e, i=i: print(f'Button {i+1} clicked'),
        growth_rate=1.0,
        shrink_rate=1.0,
        min_size=(50, 50),
        max_size=(100 + x*70 + i*30, 120+y*20+i*30)
    )
    grid.add(label, (x, y))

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
