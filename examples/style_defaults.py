import sys

import pygame

from keratin.background import fill
from keratin.button import Button, RadioButton, RadioGroup, TextButton
from keratin.combo import ComboBox
from keratin.entry import Entry
from keratin.grid import GridContainer
from keratin.label import Label
from keratin.menu import DropDownMenu
from keratin.pack import PackContainer
from keratin.popup import Popup
from keratin.scroll import ScrollContainer
from keratin.slider import Slider
from keratin.style import StyleManager
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, ALIGN_TOP, Widget

# Uses only StyleManager.load_defaults(). The page fill is here so the
# default label color is readable; containers themselves stay unfilled.
# Tab moves focus. Radios stay pressed while selected. Drag the sliders,
# type in the fields, open the size menu or the flavor combo, show the details
# popup, and scroll the list, including a wide row.

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
pygame.display.set_caption('keratin defaults')

PAGE = (236, 240, 244)

sm = StyleManager()
sm.load_defaults()

root = sm.new(GridContainer)(
    width=screen.width, height=screen.height,
    spacing=12, padding=16,
    background=fill(PAGE),
    h_align=ALIGN_LEFT, v_align=ALIGN_TOP,
    min_size=(screen.width, screen.height),
)

form = sm.new(GridContainer, parent=root, column=0, row=1)(
    spacing=8,
    h_align=ALIGN_LEFT, v_align=ALIGN_CENTER,
    growth_rate=(1, 1), shrink_rate=(1, 1),
    min_size=(320, 280),
)

sm.new(Label, '.title', parent=root, column=0, row=0, columnspan=2)(
    'Default styles',
    text_align=(ALIGN_LEFT, ALIGN_CENTER),
)
sm.new(Label, parent=form, column=0, row=0)('Name', text_align=(ALIGN_LEFT, ALIGN_CENTER))
name = sm.new(Entry, parent=form, column=1, row=0)(
    'Ada',
    on_submit=lambda text: print(f'Name submitted: {text}'),
    growth_rate=(1, 0), shrink_rate=(1, 0),
)
sm.new(Label, parent=form, column=0, row=1)('Note', text_align=(ALIGN_LEFT, ALIGN_CENTER))
note = sm.new(Entry, parent=form, column=1, row=1)(
    'hello',
    on_submit=lambda text: print(f'Note submitted: {text}'),
    growth_rate=(1, 0), shrink_rate=(1, 0),
)

actions = sm.new(PackContainer, parent=form, column=0, row=2, columnspan=2)(
    spacing=8, width=300, height=40, growth_rate=(1, 0),
)
save = sm.new(TextButton)('Save', lambda event: print(f'Save: {name.text!r} / {note.text!r}'))
cancel = sm.new(TextButton)('Cancel', lambda event: print('Cancel clicked'))
mark = Widget(
    rect=pygame.FRect(0, 0, 28, 28),
    min_size=(28, 28),
    max_size=(28, 28),
    background=fill((36, 99, 186), radius=6),
)
badge = sm.new(Button)(mark, lambda event: print('Badge clicked'))
actions.add(save, x=ALIGN_LEFT, y=ALIGN_CENTER)
actions.add(cancel, x=ALIGN_LEFT, y=ALIGN_CENTER)
actions.add(badge, x=ALIGN_LEFT, y=ALIGN_CENTER)

radios = sm.new(PackContainer, parent=form, column=0, row=3, columnspan=2)(
    spacing=8, width=300, height=40,
)
group = RadioGroup(lambda button: print(f'Level: {None if button is None else button.text}'))
low = sm.new(RadioButton)('Low', group)
medium = sm.new(RadioButton)('Medium', group)
high = sm.new(RadioButton)('High', group)
radios.add(low, x=ALIGN_LEFT, y=ALIGN_CENTER)
radios.add(medium, x=ALIGN_LEFT, y=ALIGN_CENTER)
radios.add(high, x=ALIGN_LEFT, y=ALIGN_CENTER)
group.select_button(medium)

readout = sm.new(Label, parent=form, column=2, row=4)('40', text_align=(ALIGN_LEFT, ALIGN_CENTER))


def show_level(value: float) -> None:
    readout.text = str(int(value))


sm.new(Label, parent=form, column=0, row=4)('Volume', text_align=(ALIGN_LEFT, ALIGN_CENTER))
sm.new(Slider, parent=form, column=1, row=4)(
    40, 0, 100, step=1, on_change=show_level,
    growth_rate=(1, 0), shrink_rate=(1, 0),
)
sm.new(Slider, parent=form, column=2, row=5)(0.35, 0, 1, vertical=True)

sm.new(Label, parent=form, column=0, row=6)('Size', text_align=(ALIGN_LEFT, ALIGN_CENTER))
sm.new(DropDownMenu, parent=form, column=1, row=6)(
    ['Small', 'Medium', 'Large'],
    index=1,
    on_select=lambda index: print(f"Size: {['Small', 'Medium', 'Large'][index]}"),
    growth_rate=(1, 0),
    shrink_rate=(1, 0),
)

sm.new(Label, parent=form, column=0, row=7)('Flavor', text_align=(ALIGN_LEFT, ALIGN_CENTER))
sm.new(ComboBox, parent=form, column=1, row=7)(
    ['Vanilla', 'Chocolate', 'Mint'],
    on_change=lambda text: print(f'Flavor: {text}'),
    growth_rate=(1, 0),
    shrink_rate=(1, 0),
)

details = sm.new(Popup)(Label('Served cold.'))
details_button = sm.new(TextButton, parent=form, column=1, row=8)(
    'Details',
    lambda event: details.close() if details.open else details.show(details_button),
)
details_button.hold_popup(details)

sm.new(Label, parent=form, column=0, row=5, columnspan=2)(
    'Tab moves focus. The list scrolls.\n'
    'A selected radio stays pressed.',
    text_align=(ALIGN_LEFT, ALIGN_TOP),
)

scroller = sm.new(ScrollContainer, parent=root, column=1, row=1)(
    width=280, height=420, spacing=8, padding=8,
    growth_rate=(1, 1), shrink_rate=(1, 1),
    min_size=(200, 200),
)
for index in range(18):
    wide = index % 6 == 0
    sm.new(TextButton, parent=scroller)(
        f'Row {index + 1}' + ('  — wider than the list' if wide else ''),
        lambda event, number=index: print(f'Row {number + 1} clicked'),
        min_width=320 if wide else 160,
    )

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
    screen.fill(PAGE)
    screen.blit(root.image, root.rect)

    pygame.display.flip()
    clock.tick(60)
