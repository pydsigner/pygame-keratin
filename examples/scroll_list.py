import sys

import pygame

from keratin.background import fill
from keratin.button import TextButton
from keratin.label import Label
from keratin.scroll import ScrollContainer
from keratin.slider import Slider
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT

# Drag the sliders, or scroll the list with the wheel and the bars.
# Shift plus the wheel scrolls sideways when a row is wider than the view.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin scroll')
readout = Label('40', (30, 30, 30), text_align=(ALIGN_LEFT, ALIGN_CENTER), font_size=22)


def show_level(value: float) -> None:
    readout.text = str(int(value))


level = Slider(40, 0, 100, step=1, on_change=show_level)
level.rect = pygame.FRect(24, 56, 220, 28)

tone = Slider(0.25, 0, 1, vertical=True)
tone.rect = pygame.FRect(24, 110, 28, 220)

scroller = ScrollContainer(
    width=500, height=520, spacing=8, padding=10, background=fill((255, 255, 255)), bar_size=14,
    font_family='dejavusans', font_size=22,
)
scroller.rect = pygame.FRect(276, 40, 500, 520)
for index in range(24):
    wide = index % 8 == 0
    scroller.add(TextButton(
        f'Row {index + 1}' + ('  — wider than the viewport' if wide else ''),
        (lambda event, number=index: print(f'Row {number + 1} clicked')),
        color=(32, 36, 44),
        padding=(10, 6),
        min_width=560 if wide else 200,
    ))


def place():
    """Keep the controls in the margins when the window changes size."""
    scroller.rect = pygame.FRect(276, 40, max(200, screen.width - 300), max(160, screen.height - 80))


clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            place()
        else:
            level.handle_event(event, False)
            tone.handle_event(event, False)
            scroller.handle_event(event, False)

    level.update(1/60)
    tone.update(1/60)
    readout.update(1/60)
    scroller.update(1/60)
    level.draw()
    tone.draw()
    readout.draw()
    scroller.draw()

    screen.fill((232, 234, 238))
    screen.blit(level.image, level.rect)
    screen.blit(tone.image, tone.rect)
    screen.blit(readout.image, (24, 16))
    screen.blit(scroller.image, scroller.rect)
    pygame.display.flip()
    clock.tick(60)
