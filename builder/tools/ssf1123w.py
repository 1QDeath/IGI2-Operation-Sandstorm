"""ssf1123w.py - fix1123-world (owner review 11-23 of Sandstorm f1122_1), the parts that run on the WRITTEN build.

W1 (marks 1-4, 'inside the hill house soldiers vanish and come back as I turn; only thermal shows them'): the cause is the AI graph, not
the house. An AI soldier's portal sector is the sector of his graph node (decomp h/2/graph.c: Graph_* sets GraphNode.ptSectorQTask with the
GetSector query at the node, tolerance on, but a node flagged isTerrainNode gets NO sector; j/0/human/soldiertypes/humansoldier.c copies the
nearer node's sector to the soldier). The renderer (j/0/human/human.c, the human draw handler) draws a soldier with no sector, while the
camera is inside a building, only through that building's outside-portal rectangles, and skips that test with thermal on
(!isInfraEnabled). tools/navgen.py merges a floor that lies at the terrain's height into the terrain span (te = te or te'), so the hill
house's ground floor (13.28 m, the ground there) came out as 17 terrain nodes of graph 1 inside sector 3485:405_04_1 (and 25 in the admin
building 3977:410_19_1 on graph 2). graph_sectors() clears the terrain flag of every node that tools/sectorcheck.py's replay of the
engine query puts inside a building sector, in the written graphs/graph<N>.dat (positions, links and ids unchanged).

W8 (mark 21, 'the computer is far too dark'): brighten() lifts the baked .olm of the given ids to a target mean.

    graph_sectors(out_dir)               (build_sandstorm.py fix1123-world block 2, after the overlay is in the build)
    brighten(out_dir, ids, mean, cap)
"""
import glob, os, struct, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

K_TERRAIN = 0x214e00


def _records(d):
    """-> list of (offset of the value, key, type) of a graph .dat (tools/graph.py layout)"""
    assert d[:4] == b'\xcc\xdd\xee\xff'
    p, out = 4, []
    while p < len(d):
        assert d[p] == 4, p
        key = struct.unpack_from('<I', d, p + 1)[0]
        t = d[p + 7]
        p += 8
        if t == 9:
            n = d[p]; out.append((p, key, t)); p += 1 + n; continue
        out.append((p, key, t))
        p += {5: 4, 6: 4, 8: 24}[t]
    return out


def graph_sectors(out, log=print):
    import sectorcheck as sc
    label, stmts, lib = sc.open_level(out)
    mo = sc.Models(lib)
    bs = []
    for a, pt, pid in sc.iter_objects(stmts, ('Building',)):
        if not isinstance(sc._arg(a, 9), str):
            continue
        b = sc.Building(a[0], a[2], a[9], np.array(a[3:6], float), tuple(float(x) for x in a[6:9]), mo)
        if b.sectors:
            bs.append(b)
    total = {}
    for f in sorted(glob.glob(os.path.join(out, 'graphs', 'graph[0-9]*.dat'))):
        d = bytearray(open(f, 'rb').read())
        nodes, cur = [], None
        for off, key, t in _records(d):
            if t == 8:
                cur = [struct.unpack_from('<3d', d, off), None]; nodes.append(cur)
            elif key == K_TERRAIN and cur is not None:
                cur[1] = off
        ter = [n for n in nodes if n[1] is not None and struct.unpack_from('<i', d, n[1])[0] == 1]
        if not ter:
            continue
        P = np.array([n[0] for n in ter], float)
        k, vd, cl = sc.find_sector(bs, P, P, True)
        hit = {}
        for n, kk in zip(ter, k):
            if kk:
                struct.pack_into('<i', d, n[1], 0)
                hit[kk] = hit.get(kk, 0) + 1
        if hit:
            open(f, 'wb').write(bytes(d))
            total[os.path.basename(f)] = hit
    log('fix1123 W1: graph nodes inside a building sector no longer flagged terrain (the engine gives terrain nodes no sector): %s' % total)
    return total


def brighten(out, ids, mean=118.0, cap=2.4, log=print):
    import prefab
    path = os.path.join(out, 'overlay', 'lightmaps', 'lightmaps.res')
    R = prefab.Res(path)
    done = []
    for n in R.names():
        mm = prefab.LM_RE.match(n)
        if not mm or int(mm.group(1)) not in ids:
            continue
        j = R.index[n]
        b = bytearray(R.chunks[j][1]); w, h = struct.unpack_from('<HH', b, 108)
        q = np.frombuffer(bytes(b[112:112 + w * h * 4]), 'u1').reshape(-1, 4).astype(float)
        m0 = float(q[:, :3].mean())
        f = min(cap, mean / max(m0, 1.0))
        if f <= 1.0:
            continue
        q[:, :3] = np.clip(q[:, :3] * f, 0, 255)
        b[112:112 + w * h * 4] = np.round(q).astype('u1').tobytes()
        R.chunks[j] = (R.chunks[j][0], bytes(b), R.chunks[j][2])
        done.append('%s %.0f->%.0f' % (n.rsplit('/', 1)[1], m0, m0 * f))
    open(path, 'wb').write(R.data())
    log('fix1123 W8: lightmaps brightened: %s' % done)
    return done
