import sys

import pygame

from keratin.background import Background, GradientLayer, RadialGradientLayer, RectGradientLayer, fill
from keratin.button import Button, ButtonContainer
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.style import StyleManager
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, Widget

# Three swatches: linear, radial, and rounded-rectangle gradients.
# The line under them is bold italic because its grid sets the font.
# The title adds an outline on top of the root family.
# Save and the badge use :hover and :pressed; the badge's content is not a label.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin gallery')

RED = (176, 48, 48)
GOLD = (232, 184, 72)
NAVY = (28, 54, 92)
INK = (28, 36, 48)

grid = GridContainer(
    screen.width, screen.height,
    spacing=12, padding=20,
    h_align=ALIGN_CENTER, v_align=ALIGN_CENTER,
    background=fill((236, 240, 244)),
    font_family='dejavusans', font_size=18,
)


def lighten(color: pygame.ColorLike, amount: float) -> pygame.Color:
    """Return a lighter version of the color."""
    color = pygame.Color(color)
    return pygame.Color(
        min(255, int(color[0] + (255 - color[0]) * amount)),
        min(255, int(color[1] + (255 - color[1]) * amount)),
        min(255, int(color[2] + (255 - color[2]) * amount)),
    )

def darken(color: pygame.ColorLike, amount: float) -> pygame.Color:
    """Return a darker version of the color."""
    color = pygame.Color(color)
    return pygame.Color(
        max(0, int(color[0] * (1 - amount))),
        max(0, int(color[1] * (1 - amount))),
        max(0, int(color[2] * (1 - amount))),
    )


def swatch(layer, radius: int = 18) -> Widget:
    return Widget(
        rect=pygame.FRect(0, 0, 200, 120),
        min_size=(140, 88),
        max_size=(360, 200),
        growth_rate=1,
        shrink_rate=1,
        background=Background(layer, radius=radius),
    )


def caption(text: str) -> Label:
    return Label(text, INK, text_align=(ALIGN_CENTER, ALIGN_CENTER))


title = Label(
    'Gallery',
    INK,
    text_align=(ALIGN_LEFT, ALIGN_CENTER),
    font_size=34,
    font_weight=700,
    outline_width=2,
    outline_color=(255, 255, 255),
)
linear = swatch(GradientLayer((255, 244, 230), NAVY))
radial = swatch(RadialGradientLayer(GOLD, RED))
rounded = swatch(RectGradientLayer((255, 255, 255), NAVY, radius=28), radius=18)

note = GridContainer(
    420, 72,
    padding=12,
    background=fill((255, 255, 255), radius=12),
    font_weight=700,
    font_italic=True,
    font_size=22,
    growth_rate=(1, 0),
    shrink_rate=(1, 0),
    min_size=(240, 64),
)
note.add(Label('Inherited bold italic.', INK, text_align=(ALIGN_LEFT, ALIGN_CENTER)), column=0, row=0)

sm = StyleManager()
face = fill((36, 99, 186), radius=12)
sm.add('button, button-container', padding=(16, 10), background=face)
sm.add('button', color=(255, 255, 255))
sm.add('button:hover, button-container:hover', background=fill((58, 126, 214), radius=12))
sm.add('button:pressed, button-container:pressed', background=fill((22, 72, 148), radius=12))
sm.add('button label', color=(255, 255, 255))
sm.add('button.fancy', background=Background(RectGradientLayer(NAVY, INK), radius=16))
sm.add('button.fancy:hover', background=Background(RectGradientLayer(lighten(NAVY, 0.1), lighten(INK, 0.1)), radius=16))
sm.add('button.fancy:pressed', background=Background(RectGradientLayer(darken(NAVY, 0.15), INK), radius=16))

save = sm.new(Button)('Save', lambda event: print('Save clicked'))
badge = Widget(
    rect=pygame.FRect(0, 0, 64, 64),
    min_size=(64, 64),
    max_size=(64, 64),
    background=Background(RadialGradientLayer((255, 228, 160), RED), radius=32),
)
custom = sm.new(ButtonContainer)(badge, lambda event: print('Badge clicked'))
fancy = sm.new(Button, '.fancy')('Fancy', lambda event: print('Fancy clicked'))

grid.add(title, column=0, row=0, columnspan=3)
grid.add(linear, column=0, row=1)
grid.add(radial, column=1, row=1)
grid.add(rounded, column=2, row=1)
grid.add(caption('Linear'), column=0, row=2)
grid.add(caption('Radial'), column=1, row=2)
grid.add(caption('Rounded rect'), column=2, row=2)
grid.add(note, column=0, row=3, columnspan=2)
grid.add(save, column=0, row=4)
grid.add(custom, column=1, row=4)
grid.add(fancy, column=2, row=4)

clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            grid.min_size = (event.x, event.y)
            grid.rect = pygame.FRect(0, 0, event.x, event.y)
        else:
            grid.handle_event(event, False)

    grid.update(1/60)
    grid.draw()
    screen.fill((0, 0, 0))
    screen.blit(grid.image, grid.rect)

    pygame.display.flip()
    clock.tick(60)
