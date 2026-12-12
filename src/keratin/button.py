import typing

import pygame

from .label import Label

BUTTON_NORMAL = 0
BUTTON_HOVER = 1
BUTTON_PRESSED = 2
ButtonState = typing.Literal[0, 1, 2]


class Button(Label):
    def __init__(self,
                 text: str,
                 font: pygame.font.Font,
                 command: typing.Callable[[pygame.event.Event], None],
                 bg_colors: dict[ButtonState, pygame.typing.ColorLike] | None = None,
                 bg_images: dict[ButtonState, pygame.Surface | None] | None = None,
                 **kw):
        super().__init__(text, font, **kw)
        self.command = command
        self.event_handlers[pygame.MOUSEBUTTONDOWN] = self.on_click
        self.event_handlers[pygame.MOUSEMOTION] = self.on_mouse_move
        self.event_handlers[pygame.MOUSEBUTTONUP] = self.on_mouse_release
        self.bg_colors: dict[ButtonState, pygame.typing.ColorLike] = {
            BUTTON_NORMAL: (128, 128, 128),
            BUTTON_HOVER: (96, 96, 96),
            BUTTON_PRESSED: (64, 64, 64),
        }
        if bg_colors:
            self.bg_colors.update(bg_colors)
        self.bg_images: dict[ButtonState, pygame.Surface | None] = {
            BUTTON_NORMAL: None,
            BUTTON_HOVER: None,
            BUTTON_PRESSED: None,
        }
        if bg_images:
            self.bg_images.update(bg_images)
        self.state = BUTTON_NORMAL

    @property
    def state(self) -> ButtonState:
        return self._state
    @state.setter
    def state(self, value: ButtonState):
        self._state: ButtonState = value
        self.bg_color = self.bg_colors[value]
        self.bg_image = self.bg_images[value]

    def on_mouse_move(self, event: pygame.event.Event, received: bool) -> bool:
        if self.state != BUTTON_PRESSED:
            if self.abs_rect.collidepoint(event.pos):
                self.state = BUTTON_HOVER
            else:
                self.state = BUTTON_NORMAL
        return False

    def on_mouse_release(self, event: pygame.event.Event, received: bool) -> bool:
        if self.state == BUTTON_PRESSED:
            self.state = BUTTON_NORMAL
            self.command(event)
            return True
        return False

    def on_click(self, event: pygame.event.Event, received: bool) -> bool:
        self.on_mouse_move(event, received)
        if not received and event.button == 1 and self.abs_rect.collidepoint(event.pos):
            self.state = BUTTON_PRESSED
            return True
        return False


class RadioGroup[T: Button]:
    def __init__(self, on_select: typing.Callable[[T | None], None] | None = None):
        self.on_select = on_select
        self.buttons: set[T] = set()
        self.selected: T | None = None

    def add_button(self, button: T):
        self.buttons.add(button)

    def select_button(self, button: T | None):
        if button is self.selected:
            return
        if self.selected is not None:
            self.selected.state = BUTTON_NORMAL
        self.selected = button
        if button is not None:
            button.state = BUTTON_PRESSED
        if self.on_select:
            self.on_select(button)


class RadioButton(Button):
    def __init__(self,
                 text: str,
                 font: pygame.font.Font,
                 group: RadioGroup,
                 command: typing.Callable[[pygame.event.Event], None] | None = None,
                 **kw):
        super().__init__(text, font, self.on_click_command, **kw)
        self.group = group
        self.group.add_button(self)
        self.user_command = command

    def on_click_command(self, event: pygame.event.Event):
        self.group.select_button(self)
        if self.user_command:
            self.user_command(event)
