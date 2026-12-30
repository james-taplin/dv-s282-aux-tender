"""Turn the extracted stock S282B into the aux tender.

The outer shell, tank deck, hatch, frame and rear end are the game's own faces.
What changes:
  * coal face, bunker floor, slope sheet, stoker doors and the raised coal
    sides are removed, leaving one level top at the stock rear deck's height;
  * the stock rear end wall, belt, footboard, steps and buffer beam are mirrored
    onto the front (the shell is symmetrical about MID), so the front bulkhead
    carries the same real UVs as the back;
  * the rear deck, its lip and its railings carry on forward to that bulkhead,
    using the deck, lip and rail areas of the LocoS282B_Body atlas, with riveted
    cover strips over the plate joints;
  * a worn oak beam, in the game's sleeper timber, stands in for front buffers
    and the front coupling sits closer in than a normal one;
  * two water/steam pipes run forward from under the front bulkhead, kept as
    their own meshes so they can be hidden when nothing is being fed.
Coordinates are car space: x right, y up, z forward, metres.
"""
import json
from pathlib import Path

import numpy as np

WORK = Path(__file__).resolve().parents[1] / 'work'
STOCK, OUT = WORK / 'stock', WORK / 'geometry'
WALL_R, WALL_F = -7.68, -.18
MID = (WALL_R + WALL_F) / 2
SLAB_R = -7.595                 # everything behind this plane is mirrored
SLAB_F = 2 * MID - SLAB_R       # ... and replaces everything ahead of this one
DECK, LIP = 2.948, 3.053         # deck plate, and the top edge around it
DECK_END = -4.955                # stock deck stops here, at the slope sheet
NEW_DECK = -5.72                 # new plates start here: ahead of this the stock
                                 # deck is stained dark where the coal slope stood
FRONT_PANEL = -.98               # last deck plate, mirrored from the rear end
EVEN = (-7.42, -6.88)            # the evenly toned stretch of stock deck
CLOSER = .20                     # how much tighter than normal the front couples
FRONT_COUPLER = 2 * MID + 8.423 - CLOSER
BEAM = (-1.45, 1.45, .87, 1.29, .15, .375)  # x, y, z of the oak front beam
POCKET = (.40, 1.15)             # half width and top of its drawgear pocket
GAUGE = (0, -1.64)               # float gauge: x and z, over the deep centre sill
GLAND, STROKE = DECK + .05, 2.0  # where the rod leaves the deck, and its travel
INNER, OUTER = 1.395, 1.493      # faces of the left side sheet; the stock right
RIGHT = .004                     # one stands this much further out
BODY, CAB = 'LocoS282B_Body', 'LocoS282A_Interior'


# ---- triangle soups: (n, 3, 8) = position, normal, uv -----------------------

def load(file):
    d = np.load(STOCK / file)
    v = np.column_stack((d['p'], d['n'], d['uv']))
    t = np.concatenate([d[k] for k in d.files if k[0] == 't'])
    return v[t]


def components(soup):
    ids, parent = {}, []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    corner = []
    for tri in np.round(soup[:, :, :3], 3):
        row = []
        for p in map(tuple, tri):
            if p not in ids:
                ids[p] = len(parent)
                parent.append(len(parent))
            row.append(ids[p])
        corner.append(row)
        for a, b in ((0, 1), (1, 2)):
            parent[find(row[a])] = find(row[b])
    label = np.array([find(r[0]) for r in corner])
    return [soup[label == k] for k in sorted(set(label))]


def clip(soup, normal, offset):
    """Keep the part of every triangle where dot(p, normal) <= offset."""
    normal = np.asarray(normal, float)
    out = []
    for tri in soup:
        d = tri[:, :3] @ normal - offset
        if (d <= 1e-6).all():
            out.append(tri)
            continue
        if (d >= -1e-6).all():
            continue
        poly = []
        for i in range(3):
            j = (i + 1) % 3
            if d[i] <= 0:
                poly.append(tri[i])
            if d[i] * d[j] < 0:
                poly.append(tri[i] + (tri[j] - tri[i]) * d[i] / (d[i] - d[j]))
        out.extend(np.array((poly[0], poly[k], poly[k + 1])) for k in range(1, len(poly) - 1))
    out = np.array(out).reshape(-1, 3, 8)
    area = np.linalg.norm(np.cross(out[:, 1, :3] - out[:, 0, :3], out[:, 2, :3] - out[:, 0, :3]), axis=1)
    return out[area > 1e-8]


def mirror(soup):
    m = soup[:, ::-1].copy()
    m[:, :, 2] = 2 * MID - m[:, :, 2]
    m[:, :, 5] *= -1
    return m


def bounds(soup):
    p = soup[:, :, :3].reshape(-1, 3)
    return p.min(0), p.max(0)


def join(*soups):
    return np.concatenate([s for s in soups if len(s)])


def quad(corners, uvs):
    """Corners run clockwise seen from the front, as Unity expects."""
    c = np.asarray(corners, float)
    n = np.cross(c[1] - c[0], c[2] - c[0])
    n /= np.linalg.norm(n)
    v = np.column_stack((c, np.repeat(n[None], 4, 0), np.asarray(uvs, float)))
    return v[[[0, 1, 2], [0, 2, 3]]]


# ---- the atlas --------------------------------------------------------------

def fit(soup, axis_a, axis_b):
    """Linear uv = f(a, b) of a flat stock surface."""
    v = soup.reshape(-1, 8)
    a = np.column_stack((v[:, axis_a], v[:, axis_b], np.ones(len(v))))
    k, res, _, _ = np.linalg.lstsq(a, v[:, 6:8], rcond=None)
    worst = np.abs(a @ k - v[:, 6:8]).max()
    assert worst < .004, f'not a flat mapping: {worst:.4f}'
    return lambda p, q: tuple(np.array((p, q, 1.)) @ k)


class Atlas:
    def __init__(self, main):
        c, n = main[:, :, :3].mean(1), np.cross(main[:, 1, :3] - main[:, 0, :3], main[:, 2, :3] - main[:, 0, :3])
        n /= np.linalg.norm(n, axis=1)[:, None]
        flat = (n[:, 1] > .99) & (np.abs(c[:, 1] - DECK) < .01) & (c[:, 2] < -4.9)
        self.deck = fit(main[flat], 0, 2)
        lip = (n[:, 1] > .99) & (np.abs(c[:, 1] - LIP) < .01) & (c[:, 0] < -INNER) & (np.ptp(main[:, :, 2], axis=1) > 1)
        self.lip = fit(main[lip & (c[:, 2] < DECK_END)], 0, 2)

    # The rivet row above the stock belt, one 1.3 m run either side of the
    # painted lamp-bracket patch at v .446-.478.
    RIVETS = dict(low=.4600, high=.4735, runs=((.312, .444), (.482, .614)))

    def deck_panel(self, z0, z1, src0, src1, y, flip=False):
        """Deck plate z0..z1 (z1 further forward) showing stock deck src0..src1."""
        s = -1 if flip else 1
        x, r = INNER, INNER + RIGHT
        return quad([(-x, y, z0), (-x, y, z1), (r, y, z1), (r, y, z0)],
                    [self.deck(-x * s, src0), self.deck(-x * s, src1),
                     self.deck(x * s, src1), self.deck(x * s, src0)])

    def even_deck(self, z0, z1, phase, y, flip=False):
        """Deck plate shown only with the evenly toned stretch of stock deck, run
        back and forth so it stays continuous and has no shading bands."""
        lo, hi = EVEN
        span, out, at, pos = hi - lo, [], z0, phase % (2 * (hi - lo))
        while at < z1 - 1e-6:
            up = pos < span - 1e-9
            left = span - pos if up else 2 * span - pos
            run = min(left, z1 - at)
            src = lo + pos if up else lo + 2 * span - pos
            out.append(self.deck_panel(at, at + run, src, src + (run if up else -run), y, flip))
            at, pos = at + run, (pos + run) % (2 * span)
        return join(*out)

    def side_lip(self, z0, z1):
        """Top edge and inner face of both side sheets, z0 back to z1 front."""
        out = []
        top = quad([(-OUTER, LIP, z0), (-OUTER, LIP, z1), (-INNER, LIP, z1), (-INNER, LIP, z0)],
                   [self.lip(-OUTER, z0), self.lip(-OUTER, z1), self.lip(-INNER, z1), self.lip(-INNER, z0)])
        out.append(top)
        z0 = DECK_END - .005
        half = (z0 + z1) / 2
        for a, b, u0, u1 in ((z0, half, .238, .490), (half, z1, .490, .238)):
            out.append(quad([(-INNER, DECK, a), (-INNER, LIP, a), (-INNER, LIP, b), (-INNER, DECK, b)],
                            [(u0, .012), (u0, .001), (u1, .001), (u1, .012)]))
        left = join(*out)
        right = left[:, ::-1].copy()
        right[:, :, 0] = RIGHT - right[:, :, 0]
        right[:, :, 3] *= -1
        return join(left, right)

    def strip(self, a, b, width, normal, proud=.008):
        """Riveted cover strip from a to b, lying on a plate with this normal."""
        a, b, n = (np.asarray(v, float) for v in (a, b, normal))
        along = (b - a) / np.linalg.norm(b - a)
        across = np.cross(n, along) * width / 2
        length, parts = np.linalg.norm(b - a), []
        count = max(1, round(length / 1.35))
        lo, hi = self.RIVETS['low'], self.RIVETS['high']
        for i in range(count):
            p, q = a + (b - a) * i / count, a + (b - a) * (i + 1) / count
            v0, v1 = self.RIVETS['runs'][i % 2]
            v1 = v0 + (v1 - v0) * min(1, length / count / 1.35)
            face = [p - across + n * proud, q - across + n * proud, q + across + n * proud, p + across + n * proud]
            uv = [(lo, v0), (lo, v1), (hi, v1), (hi, v0)]
            if np.dot(np.cross(face[1] - face[0], face[2] - face[0]), n) < 0:
                face, uv = face[::-1], uv[::-1]
            parts.append(quad(face, uv))
            for side in (-1, 1):  # the two long edges
                e = across * side
                edge = [p + e, q + e, q + e + n * proud, p + e + n * proud]
                euv = [(lo, v0), (lo, v1), (lo + .001, v1), (lo + .001, v0)]
                if np.dot(np.cross(edge[1] - edge[0], edge[2] - edge[0]), e) < 0:
                    edge, euv = edge[::-1], euv[::-1]
                parts.append(quad(edge, euv))
        return join(*parts)


# ---- body -------------------------------------------------------------------

def is_ladder(lo, hi):
    return lo[0] > -1.25 and hi[0] < -.76 and lo[1] > 1.5 and lo[2] < -7.4


def is_lamp(lo, hi):
    return lo[0] > -.17 and hi[0] < .17 and lo[1] > 2.9


def is_slope_sheet(lo, hi):
    return lo[2] > -5.4 and hi[2] < -3.9 and hi[1] > 3.4 and hi[0] - lo[0] > 2


def split_shell(parts):
    """The shell is the only part spanning the whole tender above the frame."""
    shell = max(parts, key=lambda s: np.ptp(s[:, :, 1]) * np.ptp(s[:, :, 2]))
    return shell, [p for p in parts if p is not shell]


def is_rail(lo, hi):
    return lo[1] > 3.0 and hi[1] < 3.3 and min(abs(lo[0]), abs(hi[0])) > 1.4


def carry_forward(part):
    """Railing or post on the stock deck, continued to the front wall."""
    lo, hi = bounds(part)
    if hi[2] - lo[2] > 1:       # the rail: same straight run again, then the rear bend
        cut, front = -5.0, 2 * MID + 5.0
        run = clip(clip(part, (0, 0, 1), cut), (0, 0, -1), -(cut - (front - cut)))
        run[:, :, 2] += front - cut
        rear = clip(part, (0, 0, 1), cut)
        return [rear, run, mirror(rear)]
    out = [part, mirror(part)]
    if lo[2] > -6:              # two more posts fill the gap between the ends
        gap = (2 * MID - 2 * (lo[2] + hi[2]) / 2) / 3
        for i in (1, 2):
            post = part.copy()
            post[:, :, 2] += gap * i
            out.append(post)
    return out


def rebuild(stock, straps=True):
    """Aux tender body from any stock LOD or collider with the same layout."""
    shell, rest = split_shell(components(stock))
    atlas = rebuild.atlas
    out = []

    # Rear of the shell, up to where the mirrored front end takes over, cut
    # level with the stock deck lip.
    body = clip(clip(shell, (0, 0, 1), SLAB_F), (0, 1, 0), LIP + .0005)
    x, y, z = (body[:, :, i] for i in range(3))
    normal = np.cross(body[:, 1, :3] - body[:, 0, :3], body[:, 2, :3] - body[:, 0, :3])
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    old = z.mean(1) > DECK_END + .02
    side = (np.abs(x).min(1) > INNER - .008) & (np.ptp(x, axis=1) < .2)
    lip = old & side & ((normal[:, 1] > .2) & (y.min(1) > 2.9) | (np.abs(x).max(1) < 1.43))
    bunker = old & ~side & (y.max(1) > 1.2)
    body = body[~lip & ~bunker]
    normal = np.cross(body[:, 1, :3] - body[:, 0, :3], body[:, 2, :3] - body[:, 0, :3])
    plate = (normal[:, 1] > 0) & (np.abs(body[:, :, 1] - DECK).max(1) < .004)
    out += [body[~plate], clip(body[plate], (0, 0, 1), NEW_DECK)]

    front = [clip(shell, (0, 0, 1), SLAB_R)]
    for part in rest:
        lo, hi = bounds(part)
        if is_slope_sheet(lo, hi) or lo[2] > -.8:
            continue  # coal slope, stoker doors, latches and the cab drawbar
        if is_rail(lo, hi):
            continue  # see railings()
        out.append(part)
        if hi[2] < -7 and lo[2] > -8.2 and not is_ladder(lo, hi) and not is_lamp(lo, hi):
            if hi[2] - lo[2] > .5 and hi[0] < .45 and hi[1] < 1.25:
                part = part.copy()  # drawgear casting: set back with the coupling
                part[:, :, 2] = np.maximum(part[:, :, 2], np.where(part[:, :, 2] < -7.8, lo[2] + CLOSER, -99))
            front.append(part)
    out.append(hide_lamp_patch(mirror(join(*front))))

    # Deck. The last plate mirrors the stock rear end, dirt line and all.
    out.append(atlas.side_lip(-4.939, SLAB_F))
    out.append(atlas.deck_panel(FRONT_PANEL, SLAB_F, 2 * MID - FRONT_PANEL, SLAB_R, DECK))
    joints = np.linspace(NEW_DECK, FRONT_PANEL, 6)
    if not straps:
        out.append(atlas.even_deck(NEW_DECK, FRONT_PANEL, .1, DECK))
    else:
        for i, (a, b) in enumerate(zip(joints, joints[1:])):
            out.append(atlas.even_deck(a, b, (.05, .62, .30, .93, .47)[i], DECK, i % 2 == 1))
        for at in joints:
            out.append(atlas.strip((-INNER, DECK, at), (INNER + RIGHT, DECK, at), .11, (0, 1, 0)))
    return join(*out)


def railings(stock):
    """Both side rails from the same part, apart from the body so they can be hidden."""
    rest = split_shell(components(stock))[1]
    return join(*(piece for part in rest if is_rail(*bounds(part)) for piece in carry_forward(part)))


def hide_lamp_patch(front):
    """The stock end wall has the lamp bracket painted on at x 0, on its face,
    top edge and inner lip. The front has no lamp, so each of those borrows the
    plain plate beside it."""
    normal = np.cross(front[:, 1, :3] - front[:, 0, :3], front[:, 2, :3] - front[:, 0, :3])
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    low, depth = front[:, :, 1].min(1), front[:, :, 2]
    near = (low > 2.81) & (depth.min(1) > SLAB_F - .02) & (depth.max(1) < WALL_F + .02)
    out = []
    for axis in ((0, 0, 1), (0, 1, 0), (0, 0, -1)):
        pick = near & (normal @ np.array(axis, float) > .95)
        strip, front, near, normal = front[pick], front[~pick], near[~pick], normal[~pick]
        if not len(strip):
            continue
        span = strip[:, :, 0].ravel()
        du, dv = (np.polyfit(span, strip[:, :, k].ravel(), 1)[0] for k in (6, 7))
        middle = clip(clip(strip, (1, 0, 0), .19), (-1, 0, 0), .19)
        if len(middle):
            middle = middle.copy()
            middle[:, :, 6] += du * .42 if abs(du) > abs(dv) else 0
            middle[:, :, 7] += dv * .42 if abs(dv) >= abs(du) else 0
        out += [clip(strip, (1, 0, 0), -.19), clip(strip, (-1, 0, 0), -.19), middle]
    return join(front, *out)


# ---- pipes ------------------------------------------------------------------

STEEL = (.02, .30, .936, .945)    # long dark grey run along the top of the atlas
RUST = (.045, .105, .815, .875)   # rusty plate
BRIGHT = (.665, .695, .950, .980)  # plain grey plate


def tube(points, radius, patch, sides, caps=True):
    """Round pipe through points; a radius per point allows flanges and bands."""
    p = np.asarray(points, float)
    r = np.broadcast_to(np.asarray(radius, float), len(p))
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    u0, u1, v0, v1 = patch
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    along = u0 + (u1 - u0) * run / max(run[-1], 1e-6)
    right = np.cross((0, 1, 0), t)
    right /= np.linalg.norm(right, axis=1)[:, None]
    up = np.cross(t, right)
    ang = np.linspace(0, 2 * np.pi, sides + 1)
    ring = right[:, None] * np.cos(ang)[None, :, None] + up[:, None] * np.sin(ang)[None, :, None]
    pos = p[:, None] + ring * r[:, None, None]
    # There and back round the pipe, so the texture has no seam.
    around = v0 + (v1 - v0) * (1 - np.abs(np.linspace(-1, 1, sides + 1)))
    v = np.concatenate((pos, ring, np.broadcast_to(along[:, None, None], (*pos.shape[:2], 1)),
                        np.broadcast_to(around[None, :, None], (*pos.shape[:2], 1))), axis=2)
    out = []
    for i in range(len(p) - 1):
        for j in range(sides):
            a, b, c, d = v[i, j], v[i + 1, j], v[i + 1, j + 1], v[i, j + 1]
            out += [(a, c, b), (a, d, c)]
    if caps:
        for i, s in ((0, -1), (len(p) - 1, 1)):
            face = v[i].copy()
            face[:, 3:6] = t[i] * s
            mid = np.r_[p[i], t[i] * s, (u0 + u1) / 2, (v0 + v1) / 2]
            for j in range(sides):
                out.append((mid, face[j], face[j + 1]) if s < 0 else (mid, face[j + 1], face[j]))
    out = np.array(out)
    geo = np.cross(out[:, 1, :3] - out[:, 0, :3], out[:, 2, :3] - out[:, 0, :3])
    wrong = (geo * out[:, :, 3:6].sum(1)).sum(1) < 0
    out[wrong] = out[wrong][:, ::-1]
    return out[np.linalg.norm(geo, axis=1) > 1e-9]


def spline(knots, count):
    k = np.asarray(knots, float)
    k = np.vstack((2 * k[0] - k[1], k, 2 * k[-1] - k[-2]))
    out = []
    for i in range(1, len(k) - 2):
        for s in np.linspace(0, 1, count, endpoint=False):
            a, b, c, d = k[i - 1:i + 3]
            out.append(.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s**2 + (3 * b - a - 3 * c + d) * s**3))
    return np.array(out + [k[-2]])


COUPLED = .563  # front coupler: where the tender ahead begins
PIPES = (  # x, radius: large water feed on one side, lagged steam pipe on the other
    (.48, .058), (-.48, .040))


def pipe_path(x):
    """Bolster face, over the leading axle, sag through the gap, and up under
    the footboard of the tender in front."""
    return [(x, .84, -.80), (x, .84, -.30), (x, .83, -.05), (x, .70, .22), (x, .625, .46), (x, .70, .70),
            (x, .83, 1.17 - CLOSER), (x, .84, 1.42 - CLOSER), (x, .84, 1.90 - CLOSER)]


def pipes(sides):
    out = []
    for x, r in PIPES:
        knots = pipe_path(x)
        rigid_a, hose, rigid_b = knots[:3], knots[2:7], knots[6:]
        out.append(tube(rigid_a, r, STEEL, sides))
        out.append(tube(rigid_b, r, STEEL, sides))
        curve = spline(hose, 14)
        # Ribbed hose between the two unions.
        fine = spline(hose, max(sides // 2, 3))
        out.append(tube(fine, r * 1.10 + .004 * (np.arange(len(fine)) % 2), STEEL, sides, caps=False))
        for at, ahead in ((curve[0], curve[1]), (curve[-1], curve[-2])):
            d = (ahead - at) / np.linalg.norm(ahead - at)
            out.append(tube([at - d * .05, at - d * .012], r * 1.65, RUST, sides))
            out.append(tube([at - d * .010, at + d * .028], r * 1.65, BRIGHT, sides))
            out.append(tube([at + d * .028, at + d * .10], r * 1.32, RUST, sides))
        # Hanger under the frame, and the flange on the bolster.
        out.append(tube([(x, .84, -.76), (x, .84, -.735)], r * 1.8, RUST, sides))
        out.append(tube([(x, .84, -.24), (x, .84, -.20)], r * 1.3, RUST, sides))
        out.append(tube([(x, .84 + r, -.22), (x + 1e-4, 1.09, -.2201)], .013, RUST, 6, caps=False))
    return join(*out)


# ---- oak beam ---------------------------------------------------------------

WOOD = 'SleeperNew'
# Rows of the sleeper texture, in its 1024 px: a worn top between the two chair
# marks, a dark side, and an end. The scale matches the real sleeper both ways.
TOP, SIDE, END = (292, 740, 592, 720), (110, 920, 482, 584), (965, 1018, 612, 700)


def grain(patch, a, b, flip=False):
    """Texture point: a runs along the patch 0..1, b from its lower edge up."""
    x0, x1, y0, y1 = patch
    return ((x0 + (x1 - x0) * a) / 1024, 1 - (y1 + (y0 - y1) * (1 - b if flip else b)) / 1024)


def timber(x0, x1, y0, y1, z0, z1, chamfer=0, face=None, caps=(True, True), under=True):
    """Squared timber lying along x. face(x, y) maps its front; the rest is dark."""
    c, out = chamfer, []
    span = lambda x: (x - x0) / 2.9 % 1.0001

    def strip(p, q, patch=None):
        ys = (0, min(1, np.hypot(q[0] - p[0], q[1] - p[1]) / .32))
        uv = [grain(SIDE, span(x), v) for v in ys for x in (x0, x1)] if patch is None else \
             [patch(x, y) for y in (p[0], q[0]) for x in (x0, x1)]
        # p to q runs up the front, or away from it along the top
        out.append(quad([(x0, *p), (x0, *q), (x1, *q), (x1, *p)][::-1], [uv[0], uv[2], uv[3], uv[1]][::-1]))

    face = face or (lambda x, y: grain(SIDE, span(x), (y - y0) / max(y1 - y0, .32)))
    strip((y0 + c, z1), (y1 - c, z1), face)
    strip((y1, z1 - c), (y1, z0))
    if under:
        strip((y0, z0), (y0, z1 - c))
    if c:
        strip((y1 - c, z1), (y1, z1 - c), face)
        strip((y0, z1 - c), (y0 + c, z1), face)
    ring = [(y0, z0), (y1, z0), (y1, z1 - c), (y1 - c, z1), (y0 + c, z1), (y0, z1 - c)]
    ring = [r for i, r in enumerate(ring) if r != ring[i - 1]]
    for x, sign, on in ((x0, -1, caps[0]), (x1, 1, caps[1])):
        if not on:
            continue
        for i in range(1, len(ring) - 1):
            tri = [ring[0], ring[i], ring[i + 1]]
            v = np.array([(x, *r, sign, 0, 0, *grain(END, (r[1] - z0) / (z1 - z0), (r[0] - y0) / (y1 - y0)))
                          for r in tri])
            n = np.cross(v[1, :3] - v[0, :3], v[2, :3] - v[0, :3])
            out.append((v if n[0] * sign > 0 else v[::-1])[None])
    return join(*out)


def oak_beam(level):
    """Full-width beam with a pocket for hook, chain and hose, on two packings."""
    x0, x1, y0, y1, z0, z1 = BEAM
    half, crown = POCKET
    face = lambda x, y: grain(TOP, 1 - abs(x) / x1, (y - y0) / (y1 - y0))
    c = .018 if level == 0 else 0
    if level > 1:
        parts = [timber(x0, 0, y0, y1, z0, z1, 0, face, (True, False)),
                 timber(0, x1, y0, y1, z0, z1, 0, face, (False, True))]
    else:
        parts = [timber(x0, -half, y0, y1, z0, z1, c, face), timber(half, x1, y0, y1, z0, z1, c, face),
                 timber(-half, 0, crown, y1, z0, z1, c, face, (False, False)),
                 timber(0, half, crown, y1, z0, z1, c, face, (False, False))]
    for side in (-1, 1):
        a, b = sorted((side * .56, side * 1.18))
        parts.append(timber(a, b, .885, 1.20, -.165, z0))
    bolts = []
    if level < 2:
        sides = 6
        for x in (-1.14, -.58, .58, 1.14):
            bolts.append(tube([(x, 1.08, z1 - .002), (x, 1.08, z1 + .010)], .050, RUST, 14 if level == 0 else 6))
            bolts.append(tube([(x, 1.08, z1 + .010), (x, 1.08, z1 + .034)], .030, STEEL, sides))
    return [(WOOD, join(*parts))] + ([(BODY, join(*bolts))] if bolts else [])


def beam_block():
    x0, x1, y0, y1, z0, z1 = BEAM
    half, crown = POCKET
    return join(timber(x0, -half, y0, y1, -.165, z1), timber(half, x1, y0, y1, -.165, z1),
                timber(-half, half, crown, y1, z0, z1))


# ---- distant model and helpers -------------------------------------------------

# ---- float gauge ------------------------------------------------------------

ROD = 'FloatRod'
ROD_LOW, ROD_HIGH, MARK = GLAND - STROKE - .06, GLAND + .20, .04


def upright(soup):
    """Stand a part modelled along z on end at the gauge."""
    out = soup.copy()
    for c in (0, 3):
        x, y, z = (soup[:, :, c + i].copy() for i in range(3))
        out[:, :, c], out[:, :, c + 1], out[:, :, c + 2] = x, z, -y
    out[:, :, 0] += GAUGE[0]
    out[:, :, 2] += GAUGE[1]
    return out


def gauge_rod(sides):
    """The striped stick, at empty: its black line rests on the gland."""
    tip = .012
    return upright(tube([(0, 0, ROD_LOW), (0, 0, ROD_HIGH - tip), (0, 0, ROD_HIGH), (0, 0, ROD_HIGH + .001)],
                        (.026, .026, .016, .0005), (0, .995, 0, 1), sides, caps=False))


def gauge_gland(sides):
    flange = upright(tube([(0, 0, DECK - .01), (0, 0, DECK + .016)], .095, RUST, sides))
    return join(flange, upright(tube([(0, 0, DECK + .016), (0, 0, GLAND)], .048, STEEL, sides)))


def rod_paint(path):
    """Worn red and white bands a quarter metre long under a black empty mark."""
    from PIL import Image, ImageFilter
    wide, high = 1024, 64
    rng = np.random.default_rng(282)

    def noise(w, h):
        small = Image.fromarray((rng.random((h, w)) * 255).astype('uint8'))
        return np.asarray(small.resize((wide, high), Image.BICUBIC), float)[..., None] / 255

    y = ROD_LOW + (ROD_HIGH - ROD_LOW) * (np.arange(wide) + .5) / wide
    red, white, black = (np.array(c, float) for c in ((158, 30, 24), (222, 216, 202), (16, 16, 17)))
    band = np.floor((GLAND - y) / .25).astype(int) % 2 == 0
    paint = np.where(band[:, None], white, red)
    paint[y >= GLAND] = black
    paint[y >= GLAND + MARK] = red
    out = np.broadcast_to(paint, (high, wide, 3)) * (.80 + .16 * noise(60, 8) + .10 * noise(300, 32))
    chips = (noise(220, 20) * .6 + noise(700, 60) * .4 > .70)
    out = np.where(chips, np.array((84, 70, 60)) * (.7 + .5 * noise(300, 32)), out)
    Image.fromarray(out.clip(0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(.6)).save(path)


def far_shell(stock):
    """LOD3 is one closed box; cut it level and close the top."""
    s = clip(clip(stock, (0, 0, 1), WALL_F), (0, 1, 0), 3.06)
    normal = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
    top = (normal[:, 1] > 0) & (s[:, :, 1].min(1) > 3.0)
    deck, plates = rebuild.atlas.deck, []
    cuts, src = np.linspace(-7.7, -.2, 15), EVEN
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        p, q = (src if i % 2 == 0 else src[::-1])
        plates.append(quad([(-1.5, 3.06, a), (-1.5, 3.06, b), (1.5, 3.06, b), (1.5, 3.06, a)],
                           [deck(-1.36, p), deck(-1.36, q), deck(1.36, q), deck(1.36, p)]))
    return join(s[~top], *plates)


def dedupe(soup):
    seen, keep = set(), []
    for i, tri in enumerate(np.round(soup[:, :, :3], 4)):
        key = tuple(map(tuple, tri))
        key = min(key, key[1:] + key[:1], key[2:] + key[:2])
        if key not in seen:
            seen.add(key)
            keep.append(i)
    return soup[keep]


def volume():
    """Plated tank volume, litres: bottom plate to deck, wall to wall."""
    return 1000 * 2 * 1.485 * (DECK - 1.09) * (WALL_F - WALL_R)


def save(name, parts):
    """parts: list of (material, soup). One submesh each, vertices welded."""
    verts, tris, base = [], {}, 0
    for i, (_, soup) in enumerate(parts):
        flat = np.round(soup.reshape(-1, 8), 5)
        unique, index = np.unique(flat, axis=0, return_inverse=True)
        verts.append(unique)
        tris[f't{i}'] = index.reshape(-1, 3) + base
        base += len(unique)
    v = np.concatenate(verts)
    n = v[:, 3:6] / np.maximum(np.linalg.norm(v[:, 3:6], axis=1), 1e-9)[:, None]
    np.savez(OUT / f'{name}.npz', p=v[:, :3], n=n, uv=v[:, 6:8], **tris)
    lo, hi = v[:, :3].min(0), v[:, :3].max(0)
    count = sum(map(len, tris.values()))
    print(f'{name:28s} {count:6d} tris  {lo.round(3)} .. {hi.round(3)}')
    return dict(name=name, file=f'{name}.npz', materials=[m for m, _ in parts], tris=count,
                min=lo.round(4).tolist(), max=hi.round(4).tolist())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stock = json.loads((STOCK / 'stock.json').read_text())
    by_path = {(m['path'], m['kind']): m for m in stock['meshes']}
    root = 'LocoS282B/LocoS282B_Body/'

    def mesh(path, kind='MeshFilter'):
        return load(by_path[path, kind]['file'])

    lod0 = mesh(root + 'LOD0/s282_tender')
    rebuild.atlas = Atlas(split_shell(components(lod0))[0])
    done = [
        save('body_LOD0', [(BODY, join(rebuild(lod0), gauge_gland(16)))]),
        save('body_LOD1', [(BODY, join(rebuild(mesh(root + 'LOD1/s282_tender_LOD1')), gauge_gland(6)))]),
        save('body_LOD2', [(BODY, rebuild(mesh(root + 'LOD2/s282_tender_LOD2'), straps=False))]),
        save('body_LOD3', [(BODY, far_shell(mesh(root + 'LOD3/s282_tender_LOD3')))])]
    # Separate, so the game can show the feed pipes only while water is on tap.
    done += [save(f'pipes_LOD{lod}', [(BODY, pipes(sides))]) for lod, sides in enumerate((12, 6, 4))]
    for lod, suffix in ((0, ''), (1, '_LOD1')):
        stems = mesh(f'{root}LOD{lod}/s282_tender_buffer_stems{suffix}')
        done.append(save(f'stems_LOD{lod}', [(BODY, stems)]))
        done.append(save(f'rails_LOD{lod}', [(BODY, railings(mesh(f'{root}LOD{lod}/s282_tender{suffix}')))]))
        # The handbrake column and its fixings, moved up to the new front wall.
        column = [c for c in components(mesh(f'{root}LOD{lod}/s282_tender_cab{suffix}'))
                  if bounds(c)[0][0] > -1.09 and bounds(c)[1][0] < -.81 and bounds(c)[0][1] > 1.3]
        column = join(*column)
        column[:, :, 2] += WALL_F + .23
        done.append(save(f'cab_LOD{lod}', [(CAB, column)]))
    done += [save(f'beam_LOD{lod}', oak_beam(lod)) for lod in range(3)]
    done += [save(f'gauge_LOD{lod}', [(ROD, gauge_rod(sides))]) for lod, sides in enumerate((12, 5))]
    rod_paint(OUT / 'FloatRod.png')
    for side in ('RL', 'RR'):
        head = mesh(f'LocoS282B/[buffers]/Buffer_{side}')
        done.append(save(f'Buffer_{side}', [(BODY, head)]))
    for kind, name in (('walkable', 'player'), ('items', 'items')):
        soup = mesh(f'LocoS282B/[colliders]/[{kind}]/MeshCollider', 'MeshCollider')
        done.append(save(f'collider_{kind}', [('', dedupe(join(rebuild(soup, straps=False), beam_block())))]))
        done.append(save(f'rails_{kind}', [('', dedupe(railings(soup)))]))
    litres = volume()
    print(f'plated volume {litres:.0f} L')
    (OUT / 'geometry.json').write_text(json.dumps(dict(
        meshes=done, volume=litres, frontCoupler=FRONT_COUPLER, rearCoupler=-8.423, beam=BEAM, mid=MID, stroke=STROKE,
        handbrakeShift=WALL_F + .23), indent=1))


if __name__ == '__main__':
    main()
