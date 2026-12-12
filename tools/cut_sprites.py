"""cut_sprites.py: cuts sprites out of a plain background of any colour (black, grey or white)
and saves them to sprites/extra/. Usage is in the CUTS list at the bottom; each entry is
(upload file, crop box as fractions (x0,y0,x1,y1) or None, output name)."""
import sys
from collections import deque
from PIL import Image
import numpy as np

U = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else '/root/.claude/uploads/4b10d8dd-0e40-5d07-878f-9db75b0b0ca0/'


def flood(cand):
    h, w = cand.shape; out = np.zeros_like(cand); q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if cand[y, x] and not out[y, x]: out[y, x] = 1; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if cand[y, x] and not out[y, x]: out[y, x] = 1; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and cand[ny, nx] and not out[ny, nx]: out[ny, nx] = 1; q.append((ny, nx))
    return out


def label(m):
    from scipy import ndimage
    return ndimage.label(m)


def dilate(m, n):
    m = m.copy()
    for _ in range(n):
        nb = m.copy(); nb[1:] |= m[:-1]; nb[:-1] |= m[1:]; nb[:, 1:] |= m[:, :-1]; nb[:, :-1] |= m[:, 1:]; m = nb
    return m


def clean(im, keep=0.004, k=6, pockets=False, gentle=None):
    a = np.array(im.convert('RGBA')); rgb = a[..., :3].astype(int)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bgc = np.median(border, 0)
    dark = bgc.max() < 40
    tol = 12 if dark else 30  # black backgrounds are 0-2, the sprites' own black outlines start near 20
    diff = np.abs(rgb - bgc).max(-1)
    grey = not dark and bgc.min() < 200
    if grey:  # grey backgrounds carry a soft darker shadow around the sprite: take it too
        lum = rgb.mean(-1); sat = rgb.max(-1) - rgb.min(-1)
        floor = 36 if pockets else 55  # the posed sheets have a darker drop shadow, stopped only by the black outline
        top = bgc.mean() + (6 if pockets else 25)  # the shadow is darker than the background; grey metal is often lighter
        diff = np.where((sat < (30 if pockets else 22)) & (lum > floor) & (lum < top), 0, 99)
    bg = flood(diff < tol).astype(bool)
    if gentle:  # area (fractions x0,y0,x1,y1) cut with the plain colour test only, e.g. grey metal near the shadow
        H, W = bg.shape; x0, y0, x1, y1 = int(gentle[0] * W), int(gentle[1] * H), int(gentle[2] * W), int(gentle[3] * H)
        plain = flood(np.abs(rgb - bgc).max(-1) < 30).astype(bool)
        bg[y0:y1, x0:x1] = plain[y0:y1, x0:x1]
    if dark:  # black parts of the sprite touch the black background through thin gaps: seal them
        bg = dilate(flood(~dilate(~bg, k)).astype(bool), k) & bg
        # gaps the sprite closes in (between hair and face, between legs, eye holes) stay black like the original
        from scipy import ndimage
        bg &= ~ndimage.binary_fill_holes(~bg)
    if dark and pockets:  # pure black pockets shut in by puppet strings
        lab, n = label((rgb.max(-1) < 8) & ~bg)
        sizes = np.bincount(lab.ravel()); sizes[0] = 0
        bg |= np.isin(lab, np.nonzero(sizes >= 1500)[0])
    if grey and pockets:  # background-grey pockets shut in between dreadlocks, arms and cape
        lab, n = label((sat < 16) & (lum > 80) & (lum < bgc.mean() + 20) & ~bg)
        sizes = np.bincount(lab.ravel()); sizes[0] = 0
        for i in np.nonzero(sizes >= 150)[0]:
            m = lab == i
            if lum[m].std() < 8: bg |= m  # flat like the background; shaded metal stays
        for _ in range(2):
            bg |= dilate(bg, 1) & (sat < 30) & (lum > floor) & (lum < top)
    if not dark and bgc.min() > 240:  # pure white pockets shut in (inside coils, between threads)
        # only pockets edged by dark lines (threads, outlines); white highlights edged by light feathers stay
        lab, n = label((rgb.min(-1) >= 246) & ~bg)
        sizes = np.bincount(lab.ravel()); sizes[0] = 0
        for i in np.nonzero(sizes >= 120)[0]:
            m = lab == i; ys, xs = np.nonzero(m)
            y0, x0 = max(ys.min() - 6, 0), max(xs.min() - 6, 0)
            mm = m[y0:ys.max() + 7, x0:xs.max() + 7]
            ring = dilate(mm, 5) & ~dilate(mm, 1)
            if (rgb[y0:ys.max() + 7, x0:xs.max() + 7][ring].min(-1) < 120).mean() >= .4: bg |= m
    if not dark:  # soft fringe left by JPEG next to the background
        for _ in range(3):
            bg |= dilate(bg, 1) & (diff < tol * 2)
    fg = ~bg
    # keep the character and its effects, drop specks and noise
    lab, n = label(fg)
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    big = sizes.max()
    fg = np.isin(lab, np.nonzero(sizes >= big * keep)[0])
    if dark:  # the black outline melts into a black background: give it back
        ring = dilate(fg, 2) & ~fg
        a[ring] = (8, 4, 6, 255)
        fg |= ring
    a[~fg] = (0, 0, 0, 0)
    out = Image.fromarray(a); return out.crop(out.getbbox())


def save(im, n, h=360):
    if im.height > h: im = im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
    im.save(f'sprites/extra/{n}.webp', 'WEBP', quality=90, method=6); print(n, im.size)


def cut(f, box, n, k=6, pockets=False, gentle=None, keep=0.004):
    im = Image.open(U + f).convert('RGB')
    if box: W, H = im.size; im = im.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)))
    save(clean(im, keep=keep, k=k, pockets=pockets, gentle=gentle), n)


CUTS = [
    ('55139e9b-image.jpg', None, 'vor_legend'),
    ('fac8ed7d-image.jpg', (0, .17, .52, 1), 'vor_legend_atk'),
    ('fac8ed7d-image.jpg', (.52, .17, 1, 1), 'vor_legend_ko'),
    ('654e2693-image.png', None, 'tulu_legend'),
    ('0449f187-image.png', (0, .2, .5, 1), 'tulu_legend_atk', 6, True, (.78, .55, 1, .9)),
    ('0449f187-image.png', (.5, .2, 1, 1), 'tulu_legend_ko', 6, True),
    ('5117dcd8-image.jpg', None, 'renku_legend', 16),
    ('11ceb211-image.jpg', (0, 0, .53, .86), 'renku_legend_atk', 2, True),
    ('11ceb211-image.jpg', (.53, 0, 1, .86), 'renku_legend_ko'),
    ('90816210-image.jpg', None, 'lovesick_legend'),
    ('b4364f89-image.jpg', (0, .19, .53, 1), 'lovesick_legend_atk'),
    ('b4364f89-image.jpg', (.53, .19, 1, 1), 'lovesick_legend_ko'),
    ('1d5507fb-image.jpg', (0, 0, .52, .84), 'void_atk'),
    ('1d5507fb-image.jpg', (.52, 0, 1, .84), 'void_ko'),
    ('7c550b9d-image.jpg', None, 'lovesick_v2'),
    ('18a5bf61-image.jpg', None, 'lovesick_v2_atk', 6, False, None, .00015),
    ('6031b621-image.jpg', None, 'lovesick_v2_ko', 6, False, None, .00015),
    ('b6fa14e9-image.jpg', None, 'void_legend', 16),
    ('c469824d-image.jpg', None, 'void_legend_atk'),
    ('3c70a2e9-image.jpg', None, 'void_legend_ko'),
]
if __name__ == '__main__':
    only = sys.argv[2:]
    for c in CUTS:
        if not only or c[2] in only: cut(*c)
