"""Screen placement independent of Qt, with a stable corner anchor."""
from .layouts import card_rect, get_layout


def clamp_origin(position, size, screen):
    left, top, width, height = screen
    return (max(left, min(left + max(0, width - size[0]), position[0])),
            max(top, min(top + max(0, height - size[1]), position[1])))


def nearest_corner(position, size, screen, previous=None):
    """Choose from the collapsed center, never from the moving expanded window."""
    left, top, width, height = screen
    dx = position[0] + size[0] / 2 - (left + width / 2)
    dy = position[1] + size[1] / 2 - (top + height / 2)
    # A small dead band prevents direction flips while dragging around the center.
    return tuple(previous[i] if previous is not None and abs(delta) < 24
                 else int(delta >= 0) for i, delta in enumerate((dx, dy)))


def companion_anchor(rect, screen):
    x,y,w,h=rect
    corner=nearest_corner((x,y),(w,h),screen)
    return (x+corner[0]*w,y+corner[1]*h,*corner)


def companion_rect(anchor, size, screen):
    size=(min(size[0],screen[2]),min(size[1],screen[3]))
    position=(anchor[0]-anchor[2]*size[0],anchor[1]-anchor[3]*size[1])
    return (*clamp_origin(position,size,screen),*size)


def place_card(shape, position, scale, screen, expand, panel_progress=0.0,
               panel_height=None, anchor=None):
    layout = get_layout(shape)
    rest_size = (round(layout['collapsed_width'] * scale),
                 round(layout['collapsed_height'] * scale))
    rest = clamp_origin(position, rest_size, screen)
    if anchor is None:
        anchor = nearest_corner(rest, rest_size, screen)
    target = card_rect(shape, 1.0, panel_progress, panel_height)
    target_size = (round(target[2] * scale), round(target[3] * scale))
    target_pos = clamp_origin((rest[0] + anchor[0] * (rest_size[0] - target_size[0]),
                               rest[1] + anchor[1] * (rest_size[1] - target_size[1])),
                              target_size, screen)
    t = max(0.0, min(1.0, expand))
    rect = card_rect(shape, t, panel_progress, panel_height)
    size = (round(rect[2] * scale), round(rect[3] * scale))
    # Round the anchored edge, then subtract the rounded size. Rounding origin
    # and size independently makes a bottom/right edge jitter by one pixel.
    start_edge = tuple(rest[i] + anchor[i] * rest_size[i] for i in (0, 1))
    end_edge = tuple(target_pos[i] + anchor[i] * target_size[i] for i in (0, 1))
    pos = tuple(round(start_edge[i] + (end_edge[i] - start_edge[i]) * t)
                - anchor[i] * size[i] for i in (0, 1))
    # Endpoint interpolation is smooth; final clamp only absorbs pixel rounding.
    pos = clamp_origin(pos, size, screen)
    return rest, (*pos, *size)
