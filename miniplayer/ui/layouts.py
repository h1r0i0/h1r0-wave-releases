"""Responsive card layouts that keep the Drift visual language in every shape."""

import math

from ..config import W

PLAYER_LAYOUTS = {
    "horizontal": {
        "width": 380,
        "collapsed_width": 380, "collapsed_height": 92,
        "expanded_width": 380, "expanded_height": 237,
    },
    "square": {
        "width": 300,
        "collapsed_width": 126, "collapsed_height": 126,
        "expanded_width": 300, "expanded_height": 300,
        "cover": (18, 20, 60),
        "artist": (92, 39), "title": (92, 62), "text_width": 126, "center_text": False,
        "progress": (30, 270, 113), "time_y": 96,
        "buttons_y": 158, "buttons": {"prev": 94, "play": 150, "next": 206},
        "volume": (44, 246, 218), "chips_y": 286, "equalizer_y": 265,
    },
    "vertical": {
        "width": 230,
        "collapsed_width": 92, "collapsed_height": 380,
        "expanded_width": 230, "expanded_height": 390,
        "cover": (80, 38, 70),
        "artist": (115, 120), "title": (115, 143), "text_width": 194, "center_text": True,
        "progress": (28, 202, 177), "time_y": 160,
        "buttons_y": 219, "buttons": {"prev": 61, "play": 115, "next": 169},
        "volume": (35, 176, 283), "chips_y": 318, "equalizer_y": 380,
    },
}

SHAPE_ORDER = ("horizontal", "square", "vertical")
SHAPE_LABELS = {
    "horizontal": "Горизонтальный",
    "square": "Квадратный",
    "vertical": "Вертикальный",
}


def get_layout(shape):
    return PLAYER_LAYOUTS.get(str(shape or "horizontal").lower(), PLAYER_LAYOUTS["horizontal"])


def volume_reveal(shape, expand):
    start = .65 if shape == 'vertical' else .89
    return max(0., min(1., (expand - start) / (1 - start)))


def control_layout(shape, width):
    """Keep hit targets and painted controls aligned as the card widens."""
    layout = get_layout(shape)
    if shape == 'horizontal' or width >= layout['width']:
        return layout
    delta = layout['width'] - width
    result = dict(layout, width=width)
    for key in ('progress', 'volume'):
        left, right, y = layout[key]
        result[key] = left, max(left + 1, right - delta), y
    center = width / 2
    spacing = min(layout['buttons']['next'] - layout['buttons']['play'], center - 24)
    result['buttons'] = {'prev': center - spacing, 'play': center, 'next': center + spacing}
    return result


def card_rect(shape, expand, panel_progress=0.0, panel_height=None):
    """Return the animated visible-card bounds in logical host-window coordinates."""
    name = str(shape or "horizontal").lower()
    layout = get_layout(name)
    expand = max(0.0, min(1.0, float(expand)))
    panel_progress = max(0.0, min(1.0, float(panel_progress)))

    collapsed_width = layout["collapsed_width"]
    collapsed_height = layout["collapsed_height"]
    expanded_width = layout["expanded_width"]
    expanded_height = layout["expanded_height"]
    if panel_height is None:
        panel_height = expanded_height

    target_width = expanded_width + (W - expanded_width) * panel_progress
    target_height = expanded_height + (float(panel_height) - expanded_height) * panel_progress
    width = collapsed_width + (target_width - collapsed_width) * expand
    height = collapsed_height + (target_height - collapsed_height) * expand
    x = 0.0 if name == "horizontal" else W - width
    return (x, 0.0, width, height)


def header_geometry(shape, expand):
    """Interpolate the compact and open header, keeping a single moving cover."""
    layout = get_layout(shape)
    t = max(0.0, min(1.0, expand))
    if shape == 'square':
        cover, artist, title, width = (8, 8, 48), (63, 27), (63, 45), 55
    else:
        cover, artist, title, width = (17, 14, 58), (46, 93), (46, 112), 80
    def blend(start, end):
        return tuple(a + (b - a) * t for a, b in zip(start, end))
    return (blend(cover, layout['cover']), blend(artist, layout['artist']),
            blend(title, layout['title']), width + (layout['text_width'] - width) * t)


def equalizer_rects(shape, expand, now, playing, chips=0.0, levels=None):
    """Stable bar identities morph continuously between compact and open layouts."""
    t = max(0.0, min(1.0, expand))
    count = {'horizontal': 18, 'square': 24, 'vertical': 28}.get(shape, 18)
    vertical_t = 1 - (1 - t)**3 if shape == 'vertical' else t
    rectangles = []
    for i in range(count):
        wave = (math.sin(now * (4.8 + i * 0.025) + i * 0.43) + 1) / 2 if playing else 0.18 + (i % 5) * 0.07
        if levels is not None:
            wave=max(0.,min(1.,levels[min(len(levels)-1,round(i*(len(levels)-1)/max(1,count-1)))])) if len(levels) else 0.
        if shape == 'vertical':
            length = 12 + wave * 62
            compact = (46 - length / 2, 142 + i * 220 / count, length, 4.2)
            cell = 206 / count
            height = 7 + wave * (67 - 27 * max(0.0, min(1.0, chips)))
            opened = (12 + i * cell + 1, 382 - height, cell - 2, height)
        elif shape == 'square':
            cell = 110 / count
            height = 5 + wave * 27
            compact = (8 + i * cell + 0.7, 118 - height, cell - 1.4, height)
            cell = 270 / count
            height = 6 + wave * 35
            opened = (15 + i * cell + 1, 266 - height, cell - 2, height)
        else:
            cell = 81 / count
            height = 4 + wave * 27
            compact = (286 + i * cell + 0.6, 82 - height, cell - 1.2, height)
            cell = 312 / count
            height = 4 + wave * 18
            opened = (34 + i * cell + 1, 234 - height, cell - 2, height)
        # Move the portrait spectrum below the volume row before it fades in.
        x, y, width, height = (a + (b - a) * factor for a, b, factor in
                               zip(compact, opened, (t, vertical_t, t, vertical_t)))
        if shape == 'square':
            # Use the free lower margin during the transition. Preserve endpoints.
            y += 26 * t * (1 - t)
            # Keep the peak below the volume knob even at maximum input.
            clearance = 180 + 45 * min(1., max(0., (t - .70) / .19))
            if t >= .70 and y < clearance:
                height -= clearance - y
                y = clearance
        rectangles.append((x, y, width, height))
    return rectangles
