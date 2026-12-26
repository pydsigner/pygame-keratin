import os

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame

from keratin.button import TextButton
from keratin.font import pygame_font, render_text, widget_font
from keratin.label import Label
from keratin.pack import PackContainer
from keratin.widget import ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT, ALIGN_TOP

pygame.init()
pygame.display.set_mode((200, 200))


def _ink_spans(surface: pygame.Surface) -> list[tuple[int, int]]:
    alpha = pygame.surfarray.pixels_alpha(surface)
    occupied = alpha.any(axis=0)
    spans: list[tuple[int, int]] = []
    start = None
    for y, filled in enumerate(occupied):
        if filled and start is None:
            start = y
        elif not filled and start is not None:
            columns = alpha[:, start:y].any(axis=1).nonzero()[0]
            spans.append((int(columns[0]), int(columns[-1])))
            start = None
    if start is not None:
        columns = alpha[:, start:].any(axis=1).nonzero()[0]
        spans.append((int(columns[0]), int(columns[-1])))
    del alpha
    return spans


def test_centered_label_stays_centered_when_text_size_is_unchanged():
    label = Label('100%', text_align=(ALIGN_CENTER, ALIGN_CENTER), min_size=(120, 36))
    before = label.text_image.get_size()
    label.text = '125%'
    assert label.text_image.get_size() == before
    assert label.inner_rect.center == (label.rect.w / 2, label.rect.h / 2)


def test_centered_label_stays_centered_when_text_size_changes():
    label = Label('100%', text_align=(ALIGN_CENTER, ALIGN_CENTER), min_size=(120, 36))
    label.text = '75%'
    assert label.inner_rect.center == (label.rect.w / 2, label.rect.h / 2)


def test_unconstrained_multiline_label_fits_the_longest_line():
    label = Label('Hi\nHello')
    longest = widget_font(label).size('Hello')[0]
    assert label.text_image.get_width() == longest
    assert label.rect.w == longest


def test_multiline_center_aligns_each_line_in_the_label():
    label = Label('Hi\nHello', text_align=(ALIGN_CENTER, ALIGN_TOP), min_size=(120, 40))
    spans = _ink_spans(label.text_image)
    assert label.text_image.get_width() == int(label.rect.w)
    assert len(spans) == 2
    mid = label.text_image.get_width() / 2
    for left, right in spans:
        assert abs((left + right) / 2 - mid) <= 1.5


def test_multiline_right_aligns_each_line_in_the_label():
    label = Label('Hi\nHello', text_align=(ALIGN_RIGHT, ALIGN_TOP), min_size=(120, 40))
    spans = _ink_spans(label.text_image)
    assert len(spans) == 2
    right_edge = label.text_image.get_width() - 1
    for _left, right in spans:
        assert right_edge - right <= 2


def test_multiline_left_aligns_each_line_in_the_label():
    label = Label('Hi\nHello', text_align=(ALIGN_LEFT, ALIGN_TOP), min_size=(120, 40))
    spans = _ink_spans(label.text_image)
    assert len(spans) == 2
    for left, _right in spans:
        assert left <= 2


def test_shared_font_align_does_not_leak_between_labels():
    centered = Label('Hi\nHello', text_align=(ALIGN_CENTER, ALIGN_TOP), min_size=(120, 40))
    left = Label('Hi\nHello', text_align=(ALIGN_LEFT, ALIGN_TOP), min_size=(120, 40))
    center_spans = _ink_spans(centered.text_image)
    left_spans = _ink_spans(left.text_image)
    assert center_spans[0][0] > left_spans[0][0]
    font = pygame_font('dejavusans', 16, 400, False)
    surface = render_text(font, 'Hi', (255, 255, 255))
    assert surface.get_width() == font.size('Hi')[0]


def test_resized_label_realigns_wrapped_lines():
    label = Label('Hi\nHello', text_align=(ALIGN_CENTER, ALIGN_TOP), min_size=(80, 40))
    label.rect = pygame.FRect(0, 0, 160, 40)
    spans = _ink_spans(label.text_image)
    assert label.text_image.get_width() == 160
    mid = 80
    for left, right in spans:
        assert abs((left + right) / 2 - mid) <= 1.5


def test_single_line_label_does_not_wrap_when_the_font_grows():
    bar = PackContainer(width=400, height=48, font_size=24)
    button = TextButton('Pause', lambda _event: None)
    bar.add(button, x=ALIGN_LEFT, y=ALIGN_TOP)
    label = next(iter(button.children))
    # The default Pygame face renders a couple of pixels taller than Font.size.
    natural = render_text(widget_font(label), 'Pause', (255, 255, 255)).get_size()
    assert label.text_image.get_size() == natural
    assert label.rect.h == natural[1]


def test_max_width_still_wraps_a_long_single_line():
    label = Label('Hello world this is a longer sentence', max_width=80)
    assert label.text_image.get_width() == 80
    assert label.text_image.get_height() > pygame_font('dejavusans', 16, 400, False).get_height()


def test_outline_does_not_widen_the_wrap_box():
    label = Label(
        'Hi\nHello',
        text_align=(ALIGN_CENTER, ALIGN_TOP),
        min_size=(120, 40),
        outline_width=2,
        outline_color=(0, 0, 0),
    )
    assert label.text_image.get_width() == 124
    spans = _ink_spans(label.text_image)
    mid = label.text_image.get_width() / 2
    for left, right in spans:
        assert abs((left + right) / 2 - mid) <= 2.5
