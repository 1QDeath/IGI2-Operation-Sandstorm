"""sscredits - Operation Sandstorm's OWN end credits: still shots on our own credit cards at the end of the mission's outro
(owner 12-08: never overwrite the original game credits or the Patch credits; ours must be a separate thing; (notes not published)
section 5 option A). Everything here is mission data: one new model + its own textures, cameras appended to the outro's CutScene.
No language file, no font of the game, no exe byte, no menu, no stock or Patch file is touched, so it is the same on GOG 1.3, our exe
chain, Patch 2024 and Patch 1.4.

  - the cards: ONE model 'ss_credits_1' (one LOD-table slot: the engine caps the table at 600, f1123b_8 uses 594) = four 4 x 2 m plates
    side by side on one black board, 640 m under the map (Sirocco's proven end card: tools/s5models.py endcard_tex / build_endcard,
    build_sirocco5.py 'SF end card'). Text is baked into the textures ss_credits_a..d (+ ss_credits_k black): Latin + the Arabic word
    as pixels (arabic_reshaper + bidi, tahomabd), so no game font or LANGUAGE res is involved. New unique names: no stock / HD-pack
    texture shares them.
  - the shots: per card a fixed camera CAM_M m in front of its plate, fade up 0.6 s, hold HOLD s, fade out 0.6 s; extra hold keys at the
    same spot keep the engine's 4-key camera spline from bending a fade toward the next card. They are appended to the outro CutScene
    AFTER its last key (the train pulls away, fade to black), so:
      * the outro's skip latch is unchanged: Esc during the cards ends the outro exactly as before (EditVariable 'CutScene Break Key
        (outro)': break key while the outro runs, or the CutScene finished);
      * LevelFlow Complete (= that latch) and the stats flow are unchanged; the level just ends ~19 s later when nobody presses Esc.
  - ids: place() runs as the last id-taking step before m.write (new ids only, nothing else shifts).

    import sscredits; sscredits.add_models(_SLIB)                      (before _SLIB.install)
    sscredits.place(m, nid, T, parent, CSO['cs'], (x, y), OK_[-1], atmos.cameras)   (last before m.write)
    python -P tools/sscredits.py <dir>      -> <dir>/ss_credits_a..d.png + cards.png (the four textures, offline look)
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

MODEL = 'ss_credits_1'
TEX = ('ss_credits_a', 'ss_credits_b', 'ss_credits_c', 'ss_credits_d')
BLACK = 'ss_credits_k'
W_M, H_M = 4.0, 2.0                    # plate size (m): 2:1 like the 1024 x 512 texture, so nothing is stretched
XS = (-15.0, -5.0, 5.0, 15.0)          # plate centres along the strip (m): 10 m apart, a neighbour is never in a 4 m-away lens
BOARD = (-21.0, -0.4, -4.0, 21.0, 0.0, 6.0)   # the black board behind the plates (x0 y0 z0 x1 y1 z1, m): fills every lens
DEPTH_M = -640.0                       # under the map (Sirocco's end card: the same depth)
CAM_M = 2.4                            # lens distance in front of a plate (owner: fixed, close, < 10 m). Rig f1208cr (f1208_1, 4.2 m, fov 1.0,
                                       #  letterboxed 16:9 frame): the plate filled 40 % of the width / 46 % of the picture height, the small
                                       #  lines ~8 px at 960 x 540 -> 2.4 m = ~70 % / ~80 %, the text block stays inside the frame (SAFE rows)
FOV = 1.0
FADE, HOLD, PAD = 0.6, 3.4, 0.1        # per card 0.1 + 0.6 + 3.4 + 0.6 + 0.1 = 4.8 s
TW, TH = 1024, 512
SAFE = (60, 452)                       # texture rows that stay in frame even with the cutscene letterbox on a 16:9 screen
# (review 12-08 #3) the cards' own neutral cutscene light: every card key reads 'Time of day' TOD = one new GlobalLightKeyframe +
#  DirlightKeyframe pair (atmos.cutscene_light, L36's 'Light for indoors cutscenes' pattern). Rig f1208cr without it: the level's dusty
#  light (amb .42/.33/.24 + sun .58/.38/.18, the up-normal plate takes it in full) drew the white (236,232,222) as (221,169,116).
#  amb + front = 1.0 per channel = the texture as painted; no fog (the strip is 640 m under the map anyway). Sandstorm uses Time 1000
#  ('SS HQ look'); place() asserts TOD is free.
TOD = 1300.0
LIGHT = dict(amb=(0.8, 0.8, 0.8), front=(0.2, 0.2, 0.2), back=(0.0, 0.0, 0.0), fog=(0.0, 0.0, 0.0), dens=0.0)

# house look of work/release/endscreen/congratulations.jpg (work/sirocco5/endscreen/make_endscreen.py): near-black blue, a warm glow low,
# white bold title with letter spacing, the gold Arabic word, small spaced gold / grey credit lines
WHITE, GOLD, AR_GOLD, GREY, RULE = (236, 232, 222), (200, 165, 95), (222, 170, 70), (170, 160, 140), (140, 116, 60)
_F = 'C:' + chr(92) + 'Windows' + chr(92) + 'Fonts' + chr(92)   # (the literal path: node14's nbremote maps exactly these names)
LATIN, ARABIC = 'arialbd.ttf', 'tahomabd.ttf'
# card lines: (kind, text, pt, colour, letter spacing px); kind 'rule' = a gold line, 'gap' = space (pt = px)
CARDS = (
    [('t', 'OPERATION', 34, GOLD, 12), ('gap', '', 10, None, 0), ('t', 'SANDSTORM', 104, WHITE, 6), ('rule', '', 0, RULE, 0),
     ('t', 'A MISSION BY 1QDEATH', 38, GOLD, 5)],
    [('t', 'DISCORD', 32, GOLD, 10), ('gap', '', 4, None, 0), ('t', '1QDeath', 74, WHITE, 2), ('gap', '', 34, None, 0),
     ('t', 'GITHUB', 32, GOLD, 10), ('gap', '', 4, None, 0), ('t', 'github.com/1QDeath', 64, WHITE, 1)],
    [('t', 'SPECIAL THANKS', 30, GOLD, 10), ('gap', '', 8, None, 0), ('t', 'PATCH MODDING TEAM', 60, WHITE, 3),
     ('gap', '', 2, None, 0), ('t', 'patchmods.com', 32, GREY, 2), ('rule', '', 0, RULE, 0),
     ('t', 'I.G.I.-2: COVERT STRIKE', 42, WHITE, 3), ('gap', '', 2, None, 0),
     ('t', '© INNERLOOP STUDIOS / CODEMASTERS', 30, GREY, 3)],
    [('t', 'TO BE CONTINUED', 92, WHITE, 4), ('gap', '', 22, None, 0), ('ar', 'يتبع', 84, AR_GOLD, 0)],
)


def _font(name, pt):
    from PIL import ImageFont
    p = _F + name
    if not os.path.exists(p):                              # (never fall back to PIL's bitmap font: a card would ship unreadable)
        raise FileNotFoundError('sscredits: font %s missing' % p)
    return ImageFont.truetype(p, pt)


def _ar(text):
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(text))


def card_image(i, scale=2):
    """card i (0..3) -> PIL RGB image TW x TH (drawn at `scale` x, then downsampled: clean edges)"""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = TW * scale, TH * scale
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = yy / h
    sky = np.stack([6 + 10 * t ** 2, 8 + 4 * t ** 2, 16 - 4 * t ** 2], -1)               # near-black blue, a touch warmer low
    gx, gy = (xx - w * 0.5) / (w * 0.42), (yy - h * 1.05) / (h * 0.42)
    glow = np.exp(-(gx * gx + gy * gy))[..., None] * np.array([70.0, 26.0, 4.0])         # the warm glow under the bottom edge
    vx, vy = (xx - w / 2) / (w * 0.62), (yy - h / 2) / (h * 0.70)
    vig = np.clip(1.15 - 0.55 * (vx * vx + vy * vy), 0.35, 1.0)[..., None]
    img = Image.fromarray(np.clip((sky + glow) * vig, 0, 255).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(img)
    lines = CARDS[i]
    S = scale

    def measure(kind, text, pt, sp):
        if kind == 'gap':
            return None, 0, pt * S
        if kind == 'rule':
            return None, 0, 30 * S
        f = _font(ARABIC if kind == 'ar' else LATIN, pt * S)
        s = _ar(text) if kind == 'ar' else text
        bb = d.textbbox((0, 0), s, font=f)
        ref = bb if kind == 'ar' else d.textbbox((0, 0), 'HQgjy', font=f)   # (one line box per size: caps, descenders, the same leading)
        bb = (bb[0], ref[1], bb[2], ref[3])
        width = (sum(d.textlength(c, font=f) for c in s) + sp * S * (len(s) - 1)) if sp else (bb[2] - bb[0])
        return (f, s, bb), width, int((ref[3] - ref[1]) * 1.12)

    m_ = [measure(k, tx, pt, sp) for k, tx, pt, c, sp in lines]
    for (k, tx, pt, c, sp), (fi, wd, ht) in zip(lines, m_):
        assert wd <= (TW - 96) * S, ('sscredits: card %d line %r is %d px wide (max %d)' % (i, tx, wd / S, TW - 96))
    total = sum(ht for fi, wd, ht in m_)
    y = (h - total) / 2
    assert y >= SAFE[0] * S and y + total <= SAFE[1] * S, ('sscredits: card %d block %.0f..%.0f px leaves the safe band %s' % (i, y / S, (y + total) / S, SAFE))
    for (k, tx, pt, c, sp), (fi, wd, ht) in zip(lines, m_):
        if k == 'rule':
            ry = y + ht / 2
            d.line([(w / 2 - 170 * S, ry), (w / 2 + 170 * S, ry)], fill=c, width=3 * S)
        elif k in ('t', 'ar'):
            f, s, bb = fi
            x, top = (w - wd) / 2, y - bb[1]
            for dx, dy, col in ((2 * S, 2 * S, (0, 0, 0)), (0, 0, c)):                    # (the end picture's drop shadow)
                if sp:
                    cx = x
                    for ch in s:
                        d.text((cx + dx, top + dy), ch, font=f, fill=col)
                        cx += d.textlength(ch, font=f) + sp * S
                else:
                    d.text((x - bb[0] + dx, top + dy), s, font=f, fill=col)
        y += ht
    return img.resize((TW, TH), Image.LANCZOS)


def card_tex(i):
    """card i -> float RGBA (TH, TW, 4) for modelkit; a fixed dither so the 16-bit A1R5G5B5 texture shows no bands in the dark sky"""
    a = np.asarray(card_image(i), np.float32) / 255.0
    rng = np.random.default_rng(1208 + i)
    a = np.clip(a + (rng.random(a.shape[:2], np.float32)[..., None] - 0.5) / 31.0, 0.0, 1.0)
    return np.dstack([a, np.ones((TH, TW), np.float32)])


def build_strip():
    """the four plates (origin = the board's front face centre at plate foot height; plates face +y) + the black board behind them"""
    import biprefabs as BP
    import modelkit as MK
    groups = []
    for k, x in enumerate(XS):
        p = MK.panel((x, 0.03, H_M / 2), (-1, 0, 0), (0, 0, 1), W_M, H_M)
        p = (p[0], p[1], np.tile((0.0, 0.0, 1.0), (len(p[0]), 1)), p[3])   # (s5models: every normal up takes the full sky light, else it draws near black)
        groups.append((k, [p]))
    board = BP.box_m(*BOARD)
    groups.append((len(XS), [board]))
    return MK.model(groups, [board])


def provenance():
    """(review 12-08 #7) the card textures are rendered at build time: one build-log line with what they depend on (font file
    hashes, PIL / arabic_reshaper / python-bidi / numpy versions, + the md5 of each card texture once rendered), so a changed
    sandstorm.res on another host can be traced. pf_build keeps only the builder's last 3 output lines: the builder stores this
    string in the build's meta.json ('sscredits')"""
    import hashlib
    from importlib import metadata
    out = []
    for f in (LATIN, ARABIC):
        p = _F + f
        out.append('%s=%s' % (f, hashlib.sha1(open(p, 'rb').read()).hexdigest()[:12] if os.path.exists(p) else 'MISSING'))
    for pk in ('pillow', 'arabic-reshaper', 'python-bidi', 'numpy'):
        try:
            out.append('%s=%s' % (pk, metadata.version(pk)))
        except Exception:
            out.append('%s=?' % pk)
    out += ['%s=%s' % kv for kv in sorted(_TEX_MD5.items())]
    return ' '.join(out)


_TEX_MD5 = {}


def _tex_logged(k):
    import hashlib
    a = card_tex(k)
    _TEX_MD5[TEX[k]] = hashlib.md5(np.ascontiguousarray(a, np.float32).tobytes()).hexdigest()[:12]
    print('sscredits: texture %s md5 %s' % (TEX[k], hashlib.md5(np.ascontiguousarray(a, np.float32).tobytes()).hexdigest()[:12]))
    return a


def add_models(lib):
    print('sscredits: card inputs %s' % provenance())
    for k, tn in enumerate(TEX):
        lib.texture(tn, (lambda k_: (lambda: _tex_logged(k_)))(k))
    lib.texture(BLACK, lambda: np.dstack([np.full((16, 16, 3), 0.02, np.float32), np.ones((16, 16), np.float32)]))
    lib.add(MODEL, build_strip, list(TEX) + [BLACK], lod_like='406_68_1')
    return (MODEL,)


def keys(origin, last_key, tod=-1.0):
    """camera keys (tools/cutscene.key dicts) for the four cards; origin = the strip's world position (units); last_key = the outro's
    last key (a black hold at the end of its fade): one extra black hold there first, so the outro's own fade keeps its spline.
    tod = the cards' cutscene light Time (-1 = the level's light); the black bridge key carries it too, so the switch is on black"""
    import cutscene as CS
    M = CS.M
    blk, nrm = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
    k_ = lambda p, t, d, sm, col: dict(CS.key(p, t, d, sm, fov=FOV, filt=CS.BAND, color=col, noise=0.0), indoor=True, tod=float(tod))
    out = [dict(CS.key(last_key['pos'], last_key['tgt'], 0.05, False, fov=last_key['fov'], filt=CS.BAND, color=blk, noise=0.0), indoor=True,
                tod=float(tod))]
    for x in XS:
        tgt = (origin[0] + x * M, origin[1], origin[2] + H_M / 2 * M)
        cam = (tgt[0], origin[1] + CAM_M * M, tgt[2])
        out += [k_(cam, tgt, PAD, False, blk),             # black, same spot: the fade's spline has no outside neighbour
                k_(cam, tgt, FADE, True, blk),             # fade up
                k_(cam, tgt, HOLD, False, nrm),            # the card
                k_(cam, tgt, FADE, True, nrm),             # fade out
                k_(cam, tgt, PAD, False, blk),
                k_(cam, tgt, 0.0, False, blk)]
    return out


def place(m, nid, T, parent, outro_cs, xy, last_key, cameras, light=True):
    """the strip under (xy) and its shots appended to CutScene outro_cs after its last key `last_key` (the builder's OK_[-1]);
    cameras = atmos.cameras (the builder's own EditCamera writer); light = the cards' own neutral cutscene light (TOD, LIGHT).
    -> (strip id, seconds added, n keys, first camera id)"""
    import cutscene as CS
    from qast import lit
    from igiqvm import Call, Str, Flt, Neg
    M = CS.M
    origin = (float(xy[0]), float(xy[1]), DEPTH_M * M)
    sid = nid()
    m.add_child(parent, T(sid, 'EditRigidObj', 'SS end credits cards', *origin, 0.0, 0.0, 0.0, MODEL, 5, False, False))
    cs = m.byid[outro_cs]
    cams = [a for a in cs.args if isinstance(a, Call) and a.name == 'Task_New' and str(lit(a.args[1])) == 'EditCamera']
    assert cams, ('sscredits: outro CutScene %d has no EditCamera' % outro_cs)
    la = cams[-1].args
    got = tuple(float(lit(la[j])) for j in (3, 4, 5))
    assert max(abs(g - float(c)) for g, c in zip(got, last_key['pos'])) < 1.0, ('sscredits: last_key is not the last camera of the outro', got, last_key['pos'])
    assert float(lit(la[10])) == 0.0 and not last_key['smooth'], ('sscredits: the outro does not end on an end pose', lit(la[10]))
    tod = -1.0
    if light:
        import atmos as AT
        e = AT.env(m)
        used = sorted(set([float(m.arg(i, AT.GLK_TIME)) for i in e['GlobalLightKeyframe']] +
                          [float(m.arg(i, AT.DLK_TIME)) for i in e['DirlightKeyframe']]))
        assert TOD not in used, ('sscredits: light Time %g is taken' % TOD, used)
        made = AT.cutscene_light(m, nid, TOD, None, **LIGHT)
        assert len(made) == 2, made
        print('sscredits: card light keyframes %s at Time %g (%s)' % (made, TOD, LIGHT))
        tod = TOD
    ks = keys(origin, last_key, tod)
    new = cameras(nid, ks)
    assert all(float(lit(t_.args[16])) == tod for t_ in new), ('sscredits: EditCamera Time of day not written', tod)
    prev = float(lit(la[8]))                               # (the camera spline reads 4 keys across cuts: unwrap the yaw against the outro's
    for t_ in new:                                         #  last key, or its closing fade would swing round by 2 pi)
        t_.args[2] = Str('SS credits')
        g = float(lit(t_.args[8]))
        g += 2 * math.pi * round((prev - g) / (2 * math.pi))
        t_.args[8] = Neg(Flt(-round(g, 6))) if g < 0 else Flt(round(g, 6))
        prev = g
    cs.args.extend(new)
    m.reindex()
    return sid, sum(k['dur'] for k in ks), len(new), int(lit(new[0].args[0]))


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    os.makedirs(out, exist_ok=True)
    from PIL import Image
    ims = []
    for i, tn in enumerate(TEX):
        a = card_tex(i)
        q = (np.rint(a[..., :3] * 31) / 31 * 255).astype(np.uint8)        # (what the 16-bit texture keeps)
        im = Image.fromarray(q, 'RGB')
        im.save(os.path.join(out, tn + '.png'))
        ims.append(im)
    sheet = Image.new('RGB', (TW, TH * 4 + 24), (40, 40, 40))
    for i, im in enumerate(ims):
        sheet.paste(im, (0, i * (TH + 8)))
    sheet.save(os.path.join(out, 'cards.png'))
    print('sscredits: wrote %d cards + cards.png to %s' % (len(ims), out))
