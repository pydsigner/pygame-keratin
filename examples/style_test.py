import sys

import pygame

from keratin.button import BUTTON_HOVER, BUTTON_NORMAL, BUTTON_PRESSED, Button
from keratin.entry import Entry
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.style import StyleManager
from keratin.widget import ALIGN_LEFT, ALIGN_TOP

# Toggle tag swaps Sample between .negative and .positive (text color).
# Move reparents Sample. Menu buttons are padded and rounded; tray buttons
# are square and tighter, because those rules depend on the parent tag.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin styles')

font = pygame.font.SysFont('dejavusans', 22)
title_font = pygame.font.SysFont('dejavusans', 28)
button_colors = {
    BUTTON_NORMAL: (255, 255, 255),
    BUTTON_HOVER: (226, 232, 242),
    BUTTON_PRESSED: (196, 208, 224),
}

sm = StyleManager()
sm.add('label', font=font, color=(40, 40, 40))
sm.add('.title', font=title_font, color=(20, 24, 32))
sm.add('.panel', padding=16, border_radius=12)
sm.add('.main-menu', bg_color=(226, 232, 242))
sm.add('.tray', bg_color=(244, 236, 226))
# Direct labels only, so a button's own text is not treated as a caption.
sm.add('.main-menu > label', color=(70, 84, 120))
sm.add('.tray > label', color=(120, 84, 48))
sm.add(
    'button',
    font=font,
    color=(32, 36, 44),
    padding=8,
    border_radius=6,
    bg_color=button_colors[BUTTON_NORMAL],
    bg_colors=button_colors,
)
sm.add('.main-menu button', padding=12, border_radius=10, min_width=220)
sm.add('.tray button', padding=4, border_radius=0, min_width=140)
sm.add('.negative', color=(176, 32, 48))
sm.add('.positive', color=(16, 120, 72))
sm.add('#save', color=(20, 72, 160))
# Button text is a child label, so tag colors have to match that label too.
sm.add('button label', color=(32, 36, 44))
sm.add('.negative label', color=(176, 32, 48))
sm.add('.positive label', color=(16, 120, 72))
sm.add('#save label', color=(20, 72, 160))
sm.add('entry', font=font, color=(24, 28, 36), padding=(8, 6), border_radius=8, bg_color=(255, 255, 255))

root = sm.new(GridContainer)(
    screen.width, screen.height,
    spacing=12, padding=16, bg_color='white',
    h_align=ALIGN_LEFT, v_align=ALIGN_TOP,
    min_size=(screen.width, screen.height),
)
panel_kw = {'spacing': 8, 'h_align': ALIGN_LEFT, 'v_align': ALIGN_TOP, 'growth_rate': 1, 'shrink_rate': 1, 'min_size': (240, 220)}
menu = sm.new(GridContainer, '.panel.main-menu', root, column=0, row=1)(360, 360, **panel_kw)
tray = sm.new(GridContainer, '.panel.tray', root, column=1, row=1)(360, 360, **panel_kw)

sm.new(Label, '.title', parent=root, column=0, row=0)('StyleManager')
sm.new(Label, parent=root, column=1, row=0)('Tags follow the widget. Parent rules do not.')
sm.new(Label, parent=menu, column=0, row=0)('Name')
sm.new(Entry, parent=menu, column=0, row=1)(
    text='Ada',
    on_submit=lambda text: print(f'Name submitted: {text}'),
)
sm.new(Button, '.positive', menu, column=0, row=2)('Keep', lambda event: print('Keep clicked'))
sample = sm.new(Button, '.negative', menu, column=0, row=3)('Sample', lambda event: print('Sample clicked'))
sm.new(Button, '#save', menu, column=0, row=4)('Save', lambda event: print('Save clicked'))
sm.new(Label, parent=tray, column=0, row=0)('Tray')


def toggle_tag(_event):
    """Swap Sample between the .negative and .positive tags."""
    if 'negative' in sample.tags:
        sample.tags.remove('negative')
        sample.tags.add('positive')
        tone = 'positive'
    else:
        sample.tags.discard('positive')
        sample.tags.add('negative')
        tone = 'negative'
    print(f'Sample tag .{tone}, color {sample.color}')


def move_sample(_event):
    """Reparent Sample so ancestor selectors match the other panel."""
    if sample.parent is menu:
        menu.remove(sample)
        tray.add(sample, column=0, row=1)
        place = 'tray'
    else:
        tray.remove(sample)
        menu.add(sample, column=0, row=3)
        place = 'menu'
    print(f'Sample in {place}, padding {sample.padding}, radius {sample.border_radius}')


sm.new(Button, parent=root, column=0, row=2)('Toggle tag', toggle_tag)
sm.new(Button, parent=root, column=1, row=2)('Move sample', move_sample)

clock = pygame.time.Clock()

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.WINDOWRESIZED:
            root.min_size = (event.x, event.y)
            root.rect = pygame.FRect(0, 0, event.x, event.y)
        else:
            root.handle_event(event, False)

    root.update(1/60)
    root.draw()
    screen.fill((0, 0, 0))
    screen.blit(root.image, root.rect)

    pygame.display.flip()
    clock.tick(60)
