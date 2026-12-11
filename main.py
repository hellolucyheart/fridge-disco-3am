#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- one PNG, drawn with the standard library only.

Inside a dark fridge, under the bulb's glow, the food is having its secret
night life: an egg hangs as the disco ball, a broccoli DJs with headphones
on, and the milk, cheese and ketchup are dancing on the middle shelf while
the little vegetables party below. The wall clock says 3:00.

The picture is rasterised at twice its final size with span fills, then
box-downsampled, which anti-aliases every edge without any third-party
package. Output: /output/entry.png (1024x1024).
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
FB = bytearray(W * W * 3)   # RGB framebuffer at supersampled resolution
CLIP = None                 # optional (x0, y0, x1, y1) in final-image coords


def _span(y, x0, x1, rgb):
    """Fill one horizontal run of pixels on row y (supersampled coords)."""
    if y < 0 or y >= W:
        return
    if CLIP is not None:
        if y < CLIP[1] * SS or y > CLIP[3] * SS:
            return
        x0 = max(x0, CLIP[0] * SS)
        x1 = min(x1, CLIP[2] * SS)
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    FB[start:start + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def rect(x, y, w, h, rgb):
    for row in range(int(y * SS), int((y + h) * SS)):
        _span(row, int(x * SS), int((x + w) * SS) - 1, rgb)


def vgrad(x, y, w, h, top, bottom):
    rows = int(h * SS)
    for i in range(rows):
        t = i / max(1, rows - 1)
        rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        _span(int(y * SS) + i, int(x * SS), int((x + w) * SS) - 1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    for row in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (row / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        _span(row, int((cx - dx) * SS), int((cx + dx) * SS), rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def poly(points, rgb):
    ys = [p[1] for p in points]
    for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = row / SS
        hits = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _span(row, int(hits[i] * SS), int(hits[i + 1] * SS), rgb)


def thick_line(x1, y1, x2, y2, width, rgb):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / (width / 3)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, rgb)


def arc(cx, cy, r, a0, a1, width, rgb):
    steps = max(4, int(abs(a1 - a0) * r / (width / 3)))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, rgb)


def rounded_rect(x, y, w, h, r, rgb):
    rect(x + r, y, w - 2 * r, h, rgb)
    rect(x, y + r, w, h - 2 * r, rgb)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, rgb)


def glow(cx, cy, r, inner, outer):
    """Soft radial glow: layered discs easing from the wall colour to warm."""
    layers = 56
    for i in range(layers, 0, -1):
        t = i / layers
        rgb = tuple(int(inner[c] + (outer[c] - inner[c]) * t * t)
                    for c in range(3))
        circle(cx, cy, r * t, rgb)


def sparkle(cx, cy, r, rgb):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], rgb)


def note(cx, cy, s, rgb):
    """A quaver: tilted head, stem, flag."""
    ellipse(cx, cy, 13 * s, 9.5 * s, rgb)
    thick_line(cx + 11 * s, cy - 2 * s, cx + 11 * s, cy - 46 * s, 5 * s, rgb)
    poly([(cx + 11 * s, cy - 46 * s), (cx + 30 * s, cy - 38 * s),
          (cx + 30 * s, cy - 22 * s), (cx + 11 * s, cy - 30 * s)], rgb)


# ---------------------------------------------------------------- palette
INK = (38, 32, 54)
WHITE = (250, 248, 240)
BLUSH = (255, 150, 160)
MAGENTA = (255, 84, 170)
CYAN = (80, 220, 235)
YELLOW = (255, 205, 60)


def face(cx, cy, s=1.0, mood="joy"):
    """Happy closed eyes, open singing mouth, blush. s scales the face."""
    if mood == "joy":
        arc(cx - 26 * s, cy, 11 * s, math.pi * 1.08, math.pi * 1.92, 6 * s, INK)
        arc(cx + 26 * s, cy, 11 * s, math.pi * 1.08, math.pi * 1.92, 6 * s, INK)
    elif mood == "cool":
        rounded_rect(cx - 44 * s, cy - 12 * s, 88 * s, 24 * s, 12 * s, INK)
        rect(cx - 36 * s, cy - 8 * s, 26 * s, 6 * s, (120, 130, 170))
    else:  # wide awake dots
        circle(cx - 24 * s, cy, 6.5 * s, INK)
        circle(cx + 24 * s, cy, 6.5 * s, INK)
        circle(cx - 22 * s, cy - 2.5 * s, 2.2 * s, WHITE)
        circle(cx + 26 * s, cy - 2.5 * s, 2.2 * s, WHITE)
    # open smile: dark half-disc with a tongue
    ellipse(cx, cy + 20 * s, 15 * s, 13 * s, (90, 34, 48))
    ellipse(cx, cy + 27 * s, 9 * s, 6 * s, (255, 120, 140))
    ellipse(cx - 44 * s, cy + 16 * s, 11 * s, 7 * s, BLUSH)
    ellipse(cx + 44 * s, cy + 16 * s, 11 * s, 7 * s, BLUSH)


def smile_cut(cx, cy, s, behind):
    """Repaint the strip above the mouth so only the lower half shows."""
    rect(cx - 16 * s, cy + 5 * s, 32 * s, 15 * s, behind)


# ------------------------------------------------------------------- room
def draw_room():
    rect(0, 0, SIZE, SIZE, (8, 11, 28))                       # night kitchen
    rounded_rect(56, 34, 912, 956, 42, (70, 88, 128))         # door frame
    rounded_rect(74, 52, 876, 920, 34, (24, 33, 62))          # cavity shadow
    # side walls in perspective
    poly([(92, 70), (168, 128), (168, 896), (92, 954)], (34, 46, 82))
    poly([(932, 70), (856, 128), (856, 896), (932, 954)], (34, 46, 82))
    poly([(92, 70), (932, 70), (856, 128), (168, 128)], (44, 58, 98))
    vgrad(168, 128, 688, 768, (58, 76, 122), (30, 42, 78))    # back wall
    global CLIP
    CLIP = (92, 70, 932, 954)                                 # light stays in cavity
    glow(512, 225, 335, (255, 214, 140), (50, 66, 110))       # bulb warmth
    CLIP = None
    # cooling vent slits, top-left of the back wall
    for i in range(4):
        rounded_rect(196, 156 + i * 18, 92, 8, 4, (38, 50, 88))
    # the bulb itself, top centre
    rect(498, 70, 28, 16, (90, 100, 130))
    circle(512, 104, 21, (255, 226, 150))
    circle(512, 104, 13, (255, 244, 200))
    # wall clock: 3:00 sharp
    circle(786, 196, 40, (240, 238, 228))
    arc(786, 196, 40, 0, math.tau, 7, (90, 100, 130))
    thick_line(786, 196, 786, 168, 7, INK)                    # minute hand up
    thick_line(786, 196, 808, 196, 7, INK)                    # hour hand on 3
    circle(786, 196, 5, MAGENTA)
    # fridge magnets on the left wall
    for (mx, my, mc) in ((122, 300, MAGENTA), (132, 380, CYAN),
                         (118, 470, YELLOW), (130, 560, (120, 230, 140))):
        circle(mx, my, 11, mc)
        circle(mx - 3, my - 3, 3.5, WHITE)


def shelf(y):
    """A glass shelf slab whose top surface is at y."""
    ellipse(512, y + 26, 360, 16, (18, 24, 48))               # cast shadow
    rounded_rect(150, y, 724, 17, 8, (126, 152, 196))
    rect(158, y + 2, 708, 5, (205, 226, 250))                 # glass shine


def string_lights(y, sag=26):
    cols = [MAGENTA, YELLOW, CYAN, (120, 230, 140), (255, 140, 90)]
    prev = None
    for i in range(41):
        x = 176 + i * (672 / 40)
        yy = y + sag * math.sin(math.pi * (i % 10) / 10)
        if prev:
            thick_line(prev[0], prev[1], x, yy, 2.5, (20, 26, 48))
        prev = (x, yy)
        if i % 2 == 0:
            circle(x, yy + 7, 6, cols[(i // 2) % len(cols)])
            circle(x, yy + 7, 2.6, WHITE)


def disco_egg():
    thick_line(512, 126, 512, 140, 4, (200, 210, 230))        # string
    ellipse(512, 188, 47, 54, (246, 240, 226))                # the egg
    facets = [MAGENTA, CYAN, YELLOW, (150, 200, 255), (255, 160, 200)]
    k = 0
    for row in range(-3, 4):
        for col in range(-2, 3):
            fx, fy = 512 + col * 18 + (row % 2) * 9, 188 + row * 15
            if ((fx - 512) / 43) ** 2 + ((fy - 188) / 50) ** 2 < 0.92:
                circle(fx, fy, 5.8, facets[k % len(facets)])
                k += 1
    ellipse(496, 162, 12, 19, (255, 255, 250))                # shine
    for (sx, sy, sr) in ((436, 150, 14), (592, 142, 11), (604, 222, 10),
                         (422, 230, 10)):
        sparkle(sx, sy, sr, (255, 240, 190))


def light_beams():
    poly([(502, 216), (250, 640), (420, 640)], (86, 52, 96))   # magenta wash
    poly([(522, 216), (604, 640), (774, 640)], (40, 84, 104))  # cyan wash
    poly([(512, 228), (452, 640), (572, 640)], (96, 88, 60))   # warm centre
    for (lx, lc) in ((320, (150, 70, 130)), (512, (170, 150, 90)),
                     (704, (60, 130, 150))):
        ellipse(lx, 646, 96, 15, lc)                           # floor pools


# -------------------------------------------------------------- characters
def dj_broccoli(base):
    cx = 512
    # speakers either side
    for sx in (238, 786):
        rounded_rect(sx - 52, base - 118, 104, 118, 12, (40, 44, 72))
        circle(sx, base - 76, 32, (24, 26, 48))
        circle(sx, base - 76, 15, (90, 100, 140))
        circle(sx, base - 24, 13, (24, 26, 48))
        circle(sx, base - 24, 6, MAGENTA)
    # stem body
    poly([(cx - 34, base), (cx - 24, base - 92), (cx + 24, base - 92),
          (cx + 34, base)], (168, 216, 140))
    # floret afro
    florets = [(-58, -128, 40), (0, -152, 48), (58, -128, 40), (-30, -108, 38),
               (30, -108, 38), (0, -116, 42)]
    for dx, dy, r in florets:
        circle(cx + dx, base + dy, r, (46, 140, 74))
    for dx, dy, r in florets:
        circle(cx + dx - 8, base + dy - 10, r * 0.55, (74, 178, 96))
    # headphones over the afro
    arc(cx, base - 118, 86, math.pi * 1.02, math.pi * 1.98, 13, MAGENTA)
    rounded_rect(cx - 100, base - 140, 30, 52, 13, MAGENTA)
    rounded_rect(cx + 70, base - 140, 30, 52, 13, MAGENTA)
    circle(cx - 85, base - 114, 8, (255, 170, 215))
    circle(cx + 85, base - 114, 8, (255, 170, 215))
    face(cx, base - 94, 0.92)
    smile_cut(cx, base - 94, 0.92, (46, 140, 74))
    # DJ desk with two turntables
    rounded_rect(cx - 168, base - 52, 336, 52, 10, (52, 56, 92))
    rect(cx - 168, base - 52, 336, 10, (86, 94, 140))
    for tx in (cx - 92, cx + 92):
        ellipse(tx, base - 46, 62, 15, (22, 24, 44))
        ellipse(tx, base - 47, 24, 6.5, MAGENTA if tx < cx else CYAN)
        ellipse(tx, base - 47, 6, 2.2, WHITE)
    thick_line(cx - 30, base - 70, cx - 88, base - 50, 15, (168, 216, 140))
    thick_line(cx + 30, base - 70, cx + 88, base - 50, 15, (168, 216, 140))


def milk_carton(cx, base):
    jump = 38
    ellipse(cx, base + 4, 46, 9, (16, 20, 42))                # shadow
    body_y = base - jump
    # legs kicking mid-jump
    thick_line(cx - 26, body_y - 6, cx - 44, body_y + 22, 15, (70, 110, 190))
    thick_line(cx + 26, body_y - 6, cx + 48, body_y + 16, 15, (70, 110, 190))
    ellipse(cx - 48, body_y + 26, 15, 8, INK)
    ellipse(cx + 54, body_y + 19, 15, 8, INK)
    # arms thrown up
    thick_line(cx - 52, body_y - 118, cx - 96, body_y - 182, 16, (240, 244, 250))
    thick_line(cx + 52, body_y - 118, cx + 96, body_y - 182, 16, (240, 244, 250))
    circle(cx - 99, body_y - 186, 11, (240, 244, 250))
    circle(cx + 99, body_y - 186, 11, (240, 244, 250))
    # carton: body, gable, ridge
    rounded_rect(cx - 58, body_y - 148, 116, 148, 10, (244, 247, 252))
    poly([(cx - 58, body_y - 148), (cx, body_y - 196), (cx + 58, body_y - 148)],
         (120, 180, 240))
    rect(cx - 30, body_y - 208, 60, 16, (90, 150, 225))
    rect(cx - 58, body_y - 62, 116, 34, (120, 180, 240))      # label band
    circle(cx, body_y - 45, 13, WHITE)
    face(cx, body_y - 112, 1.0)
    smile_cut(cx, body_y - 112, 1.0, (244, 247, 252))


def cheese_wedge(cx, base):
    ellipse(cx, base + 4, 66, 11, (16, 20, 42))
    thick_line(cx - 18, base - 8, cx - 26, base + 2, 14, (214, 150, 40))
    thick_line(cx + 26, base - 22, cx + 72, base - 44, 14, (214, 150, 40))  # kick
    ellipse(cx + 78, base - 46, 15, 8, INK)
    thick_line(cx - 44, base - 96, cx - 92, base - 150, 15, (255, 190, 60))
    circle(cx - 95, base - 154, 10, (255, 190, 60))
    # wedge body, point down-left, rind on the right
    poly([(cx - 78, base - 168), (cx + 66, base - 196), (cx + 66, base - 14),
          (cx - 30, base - 14)], (255, 196, 64))
    poly([(cx + 66, base - 196), (cx + 84, base - 182), (cx + 84, base - 30),
          (cx + 66, base - 14)], (240, 160, 44))
    for hx, hy, hr in ((-38, -140, 15), (26, -160, 11), (-6, -66, 17),
                       (40, -96, 9), (-44, -44, 9)):
        circle(cx + hx, base + hy, hr, (240, 168, 48))
    face(cx + 2, base - 118, 0.95)
    smile_cut(cx + 2, base - 118, 0.95, (255, 196, 64))


def ketchup_bottle(cx, base):
    ellipse(cx, base + 4, 52, 11, (16, 20, 42))
    thick_line(cx - 20, base - 6, cx - 30, base + 2, 14, (170, 40, 44))
    thick_line(cx + 20, base - 6, cx + 34, base + 2, 14, (170, 40, 44))
    ellipse(cx - 34, base + 4, 14, 7.5, INK)
    ellipse(cx + 40, base + 4, 14, 7.5, INK)
    thick_line(cx - 44, base - 104, cx - 88, base - 66, 15, (226, 60, 62))
    circle(cx - 91, base - 63, 10, (226, 60, 62))
    thick_line(cx + 44, base - 104, cx + 84, base - 168, 15, (226, 60, 62))
    circle(cx + 87, base - 172, 10, (226, 60, 62))
    rounded_rect(cx - 48, base - 150, 96, 150, 26, (226, 60, 62))
    poly([(cx - 34, base - 146), (cx - 16, base - 186), (cx + 16, base - 186),
          (cx + 34, base - 146)], (226, 60, 62))
    rounded_rect(cx - 17, base - 208, 34, 26, 7, (250, 240, 220))   # cap
    ellipse(cx, base - 58, 34, 40, (252, 244, 224))                 # label
    circle(cx, base - 58, 15, (226, 60, 62))
    thick_line(cx, base - 70, cx + 6, base - 82, 5, (70, 160, 80))
    face(cx, base - 122, 0.9)
    smile_cut(cx, base - 122, 0.9, (226, 60, 62))


def carrot(cx, base):
    ellipse(cx, base + 4, 38, 9, (16, 20, 42))
    thick_line(cx - 34, base - 92, cx - 74, base - 138, 13, (245, 130, 50))
    circle(cx - 77, base - 142, 9, (245, 130, 50))
    thick_line(cx + 34, base - 92, cx + 70, base - 130, 13, (245, 130, 50))
    circle(cx + 73, base - 134, 9, (245, 130, 50))
    poly([(cx - 40, base - 168), (cx + 40, base - 168), (cx + 8, base - 6),
          (cx - 8, base - 6)], (250, 140, 56))
    ellipse(cx, base - 168, 40, 13, (255, 164, 92))
    for dx, dy, ln in ((-16, -128, 26), (12, -102, 22), (-8, -70, 18)):
        thick_line(cx + dx, base + dy, cx + dx + ln, base + dy + 4, 6,
                   (224, 104, 36))
    # leafy hair, mid-bounce
    for dx, tilt in ((-22, -26), (0, 0), (22, 26)):
        thick_line(cx + dx, base - 176, cx + dx + tilt, base - 222, 11,
                   (74, 178, 96))
        ellipse(cx + dx + tilt, base - 228, 13, 20, (74, 178, 96))
    face(cx, base - 132, 0.8)
    smile_cut(cx, base - 132, 0.8, (250, 140, 56))


def pickle(cx, base):
    ellipse(cx, base + 4, 40, 9, (16, 20, 42))
    thick_line(cx - 36, base - 84, cx - 72, base - 120, 13, (96, 168, 84))
    circle(cx - 75, base - 124, 9, (96, 168, 84))
    thick_line(cx + 36, base - 84, cx + 66, base - 140, 13, (96, 168, 84))
    circle(cx + 69, base - 144, 9, (96, 168, 84))
    rounded_rect(cx - 42, base - 190, 84, 190, 42, (110, 186, 92))
    for bx, by in ((-20, -160), (16, -140), (-14, -96), (20, -64), (-18, -40)):
        circle(cx + bx, base + by, 6, (140, 210, 120))
    face(cx, base - 128, 0.85, mood="cool")
    smile_cut(cx, base - 128, 0.85, (110, 186, 92))


def little_fans(base):
    """Bottom shelf: the small veg, arms up, watching the show."""
    fans = [(268, (235, 70, 70), "tomato"), (408, (255, 214, 90), "lemon"),
            (548, (250, 244, 230), "egg"), (688, (238, 226, 210), "shroom"),
            (798, (196, 150, 220), "onion")]
    for cx, col, kind in fans:
        ellipse(cx, base + 4, 44, 9, (16, 20, 42))
        thick_line(cx - 40, base - 52, cx - 70, base - 98, 12, col)
        circle(cx - 72, base - 102, 8.5, col)
        thick_line(cx + 40, base - 52, cx + 70, base - 98, 12, col)
        circle(cx + 72, base - 102, 8.5, col)
        if kind == "shroom":
            rounded_rect(cx - 30, base - 66, 60, 66, 18, (246, 238, 224))
            ellipse(cx, base - 78, 58, 38, (214, 84, 74))
            rect(cx - 58, base - 78, 116, 12, (214, 84, 74))
            for dx, dy in ((-30, -94), (8, -106), (34, -88)):
                circle(cx + dx, base + dy, 9, (250, 240, 226))
            face(cx, base - 42, 0.66)
            smile_cut(cx, base - 42, 0.66, (246, 238, 224))
        elif kind == "egg":
            ellipse(cx, base - 56, 44, 56, col)
            face(cx, base - 62, 0.68)
            smile_cut(cx, base - 62, 0.68, col)
        elif kind == "lemon":
            ellipse(cx, base - 52, 52, 46, col)
            circle(cx - 50, base - 52, 9, col)
            circle(cx + 50, base - 52, 9, col)
            face(cx, base - 58, 0.7)
            smile_cut(cx, base - 58, 0.7, col)
        elif kind == "onion":
            ellipse(cx, base - 52, 48, 52, col)
            arc(cx, base - 52, 34, -0.4, math.pi + 0.4, 5, (170, 118, 198))
            thick_line(cx, base - 102, cx + 8, base - 126, 8, (170, 118, 198))
            face(cx, base - 58, 0.7)
            smile_cut(cx, base - 58, 0.7, col)
        else:  # tomato
            circle(cx, base - 52, 50, col)
            for dx in (-24, 0, 24):
                ellipse(cx + dx, base - 100, 15, 9, (74, 168, 84))
            thick_line(cx, base - 102, cx + 4, base - 118, 7, (56, 140, 70))
            face(cx, base - 58, 0.72)
            smile_cut(cx, base - 58, 0.72, col)


def draw():
    draw_room()
    light_beams()
    shelf(356)                       # DJ shelf surface
    dj_broccoli(356)
    disco_egg()
    shelf(652)                       # dance floor
    carrot(230, 652)
    cheese_wedge(372, 652)
    milk_carton(540, 652)
    ketchup_bottle(692, 652)
    pickle(812, 652)
    string_lights(672)
    shelf(918)                       # fans' shelf
    little_fans(918)
    note(300, 470, 1.0, MAGENTA)
    note(742, 452, 0.9, CYAN)
    note(648, 540, 0.75, YELLOW)
    note(392, 556, 0.7, (150, 230, 160))
    note(196, 300, 0.8, YELLOW)
    note(836, 330, 0.85, MAGENTA)
    for sx, sy, sr in ((262, 210, 11), (700, 150, 10), (884, 520, 11),
                       (140, 660, 10), (612, 420, 9), (452, 452, 8)):
        sparkle(sx, sy, sr, (255, 242, 200))


# ------------------------------------------------------------------- output
def downsample():
    """Box-average the supersampled framebuffer down to SIZE x SIZE."""
    out = bytearray(SIZE * SIZE * 3)
    stride = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * SIZE * 3
        for x in range(SIZE):
            i = x * 6
            j = o + x * 3
            out[j] = (FB[r0 + i] + FB[r0 + i + 3] + FB[r1 + i] +
                      FB[r1 + i + 3] + 2) >> 2
            out[j + 1] = (FB[r0 + i + 1] + FB[r0 + i + 4] + FB[r1 + i + 1] +
                          FB[r1 + i + 4] + 2) >> 2
            out[j + 2] = (FB[r0 + i + 2] + FB[r0 + i + 5] + FB[r1 + i + 2] +
                          FB[r1 + i + 5] + 2) >> 2
    return out


def png_bytes(rgb):
    raw = bytearray()
    row_len = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * row_len:(y + 1) * row_len]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes(downsample())
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = "entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    print("wrote", path, len(data), "bytes")


if __name__ == "__main__":
    main()
