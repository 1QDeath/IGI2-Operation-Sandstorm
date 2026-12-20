"""ssf1122w.py - fix1122-world (owner review 11-22 of Sandstorm f1120_1), texture work that runs on the written build.

B4 (mark 24): the ending's Hind (L17's 720_01_1, textures 700_xx from location1/LEVEL7) carries the original's foreign roundel and
'Y80A-XW' / 'T-8WA' serials. In the build's own overlay bank (only that Hind and its gun use 700_xx here) the roundel becomes an
Iraqi flag (red / white / black, the green takbir), the boom serial the Iraqi air force's name in naskh, the nose serial a small flag
and an Arabic-Indic number. Texels measured on the 256 x 64 / 256 x 128 originals (work/fix1122w/hind/*.png).

    retex_hind(out_dir)          (build_sandstorm.py fix1122-world block, after the overlay is written)
"""
import os
import numpy as np

AF_NAME = 'القوة الجوية العراقية'      # Iraqi Air Force
TAKBIR = 'الله أكبر'
NUMBER = '٧٤٣'                         # 743 in Arabic-Indic digits


def _patch_fill(a, x0, y0, x1, y1, seed):
    """paint over a rectangle with the camouflage around it: the mean of the ring 3 px outside, the ring's own grain"""
    H, W = a.shape[:2]
    X0, Y0, X1, Y1 = max(x0 - 3, 0), max(y0 - 3, 0), min(x1 + 3, W), min(y1 + 3, H)
    ring = np.concatenate([a[Y0:y0, X0:X1].reshape(-1, 3), a[y1:Y1, X0:X1].reshape(-1, 3), a[y0:y1, X0:x0].reshape(-1, 3), a[y0:y1, x1:X1].reshape(-1, 3)])
    base = np.median(ring, 0)
    rng = np.random.default_rng(seed)
    g = 1.0 + 0.06 * rng.standard_normal((y1 - y0, x1 - x0, 1))
    # (a soft blend into the ring: rows nearest the top take more of the row just above)
    top, bot = a[max(y0 - 1, 0), x0:x1], a[min(y1, H - 1), x0:x1]
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    a[y0:y1, x0:x1] = (0.5 * (top[None] * (1 - t) + bot[None] * t) + 0.5 * base) * g


def _flag(w, h, ss=6):
    """an Iraqi flag (2003-2008 pattern: red / white / black, the green takbir on the white), w x h texels, supersampled"""
    from PIL import Image, ImageDraw
    import altex, ssposters as SP
    W, H = w * ss, h * ss
    im = Image.new('RGB', (W, H), SP.WHITE)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H // 3], fill=SP.RED)
    d.rectangle([0, 2 * H // 3, W, H], fill=SP.BLACK)
    SP._center(d, W // 2, H // 3 + H // 30, SP._ar(TAKBIR), SP.F_CALLIG, int(W * 0.8), max(8, H // 3), SP.GREEN)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255.0


def _text(w, h, text, rgb, ss=6, font=None):
    """dark stencil text on transparent, w x h texels -> (rgb, alpha)"""
    from PIL import Image, ImageDraw
    import ssposters as SP
    W, H = w * ss, h * ss
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    SP._center(d, W // 2, int(H * 0.08), SP._ar(text), font or SP.F_SIGN, int(W * 0.96), int(H * 0.86), 255)
    al = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255.0
    return np.tile(np.asarray(rgb, np.float32), (h, w, 1)), al


def _paste(a, x0, y0, rgb, al=None, weather=0.85):
    h, w = rgb.shape[:2]
    al = np.ones((h, w)) if al is None else al
    al = (al * weather)[..., None]
    a[y0:y0 + h, x0:x0 + w] = a[y0:y0 + h, x0:x0 + w] * (1 - al) + rgb * al


def boom(a):
    """700_06_1 (256 x 64): roundel ~x 26-40 y 36-48 and 'Y80A-XW' ~x 50-102 y 36-45 -> flag + the air force's name"""
    _patch_fill(a, 24, 34, 43, 50, 61)
    _patch_fill(a, 47, 34, 105, 47, 62)
    _paste(a, 24, 36, _flag(18, 12), weather=0.9)
    rgb, al = _text(58, 12, AF_NAME, (0.13, 0.13, 0.11))
    _paste(a, 46, 35, rgb, al, weather=0.95)
    return a


def nose(a):
    """700_01_1 (256 x 128): flag stripes ~x 68-84 y 102-107, 'T-8WA' ~x 68-122 y 108-120 -> small flag + 743"""
    _patch_fill(a, 66, 100, 86, 109, 63)
    _patch_fill(a, 66, 107, 124, 121, 64)
    _paste(a, 68, 100, _flag(15, 10), weather=0.9)
    rgb, al = _text(40, 13, NUMBER, (0.14, 0.14, 0.12))
    _paste(a, 74, 108, rgb, al, weather=0.95)
    return a


def retex_hind(out, log=print, preview=None):
    import ilff, altex
    p = os.path.join(out, 'overlay', 'textures', 'sandstorm.res')
    if not os.path.exists(p):
        log('fix1122 B4: no overlay texture bank'); return 0
    form, ch, hdr = ilff.read(open(p, 'rb').read())
    n = 0
    for tn, fn in (('700_06_1', boom), ('700_01_1', nose)):
        k = next((i for i, (t, d, a_) in enumerate(ch) if t == b'NAME' and d.rstrip(bytes(1)).lower() == ('LOCAL:textures/%s.tex' % tn).lower().encode()), None)
        if k is None:
            log('fix1122 B4: %s not in the overlay bank, left' % tn); continue
        b = ch[k + 1][1]
        rgb, al, _ = altex.read(b)
        new = fn(np.array(rgb, np.float32).copy())
        ch[k + 1] = (b'BODY', altex.write_like(b, new, al), ch[k + 1][2])
        if preview:
            from PIL import Image
            os.makedirs(preview, exist_ok=True)
            Image.fromarray((np.clip(new, 0, 1) * 255).astype('u1')).resize((new.shape[1] * 4, new.shape[0] * 4), Image.NEAREST).save(os.path.join(preview, tn + '.png'))
        n += 1
    tmp = p + '.f1122.tmp'
    open(tmp, 'wb').write(ilff.write(form, ch, hdr[1] or 4))
    os.replace(tmp, p)
    log('fix1122 B4: Hind markings re-painted in %d textures (Iraqi flag, %s, %s)' % (n, 'Iraqi Air Force', '743'))
    return n


if __name__ == '__main__':                 # preview from the originals: python -P tools/ssf1122w.py <out png dir>
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import prefab, altex
    from PIL import Image
    lv = prefab.Level(os.path.join(prefab.GAME, 'MISSIONS', 'location1', 'LEVEL7'))
    od = sys.argv[1]
    os.makedirs(od, exist_ok=True)
    for tn, fn in (('700_06_1', boom), ('700_01_1', nose)):
        rgb, al, _ = altex.read(lv.find_resource('LOCAL:textures/%s.tex' % tn, 'textures')[1])
        new = fn(np.array(rgb, np.float32).copy())
        Image.fromarray((np.clip(new, 0, 1) * 255).astype('u1')).resize((new.shape[1] * 4, new.shape[0] * 4), Image.NEAREST).save(os.path.join(od, tn + '.png'))
        print('preview', tn)
