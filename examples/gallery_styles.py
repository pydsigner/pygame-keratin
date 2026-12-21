import pathlib
import sys

import pygame

from keratin.background import Background, RadialGradientLayer, fill
from keratin.button import Button, TextButton
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.style import StyleManager
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, Widget

# Three swatches take their gradients and panel size from gallery_styles.css.
# The line under them is bold italic because its grid sets the font.
# The title adds an outline on top of the root family.
# Save and the badge use :hover and :pressed; the badge's content is not a label.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin gallery')

RED = (176, 48, 48)
INK = (28, 36, 48)

grid = GridContainer(
    width=screen.width, height=screen.height,
    spacing=12, padding=20,
    h_align=ALIGN_CENTER, v_align=ALIGN_CENTER,
    background=fill((236, 240, 244)),
    font_family='dejavusans', font_size=18,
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
note = GridContainer(
    width=420, height=72,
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
sm.load(pathlib.Path(__file__).with_name('gallery_styles.css'))

linear = sm.new(Widget, '.panel.linear')()
radial = sm.new(Widget, '.panel.radial')()
rounded = sm.new(Widget, '.panel.rounded')()
save = sm.new(TextButton)('Save', lambda event: print('Save clicked'))
badge = Widget(
    rect=pygame.FRect(0, 0, 64, 64),
    min_size=(64, 64),
    max_size=(64, 64),
    background=Background(RadialGradientLayer((255, 228, 160), RED), radius=32),
)
custom = sm.new(Button)(badge, lambda event: print('Badge clicked'))
fancy = sm.new(TextButton, '.fancy')('Fancy', lambda event: print('Fancy clicked'))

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
