"""ssr14 - Sandstorm round r14 (owner's 3rd Patch 1.4 play-test, 12-09). Small fixes that run last before m.write (new ids only) plus one
overlay step. SS_R14=0 turns every part off; each part has its own switch.

  buttons(ovl)  #6  'the elevator button text is Russian (ПУСК)': Patch 1.4 re-textures the map's switch 262_01_1 / 262_02_1 (GOG: two blank
                     blue screens, no text). Like the cameras (sscams.soft_models) the two meshes are copied under OWN names on OWN textures drawn from
                     the GOG texture with Arabic on the screens: alarm buttons (name has 'alarm') إنذار ('alarm'), every other switch (lift, doors,
                     shutter) تشغيل ('run / start', what ПУСК says). White Arabic on the blue screen. All five model slots (On, On pressed, Off,
                     Off pressed, Destroyed). SS_R14_BUTTONS=0 = the map's own
  apply(G)      #3  the admin ground floor alarm button (fix1123 W4) sat on the face of the lobby's crest panel; Patch 1.4's admin building has no
                     reception desk / crest panel (owner screenshot 6: empty hall), so it floated in the middle of the hall. It goes 3.19 m back along
                     its own facing onto the marble wall behind the panel (the wall with the portrait, poster 898), same height and facing: there on
                     every base. SS_R14_ALARMWALL=0 = as r13
                #4  'a sniper rifle lies on the fence at the top right of the building, nobody died there': GunPickup 'SS Dragunov admin top floor'
                     (ssrooms PIN_GUN: on the sniper room table, a table Patch 1.4's building does not have -> it lay at railing height). Removed.
                     SS_R14_NODRAG=0 keeps it
                #8  'the loot rooms give too little ammo, the Deagle comes with 7 bullets': a GunPickup gives the weapon type's own pickup ammo
                     (weapon.qvm, the same for every mission - not ours to change). Walking over a second pickup of a gun you carry adds its ammo,
                     so every loot gun gets copies on its own spot until it has AMMO_COPIES pickups (pistols PISTOL_COPIES): Deagle 7 -> 35.
                     SS_R14_AMMO=0 = as r13
"""
import math, os

ON = os.environ.get('SS_R14', '1') == '1'
BUTTONS = ON and os.environ.get('SS_R14_BUTTONS', '1') == '1'
ALARMWALL = ON and os.environ.get('SS_R14_ALARMWALL', '1') == '1'
NODRAG = ON and os.environ.get('SS_R14_NODRAG', '1') == '1'
AMMO = ON and os.environ.get('SS_R14_AMMO', '1') == '1'
M = 4096.0

LIFT_TEXT, ALARM_TEXT = 'تشغيل', 'إنذار'
BTN = {'lift': ('ss_btl1_1', 'ss_btl2_1', 'ssb_lift', LIFT_TEXT), 'alarm': ('ss_bta1_1', 'ss_bta2_1', 'ssb_alarm', ALARM_TEXT)}
BTN_LOD = {'ss_btl1_1': '262_01_1', 'ss_btl2_1': '262_02_1', 'ss_bta1_1': '262_01_1', 'ss_bta2_1': '262_02_1'}   # (-> sscams.CAM_LOD rows)
SCREENS = ((13, 50, 50, 77), (78, 49, 115, 77))           # px of the 128 px texture: the two blue screens (262_01_1 left, the lit one right)


def _draw(rgb, text):
    """white Arabic on both blue screens (drawn 8x, box-filtered down: legible at 128 px)"""
    import numpy as np
    from PIL import Image, ImageDraw
    import altex
    out = rgb.copy()
    S = 8
    for x0, y0, x1, y1 in SCREENS:
        w, h = (x1 - x0) * S, (y1 - y0) * S
        im = Image.new('L', (w, h), 0)
        dr = ImageDraw.Draw(im)
        shown, f, bb = altex._draw_line(dr, w, int(w * 0.08), int(w * 0.92), 0, text, int(h * 0.62), 255, True)
        dr.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), shown, font=f, fill=255)
        a = np.asarray(im, np.float32).reshape(y1 - y0, S, x1 - x0, S).mean((1, 3)) / 255.0
        col = np.array([0.93, 0.95, 0.90], np.float32)
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a[..., None]) + col * a[..., None]
    return out


def buttons(ovl, level='sandstorm'):
    if not BUTTONS:
        return
    import ilff, altex, mtp, prefab
    lv = prefab.Level(os.path.join(prefab.GAME, 'MISSIONS', 'multiplayer', 'sandstorm'))
    pm, pt, pmd = os.path.join(ovl, level + '.mtp'), os.path.join(ovl, 'textures', level + '.res'), os.path.join(ovl, 'models', level + '.res')
    m = mtp.read(pm)
    if 'ss_btl1_1' in m['VNAM']:
        print('ssr14: buttons already there'); return
    form, ch, hdr = ilff.read(open(pt, 'rb').read())
    mform, mch, mhdr = ilff.read(open(pmd, 'rb').read())
    src_tex = lv.find_vnam('262_01_1').entry('262_01_1')[1]
    assert src_tex == ['262_01_1'] and lv.find_vnam('262_02_1').entry('262_02_1')[1] == ['262_01_1'], src_tex
    b = lv.find_resource('LOCAL:textures/262_01_1.tex', 'textures')[1]
    rgb, al, _ = altex.read(b)
    for kind, (n1, n2, tex, text) in BTN.items():
        ch.append((b'NAME', ('LOCAL:textures/%s.tex' % tex).encode('latin1') + bytes(1), 4))
        ch.append((b'BODY', altex.write_like(b, _draw(rgb, text), al), 4))
        m['TEXF'].append(tex)
        m['GTT'].append([len(m['TEXF']) - 1, -1])
        gt = len(m['GTT']) - 1
        for src, nm in (('262_01_1', n1), ('262_02_1', n2)):
            mefn = lv.find_vnam(src).entry(src)[0]
            mch.append((b'NAME', ('LOCAL:models/%s.mef' % nm).encode('latin1') + bytes(1), 4))
            mch.append((b'BODY', lv.find_resource('LOCAL:models/%s.mef' % mefn, 'models')[1], 4))
            m['MODS'].append(nm)
            m['VNAM'].append(nm)
            m['INST'].append([len(m['MODS']) - 1, [gt]])
    for path, blob in ((pt, ilff.write(form, ch, hdr[1] or 4)), (pmd, ilff.write(mform, mch, mhdr[1] or 4)), (pm, mtp.write(m))):
        tmp = path + '.r14.tmp'
        open(tmp, 'wb').write(blob)
        os.replace(tmp, path)
    print('ssr14: own switch models %s on own textures (lift %r, alarm %r)' % (list(BTN_LOD), LIFT_TEXT, ALARM_TEXT))


def preview(path):
    """the two textures side by side, 4x (for the report)"""
    import numpy as np, prefab, altex
    from PIL import Image
    lv = prefab.Level(os.path.join(prefab.GAME, 'MISSIONS', 'multiplayer', 'sandstorm'))
    rgb = altex.read(lv.find_resource('LOCAL:textures/262_01_1.tex', 'textures')[1])[0]
    im = np.concatenate([_draw(rgb, t) for t in (LIFT_TEXT, ALARM_TEXT)], 1)
    Image.fromarray((np.clip(im, 0, 1) * 255).astype('uint8')).resize((im.shape[1] * 4, im.shape[0] * 4), Image.NEAREST).save(path)


GUNS_OFF = ('WEAPON_ID_MEDIPACK', 'WEAPON_ID_GRENADE', 'WEAPON_ID_FLASHBANG')
PISTOLS = ('WEAPON_ID_DESERTEAGLE', 'WEAPON_ID_MAKAROV', 'WEAPON_ID_GLOCK', 'WEAPON_ID_SOCOM', 'WEAPON_ID_SOCOM_SD', 'WEAPON_ID_COLT')
AMMO_COPIES, PISTOL_COPIES = 4, 5
ALARM_BACK = 3.19                                          # m: the crest panel face -> the marble wall face behind it, along the button's facing (r14 ray, render hall_cand)


# #1 seat: the wall plate gaps of the soft cameras measured on the DRAWN geometry (cutrender world, r14 build f1209_6x, scratch camgap.py): along the
#  camera's facing, + = the plate hangs off the wall (moves back onto it), - = in the wall (moves out); camera -> (x, y m where it was measured, gap m)
SEAT14 = {'SS feed camera missile': (236.0, 255.71, 0.070), 'SS feed camera lift room': (158.82, 232.9, 0.085), 2913: (159.14, 61.36, 0.052),
          3933: (85.80, 64.72, -0.039)}
SEAT_LEAVE = 0.005                                          # m left between plate and wall


def apply(G):
    if not ON:
        return
    from qast import lit
    m, T, nid = G['m'], G['T'], G['nid']
    v = G['v']
    out = []
    if os.environ.get('SS_R14_SEAT', '1') == '1':
        for i in m.find('SCamera'):
            a = m.byid[i].args
            key = str(lit(a[2])) or i
            if key not in SEAT14:
                continue
            x0, y0, gap = SEAT14[key]
            p = [float(lit(a[k])) for k in (3, 4)]; g = float(lit(a[6]))
            if math.hypot(p[0] / M - x0, p[1] / M - y0) > 0.03:
                print('ssr14 #1: WARNING camera %d %r not where its gap was measured (%.2f, %.2f): left' % (i, key, p[0] / M, p[1] / M)); continue
            d = gap - SEAT_LEAVE
            m.set(i, 3, p[0] + math.sin(g) * d * M); m.set(i, 4, p[1] - math.cos(g) * d * M)
            print('ssr14 #1: camera %d %r plate %+.3f m onto its wall' % (i, key, d))
    if BUTTONS:
        for i in m.find('Switch'):
            a = m.byid[i].args
            if str(lit(a[12])) != '262_01_1':
                continue
            kind = 'alarm' if 'alarm' in str(lit(a[2])).lower() else 'lift'   # (review r14 #2: door / shutter buttons are not alarms: they read تشغيل too)
            for k, md in ((12, BTN[kind][0]), (13, BTN[kind][1]), (14, BTN[kind][0]), (15, BTN[kind][1]), (16, BTN[kind][1])):   # (review r14 #1: On / On pressed /
                if str(lit(a[k])).lower() in ('262_01_1', '262_02_1'):            #  Off / Off pressed / Destroyed - every switch starts Off)
                    m.set(i, k, md)
            out.append((i, kind))
        print('ssr14 #6: switches on own models: %d run (lift / door / shutter), %d alarm' % (sum(k == 'lift' for i, k in out), sum(k == 'alarm' for i, k in out)))
    if ALARMWALL:
        for i in [i_ for i_ in m.find('Switch') if str(lit(m.byid[i_].args[2])) == 'SS alarm button (admin ground floor)']:
            p = [float(lit(m.byid[i].args[k])) for k in (3, 4, 5)]; g = float(lit(m.byid[i].args[8]))
            if math.hypot(p[0] / M - 55.14, p[1] / M - 237.17) > 0.05:
                print('ssr14 #3: WARNING alarm button %d is no longer on the crest panel (%.2f, %.2f): left' % (i, p[0] / M, p[1] / M)); continue
            f = (-math.sin(g), math.cos(g))                # (its facing = toward the lobby; the wall is behind it)
            m.set(i, 3, p[0] - f[0] * ALARM_BACK * M); m.set(i, 4, p[1] - f[1] * ALARM_BACK * M)
            print('ssr14 #3: alarm button %d onto the marble wall behind the panel: (%.2f, %.2f, %.2f)' % (i, p[0] / M - f[0] * ALARM_BACK, p[1] / M - f[1] * ALARM_BACK, p[2] / M))
    if NODRAG:
        gone = [i for i in m.find('GunPickup') if str(lit(m.byid[i].args[2])) == 'SS Dragunov admin top floor']
        for i in gone:
            m.remove(i)
        print('ssr14 #4: Dragunov pickup on the admin landing removed %s' % gone)
    if AMMO:
        import copy
        groups = {}
        for i in m.find('GunPickup'):
            a = m.byid[i].args
            w = str(lit(a[9]))
            if w in GUNS_OFF:
                continue
            nm = str(lit(a[2]))
            groups.setdefault((nm.rsplit(' ', 1)[0] if nm.split(' ')[-1].isdigit() else nm, w), []).append(i)
        added = []
        for (nm, w), ids in sorted(groups.items()):
            want = PISTOL_COPIES if w in PISTOLS else AMMO_COPIES
            src = m.byid[ids[0]]
            par = m.parent.get(ids[0])
            if par is None:
                continue
            for k in range(want - len(ids)):
                c = copy.deepcopy(src)
                c.args[0] = v(nid()); c.args[2] = v('%s ammo %d' % (str(lit(src.args[2])), k + 1))
                m.add_child(int(lit(par.args[0])), c)
                added.append(int(lit(c.args[0])))
            print('ssr14 #8: %-36s %-24s %d -> %d pickups' % (nm, w, len(ids), max(want, len(ids))))
        print('ssr14 #8: %d ammo copies added' % len(added))
