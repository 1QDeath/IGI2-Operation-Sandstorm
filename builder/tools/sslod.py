"""sslod - 12-08 LOD-slot headroom on every game base (GOG, Patch 2024, Patch 1.4). Runs after ssprune / ssperf / ssportal on a
finished build dir:

    import sslod; sslod.apply(out)                 # builder, last of the overlay passes
    python -P tools/sslod.py <build dir> [--dry]   # report (and apply unless --dry) on any build

Why: the engine's LOD model table (MTP_atLODVirModel, 600 slots, 'Fatal error: MTP_nLODVirModel >= 600') takes ONE slot per distinct
model name that something asks for (MTP_GetLODVirModelExistsFn, decomp e/3/mtp.c; a name that no loaded MTP holds takes none).
A slot holds a whole LOD chain: MTP_CreateLODVirModel finds LOD 2..5 by bumping the last character of the FIRST name (x_1 -> x_2 ..).
A ModelLODSettings row asks for its model name too (h/2/lodsettings.c), so:
  A  a row on a LOD name (x_2..x_5 of a family whose x_1 exists) opens a SECOND slot holding the chain x_k.., which nothing draws: the
     placed objects ask for x_1 and get the x_1 slot, whose distances come from the x_1 row. Dropping such a row changes no pixel.
  B  a family that no file of the build names except lod.qvm (and the .mtp/.res banks) costs one slot through its row and is drawn by
     nothing: left-over unlit originals of the lit 'wi*' copies, masts / soldier meshes / skins the final pass replaced. The row and the
     family's VNAM/INST rows go (meshes and textures stay in the .res, like ssprune).
Patch 1.4 asks for exactly 10 more names than GOG at load (rig igi2-e7 lodnames, 12-08: 125_01_1 125_02_1 125_03_1 142_03_1 154_01_1
154_02_1 154_03_1 231_34_1 jones_hurt_1 jones_winter_1 = the new rows of its root lod.qvm; its extra ammo pickup models cost nothing more), so
the GOG peak of 595 died there (605). dbgrun DBG_LODNAMES=1 writes the live slot names (lodnames.txt) for checking.
'Named' (review 12-08): words of the SHIPPED / source file types only (.qvm .qsc .dat, overlay .txt; never reports such as *.json,
ssface.txt, sslod.txt, so a re-run after the gates decides the same), plus every ATTA name of (1) every animation clip the build names
(anims/<clip>.iff, 80-byte records: a clip attaches a prop to the hands, e.g. turn_wheel -> 515_04_1) and (2) every model in the banks
(models/*.mef, 72-byte records: sub-models), read from the game's COMMON banks, the MP common bank, the base level and the build's banks.
The cut list is written to <out>/sslod.txt (build root: install.py / release2 never ship it)."""
import glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import igiqvm, ilff, mtp
from igiqvm import Call

GAME = r'C:\Users\1qdeath\Games\IGI2\app'                                  # (joined below: on the node build hosts only the game root is a link)
BASE_LEVEL = os.path.join(GAME, 'MISSIONS', 'multiplayer', 'sandstorm')
GAME_BANKS = [os.path.join(GAME, 'COMMON', 'models', 'new.res'), os.path.join(GAME, 'COMMON', 'models', 'common.res'),
              os.path.join(GAME, 'MISSIONS', 'multiplayer', 'common', 'models', 'multiplayer.res')]
SCAN_EXT = ('.qvm', '.qsc', '.dat')                                             # shipped / source files that name models (+ overlay .txt)


def _scanned(out):
    """the build's shipped / source files (and the base level folder install.py copies under it), never lod.qvm, banks or reports"""
    lod = os.path.normcase(os.path.abspath(os.path.join(out, 'overlay', 'lod.qvm')))
    ovl = os.path.normcase(os.path.abspath(os.path.join(out, 'overlay'))) + os.sep
    files = glob.glob(os.path.join(out, '**', '*'), recursive=True) + glob.glob(os.path.join(BASE_LEVEL, '**', '*'), recursive=True)
    for f in sorted(files):
        a = os.path.normcase(os.path.abspath(f))
        if not os.path.isfile(f) or a == lod or os.path.getsize(f) > 50e6:
            continue
        if a.endswith(SCAN_EXT) or (a.endswith('.txt') and a.startswith(ovl)):
            yield f


def _atta(banks):
    """-> ({clip: {ATTA names}} of anims/*.iff (80-byte records), {ATTA names of every models/*.mef} (72-byte records)) of the banks"""
    clips, mefs = {}, set()
    for p in banks:
        for n, t, body in ilff.entries(ilff.read(open(p, 'rb').read())[1]):
            k = (n or '').lower().replace('local:', '/')
            if not k.endswith(('.iff', '.mef')) or body[:4] != b'ILFF':
                continue
            a = b''.join(c[1] for c in ilff.read(body)[1] if c[0] == b'ATTA')
            rec = 80 if '/anims/' in k else 72
            names = {a[i:i + 16].split(b'\0')[0].decode('latin1').lower() for i in range(0, len(a) - rec + 1, rec)} - {''}
            if '/anims/' in k:
                clips.setdefault(k.split('/')[-1][:-4], set()).update(names)
            elif names:
                mefs |= names
    return clips, mefs


def _named(out):
    """words of the scanned files, plus the ATTA names of the clips they name and of every model in the banks"""
    assert os.path.isfile(os.path.join(BASE_LEVEL, 'sandstorm.dat')), ('sslod: base level folder not found (its sandstorm.dat names models)', BASE_LEVEL)
    assert all(os.path.isfile(p) for p in GAME_BANKS[:2]), ('sslod: game COMMON model banks not found (clips attach props by ATTA)', GAME_BANKS[:2])
    text = b''
    for f in _scanned(out):
        text += b'\n' + open(f, 'rb').read().lower()
    words = {w.decode('latin1') for w in re.findall(rb'[a-z0-9_]+', text)}
    banks = [p for p in GAME_BANKS if os.path.isfile(p)] + glob.glob(os.path.join(BASE_LEVEL, 'models', '*.res')) + \
        glob.glob(os.path.join(out, 'overlay', 'models', '*.res'))
    clips, mefs = _atta(banks)
    att = mefs | {x for c, xs in clips.items() if c in words for x in xs}
    return words | att


def plan(out):
    pm, pl = os.path.join(out, 'overlay', 'sandstorm.mtp'), os.path.join(out, 'overlay', 'lod.qvm')
    m = mtp.read(pm)
    V = [v.lower() for v in m['VNAM']]
    Vs = set(V)
    ver, lst = igiqvm.decompile(open(pl, 'rb').read())
    rows = [str(c.args[3]).lower() for c in lst if isinstance(c, Call) and c.name == 'Task_New' and str(c.args[1]) == 'ModelLODSettings']
    named = _named(out)
    fam = lambda v: re.sub(r'_\d$', '', v)
    # A: rows on LOD names of a chain whose first name exists, that nothing else names
    a = sorted({r for r in rows if re.search(r'_[2-5]$', r) and fam(r) + '_1' in Vs and r in Vs and r not in named})
    # B: whole families named by nothing but lod.qvm (never the new soldiers' far LOD rows ssmXX_2.._5: they hang off ssmXX_1)
    fams = {}
    for v in V:
        fams.setdefault(fam(v), []).append(v)
    b = sorted(k for k, vs in fams.items() if k + '_1' in vs and k not in named and not any(v in named for v in vs)
               and any(r in rows for r in vs))
    return m, ver, lst, a, b, fams


def apply(out, log=print, dry=False):
    if os.environ.get('SS_LODSLOT', '1') == '0':
        log('sslod: off (SS_LODSLOT=0)'); return 0
    m, ver, lst, a, b, fams = plan(out)
    drop_rows = set(a) | {v for k in b for v in fams[k]}
    drop_vnam = {v for k in b for v in fams[k]}
    n_rows = sum(1 for c in lst if isinstance(c, Call) and c.name == 'Task_New' and str(c.args[1]) == 'ModelLODSettings')
    first0 = sum(1 for c in lst if isinstance(c, Call) and c.name == 'Task_New' and str(c.args[1]) == 'ModelLODSettings' and str(c.args[3]).lower() in drop_rows)
    log('sslod: A %d rows on LOD names (own slot, draws nothing): %s' % (len(a), ' '.join(a)))
    log('sslod: B %d families named by nothing but lod.qvm (%d VNAM rows): %s' % (len(b), len(drop_vnam), ' '.join(b)))
    log('sslod: %d of %d lod rows go -> %d LOD slots freed (one per row: each row asked for its own name)' % (first0, n_rows, first0))
    if dry or not drop_rows:
        return first0
    open(os.path.join(out, 'sslod.txt'), 'w').write('A %d rows on LOD names (own slot, draws nothing): %s\nB %d families named by nothing but lod.qvm (%d VNAM rows): %s\n'
                                                    'lod rows dropped %d of %d\nVNAM rows dropped: %s\n'
                                                    % (len(a), ' '.join(a), len(b), len(drop_vnam), ' '.join(b), first0, n_rows, ' '.join(sorted(drop_vnam))))
    pm, pl = os.path.join(out, 'overlay', 'sandstorm.mtp'), os.path.join(out, 'overlay', 'lod.qvm')
    lst2 = [c for c in lst if not (isinstance(c, Call) and c.name == 'Task_New' and str(c.args[1]) == 'ModelLODSettings' and str(c.args[3]).lower() in drop_rows)]
    data = igiqvm.compile_stmts(lst2, ver)
    assert len([c for c in igiqvm.decompile(data)[1] if isinstance(c, Call) and c.name == 'Task_New']) == len([c for c in lst2 if isinstance(c, Call) and c.name == 'Task_New'])
    keep = [i for i, n in enumerate(m['VNAM']) if n.lower() not in drop_vnam]
    n0 = len(m['VNAM'])
    m['VNAM'] = [m['VNAM'][i] for i in keep]
    m['INST'] = [m['INST'][i] for i in keep]
    open(pm + '.lod.tmp', 'wb').write(mtp.write(m)); os.replace(pm + '.lod.tmp', pm)
    open(pl + '.lod.tmp', 'wb').write(data); os.replace(pl + '.lod.tmp', pl)
    assert len(mtp.read(pm)['VNAM']) == n0 - len(drop_vnam)
    log('sslod: VNAM %d -> %d, lod rows %d -> %d' % (n0, len(m['VNAM']), n_rows, n_rows - first0))
    return first0


if __name__ == '__main__':
    apply(sys.argv[1], dry='--dry' in sys.argv)
