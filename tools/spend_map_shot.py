"""Puts streets under the pins of the app's spend map shot for the website.

    python3 tools/spend_map_shot.py GOLDENS_DIR

The app's preview test (espere_app: test_preview/screens_preview_test.dart, site_spend_map, run
with --dart-define=ACCENT=0..6) renders the real Where you spent screen, but tests have no
network, so the map shows its plain background. This draws a calm street map (like the app's
greyed OpenStreetMap tiles) wherever that background shows, keeps the pins, gives them back
their soft shadow, and writes images/app[/<colour>]/spend-map(.webp, -480.webp, -card.webp).
"""
import math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter

S = 2                                   # goldens are 2x
MAP = (20 * S, 74 * S, 350 * S, 360 * S)  # x, y, w, h  ("AREA map" from the test)
BG = (236, 238, 232)                    # the map's plain background (AppColors.border)
GRID = (200, 205, 188)
NAMES = ['', 'mint', 'sky', 'lavender', 'pink', 'peach', 'sun']

LAND = (239, 238, 233)
BLOCK = (231, 230, 225)
PARK = (221, 228, 212)
WATER = (205, 214, 219)
CASE = (214, 212, 205)
ROAD = (255, 255, 253)
MAJOR = (250, 247, 238)
MAJOR_CASE = (204, 201, 192)


def street_map(w, h, seed=7):
    """A made-up but believable city: a river, parks, blocks, a street grid that bends, and a
    few big roads. Drawn at 2x and scaled down for smooth lines."""
    k = 2
    W, H = w * k, h * k
    rnd = random.Random(seed)
    im = Image.new('RGB', (W, H), LAND)
    d = ImageDraw.Draw(im)

    # Blocks (buildings) as soft patches.
    for _ in range(140):
        x, y = rnd.randrange(0, W), rnd.randrange(0, H)
        bw, bh = rnd.randrange(30, 120), rnd.randrange(30, 110)
        d.rectangle([x, y, x + bw, y + bh], fill=BLOCK)
    # Parks.
    for (px, py, pw, ph) in [(0.08, 0.10, 0.20, 0.13), (0.62, 0.58, 0.22, 0.16), (0.30, 0.78, 0.16, 0.12)]:
        d.rounded_rectangle([px * W, py * H, (px + pw) * W, (py + ph) * H], radius=24, fill=PARK)

    # A river across the top right.
    pts = [(W * 0.55 + 60 * math.sin(t / 3.0), t * H / 40) for t in range(-2, 22)]
    pts = [(x + (y / H) * W * 0.5, y) for x, y in pts]
    d.line(pts, fill=WATER, width=70, joint='curve')

    def street(p, q, width, fill, case):
        d.line([p, q], fill=case, width=width + 6)
        return (p, q, width, fill)

    roads = []
    # A street grid, slightly turned, in two parts that meet at a big road.
    ang = math.radians(8)
    cx, cy = W / 2, H / 2
    def rot(x, y):
        x, y = x - cx, y - cy
        return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))
    step = 92
    for i in range(-12, 13):
        a, b = rot(-W, i * step + rnd.randrange(-10, 10)), rot(2 * W, i * step + rnd.randrange(-10, 10))
        roads.append(street(a, b, 12, ROAD, CASE))
        a, b = rot(i * step * 1.2 + rnd.randrange(-14, 14), -H), rot(i * step * 1.2 + rnd.randrange(-14, 14), 2 * H)
        roads.append(street(a, b, 12, ROAD, CASE))
    for p, q, wd, fill in roads:
        d.line([p, q], fill=fill, width=wd)

    # Big roads: a ring-like curve and two straight arterials.
    curve = [(W * (0.05 + 0.9 * t / 30), H * (0.35 + 0.18 * math.sin(t / 30 * math.pi * 1.3))) for t in range(31)]
    for line in [curve, [(W * 0.18, -10), (W * 0.42, H + 10)], [(-10, H * 0.82), (W + 10, H * 0.62)]]:
        d.line(line, fill=MAJOR_CASE, width=30, joint='curve')
    for line in [curve, [(W * 0.18, -10), (W * 0.42, H + 10)], [(-10, H * 0.82), (W + 10, H * 0.62)]]:
        d.line(line, fill=MAJOR, width=22, joint='curve')
    # Water over roads that would cross it, with two bridges left as they are.
    return im.resize((w, h), Image.LANCZOS)


def drawn(p):
    """0 on the map's plain background and grid (and the pins' shadows over them), up to 255
    for things the app drew on top (pins, attribution), soft at their edges."""
    r, g, b = p[:3]
    best = 999
    for t in [i / 20 for i in range(21)]:
        q = [BG[j] + (GRID[j] - BG[j]) * t for j in range(3)]
        best = min(best, max(abs(r - q[0]), abs(g - q[1]), abs(b - q[2])))
    # A shadow is the background a little darker and still grey.
    if min(r, g, b) >= 243:  # the attribution's light plate
        return 255
    grey = max(r, g, b) - min(r, g, b) < 12 and r > 170
    if grey and best < 40:
        return 0
    return int(max(0, min(255, (best - 4) * 12)))


def compose(src, out_dir):
    im = Image.open(src).convert('RGB')
    x, y, w, h = MAP
    region = im.crop((x, y, x + w, y + h))
    streets = street_map(w, h)
    # Mask: 255 where the app drew its own things (pins, attribution), 0 on the plain map.
    mask = Image.new('L', (w, h), 0)
    rp, mp = region.load(), mask.load()
    for j in range(h):
        for i in range(w):
            mp[i, j] = drawn(rp[i, j])
    # Corners outside the rounded map stay as they were (the page background is not map colour).
    corner = Image.new('L', (w, h), 0)
    ImageDraw.Draw(corner).rounded_rectangle([0, 0, w - 1, h - 1], radius=28 * S, fill=255)
    mask = Image.composite(mask, Image.new('L', (w, h), 0), corner.filter(ImageFilter.MinFilter(9)))
    # Soft shadows under what the app drew.
    shadow = mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(9))
    streets = Image.composite(Image.new('RGB', (w, h), (120, 120, 116)), streets, shadow.point(lambda v: v * 0.22))
    merged = Image.composite(region, streets, mask)
    merged = Image.composite(merged, region, corner)
    im.paste(merged, (x, y))
    os.makedirs(out_dir, exist_ok=True)
    # Just the map, for the home page's card.
    im.crop((x, y, x + w, y + h)).save(os.path.join(out_dir, 'spend-map-card.webp'), quality=86, method=6)
    im.save(os.path.join(out_dir, 'spend-map.webp'), quality=88, method=6)
    im.resize((480, round(im.height * 480 / im.width)), Image.LANCZOS).save(
        os.path.join(out_dir, 'spend-map-480.webp'), quality=86, method=6)


def main():
    goldens = sys.argv[1]
    root = os.path.join(os.path.dirname(__file__), '..', 'images', 'app')
    for i, name in enumerate(NAMES):
        compose(os.path.join(goldens, f'accent_{i}', 'site_spend_map.png'), os.path.join(root, name) if name else root)
        print('done', name or 'lime')


if __name__ == '__main__':
    main()
