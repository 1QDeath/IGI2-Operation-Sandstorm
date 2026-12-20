"""recipe.py - make the add-on GitHub-clean (package worker 11-23): no game content in the package.

  res_recipe(path, index)  a .res the add-on needs (rebuilt level textures/models/sounds, language files, mission pictures) becomes a
                           RECIPE: every chunk whose bytes exist in the player's own game is a reference (game file + chunk name + md5);
                           only our own chunks are shipped (a .bin blob). Setup.exe rebuilds the .res from the player's files.
  gog_index()              md5 of every chunk body of every .res in the GOG game -> (file, chunk name)
  resolve(recipe, blob, root_of)   rebuild in Python (build-time proof, and the expected md5 on a patched game)
  exe_patch(gog_exe, new_exe)      our byte patches (runs + the added tail) so Setup.exe patches the PLAYER's igi2.exe
"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools'))
import ilff
PRE = r'C:\Users\1qdeath\Games\IGI2\_archive\app-backup-before-patch'
SMALL = 64                      # chunks below this size (names, path lists, tiny headers) are shipped as ours


def md5b(b):
    return hashlib.md5(b).hexdigest()


def pairs(path):
    """[(name or None, tag, data, align)] - a NAME chunk followed by its body counts as one named body"""
    form, ch, hdr = ilff.read(path)
    out, name = [], None
    for t, d, a in ch:
        out.append((name if t != b'NAME' else None, t, d, a))
        name = d.rstrip(b'\0').decode('latin1') if t == b'NAME' else None
    return form, hdr, out


_IDX = None


def gog_index():
    global _IDX
    if _IDX is None:
        _IDX = {}
        for root, dirs, files in sorted(os.walk(PRE)):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(root, f)
                with open(p, 'rb') as fh:                 # EVERY ILFF container of the game (.res, .mef, .tex, ... any extension)
                    if fh.read(4) != b'ILFF':
                        continue
                rel = os.path.relpath(p, PRE).replace(os.sep, '\\')
                try:
                    form, hdr, prs = pairs(p)
                except Exception:
                    continue
                for name, t, d, a in prs:
                    if name and len(d) >= SMALL:
                        lst = _IDX.setdefault(md5b(d), [])
                        if len(lst) < 6 and (rel, name) not in lst:
                            lst.append((rel, name))          # (v1.1: other places with the same bytes = alternative sources)
    return _IDX


_WHOLE = None


def gog_files():
    """md5 of every file of the GOG game -> its path (a mission file that IS a game file is copied from the player's game)"""
    global _WHOLE
    if _WHOLE is None:
        _WHOLE = {}
        for root, dirs, files in sorted(os.walk(PRE)):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(root, f)
                _WHOLE.setdefault(md5b(open(p, 'rb').read()), os.path.relpath(p, PRE).replace(os.sep, '\\'))
    return _WHOLE


def res_recipe(path, blob_path):
    raw = open(path, 'rb').read()
    form, hdr, prs = pairs(path)
    chs = [(t, d, a) for n, t, d, a in prs]
    pad = ilff.write(form, chs, align=hdr[1], pad_last=True) == raw
    assert pad or ilff.write(form, chs, align=hdr[1], pad_last=False) == raw, path
    idx = gog_index()
    rec = {'form': form.decode('latin1'), 'align': hdr[1], 'pad_last': pad, 'chunks': []}
    blob = bytearray()
    ref_bytes = 0
    for name, t, d, a in prs:
        h = md5b(d)
        if len(d) >= SMALL and h in idx:
            (rel, src), alts = idx[h][0], idx[h][1:]
            c = {'t': t.decode('latin1'), 'a': a, 'g': rel, 'n': src, 'm': h}
            if alts:
                c['alt'] = [list(x) for x in alts]
            rec['chunks'].append(c)
            ref_bytes += len(d)
        else:
            rec['chunks'].append({'t': t.decode('latin1'), 'a': a, 'o': len(blob), 'l': len(d)})
            blob += d
    open(blob_path, 'wb').write(bytes(blob))
    return rec, ref_bytes, len(blob)


_CACHE = {}


def _chunks_by_name(path):
    if path not in _CACHE:
        if len(_CACHE) > 6:
            _CACHE.clear()
        form, hdr, prs = pairs(path)
        _CACHE[path] = {n.lower(): d for n, t, d, a in prs if n}
    return _CACHE[path]


def add_fallbacks(rec, blob_path, raw_res, want):
    """v1.8: for every reference chunk whose (rel, chunk name) is in `want` (or whose name is), append the chunk's own bytes (taken from
    the built .res `raw_res`) to the recipe blob and record them as c['f'] = {'o', 'l'}: Setup uses them only when the player's game has
    no chunk of that name at all ("missing -> shipped fallback if present, else refuse"). Returns the number of bytes added."""
    form, hdr, prs = pairs(raw_res)
    blob = bytearray(open(blob_path, 'rb').read())
    added = 0
    for c, (name, t, d, a) in zip(rec['chunks'], prs):
        if 'g' not in c:
            continue
        if (c['g'], c['n']) in want or c['n'] in want or (name and name in want):
            assert md5b(d) == c['m'], (c['g'], c['n'])
            c['f'] = {'o': len(blob), 'l': len(d)}
            blob += d
            added += len(d)
    open(blob_path, 'wb').write(bytes(blob))
    return added


def resolve(rec, blob, root_of, stats=None):
    """rebuild the .res; root_of(rel) -> the player's file path. Returns (bytes, n chunks that differ from the GOG md5).
    v1.8: a chunk with a shipped fallback ('f') that the player's game lacks entirely comes from the blob (counted in stats['fallback'])"""
    chs, other = [], 0
    for c in rec['chunks']:
        if 'g' in c:
            # same order as Setup.exe: the same bytes at any known place first, then the same asset name (the player's version)
            cands = [(c['g'], c['n'])] + [tuple(x) for x in c.get('alt', [])]
            d = None
            for rel, nm in cands:
                p = root_of(rel)
                v = _chunks_by_name(p).get(nm.lower()) if os.path.exists(p) else None
                if v is not None and md5b(v) == c['m']:
                    d = v; break
            if d is None:
                for rel, nm in cands:
                    p = root_of(rel)
                    v = _chunks_by_name(p).get(nm.lower()) if os.path.exists(p) else None
                    if v is not None:
                        d = v; other += 1; break
            if d is None and 'f' in c:                      # v1.8: missing in the player's game -> our shipped fallback
                d = blob[c['f']['o']:c['f']['o'] + c['f']['l']]
                if stats is not None:
                    stats['fallback'] = stats.get('fallback', 0) + 1
            assert d is not None, (c['g'], c['n'])
        else:
            d = blob[c['o']:c['o'] + c['l']]
        chs.append((c['t'].encode('latin1'), d, c['a']))
    return ilff.write(rec['form'].encode('latin1'), chs, align=rec['align'], pad_last=rec['pad_last']), other


def exe_patch(gog_exe, new_exe):
    a = open(gog_exe, 'rb').read(); b = open(new_exe, 'rb').read()
    assert len(b) >= len(a)
    runs, i, L = [], 0, len(a)
    while i < L:
        if a[i] != b[i]:
            j = i
            while j < L and (a[j] != b[j] or any(a[k] != b[k] for k in range(j, min(j + 4, L)))):
                j += 1
            runs.append([i, b[i:j].hex()]); i = j
        else:
            i += 1
    return {'runs': runs, 'tail': b[L:].hex(), 'size': len(b), 'result_sha1': hashlib.sha1(b).hexdigest()}


# ---------------------------------------------------------------- v1.1: exe patch by CONTENT (any exe of the same build)
def pe_checksum(b, cs_off):
    """the standard PE checksum (16-bit one's complement sum with the checksum field taken as 0, plus the file length)"""
    s = 0
    n = len(b) // 2 * 2
    for i in range(0, n, 2):
        if cs_off <= i < cs_off + 4:
            continue
        s += b[i] | (b[i + 1] << 8)
        s = (s & 0xffff) + (s >> 16)
    if len(b) & 1:
        s += b[-1]; s = (s & 0xffff) + (s >> 16)
    s = (s & 0xffff) + (s >> 16)
    return (s + len(b)) & 0xffffffff


def exe_patch2(gog_exe, new_exe, known_exes):
    """runs WITH the GOG original bytes + the header fields that are recomputed for the player's exe"""
    import struct
    a = open(gog_exe, 'rb').read(); b = open(new_exe, 'rb').read()
    p = exe_patch(gog_exe, new_exe)
    for r in p['runs']:
        r.append(a[r[0]:r[0] + len(r[1]) // 2].hex())
    pe = struct.unpack_from('<I', a, 0x3c)[0]; opt = struct.unpack_from('<H', a, pe + 20)[0]
    ns_gog = struct.unpack_from('<H', a, pe + 6)[0]; ns_new = struct.unpack_from('<H', b, pe + 6)[0]
    sec0 = pe + 24 + opt
    p.update(pe=pe, opt=opt, gog_len=len(a), ns_gog=ns_gog, ns_new=ns_new,
             f_ns=pe + 6, f_char=pe + 0x16, f_soi=pe + 0x50, f_cs=pe + 0x58, f_salign=pe + 0x38,
             slots=[sec0 + 40 * ns_gog, sec0 + 40 * ns_new],
             known_cs=sorted({struct.unpack_from('<I', open(k, 'rb').read(), pe + 0x58)[0] for k in known_exes}),
             result_cs=struct.unpack_from('<I', b, pe + 0x58)[0], laa=0x20)
    return p


def apply_exe_patch2(src, p):
    """-> (patched bytes, None) or (None, reason): the Python twin of Setup.exe's PatchExe (proof + tests)"""
    import struct
    if len(src) != p['gog_len']:
        return None, 'size %d differs from the GOG build (%d)' % (len(src), p['gog_len'])
    pe = struct.unpack_from('<I', src, 0x3c)[0]
    if pe != p['pe'] or struct.unpack_from('<H', src, pe + 20)[0] != p['opt'] or struct.unpack_from('<H', src, pe + 6)[0] != p['ns_gog']:
        return None, 'PE header layout differs from the GOG build'
    rec = set()
    for o, n in ((p['f_ns'], 2), (p['f_char'], 2), (p['f_soi'], 4), (p['f_cs'], 4)):
        rec |= set(range(o, o + n))
    s0, s1 = p['slots']
    b = bytearray(src)
    for off, new, old in p['runs']:
        nb, ob = bytes.fromhex(new), bytes.fromhex(old)
        for k in range(len(nb)):
            o = off + k
            if o in rec:
                continue
            if s0 <= o < s1:                          # the two new section headers: the slot holds the GOG bytes or nothing
                if src[o] != ob[k] and src[o] != 0:
                    return None, 'section table slot at 0x%x is not free' % o
            elif src[o] != ob[k]:
                return None, 'byte 0x%x is 0x%02x, the patch expects 0x%02x' % (o, src[o], ob[k])
        b[off:off + len(nb)] = nb
    b += bytes.fromhex(p['tail'])
    struct.pack_into('<H', b, p['f_ns'], p['ns_new'])
    struct.pack_into('<H', b, p['f_char'], struct.unpack_from('<H', src, p['f_char'])[0] | p['laa'])
    salign = struct.unpack_from('<I', b, p['f_salign'])[0]
    top = 0
    sec0 = pe + 24 + p['opt']
    for k in range(p['ns_new']):
        vs, va = struct.unpack_from('<II', b, sec0 + 40 * k + 8)
        top = max(top, va + vs)
    struct.pack_into('<I', b, p['f_soi'], (top + salign - 1) // salign * salign)
    cs = struct.unpack_from('<I', src, p['f_cs'])[0]
    struct.pack_into('<I', b, p['f_cs'], p['result_cs'] if cs in p['known_cs'] else pe_checksum(b, p['f_cs']))
    return bytes(b), None


# ---------------------------------------------------------------- v1.8.1 (exe matrix 12-12): every igi2.exe family found on the owner's PC
# The payload's exe_patch (runs + tail) and apply_exe_patch2 are unchanged. plan_exe() picks WHICH bytes get that patch:
#   gog      the exe as it is (v1.8 behaviour)
#   overlay  only zero bytes appended past the GOG size: dropped (the player's file stays in the backup)
#   slot     5 sections and a tag in the free section-table slots (header padding, e.g. the no-CD "Myth / Deviance "): cleared
#   ours     an exe of OUR pipeline (section 6 = .aipool; Third Warhead v1.2 / standalone beta, every chain build, every release result):
#            the GOG bytes are written back at every offset our pipeline ever changed (run 'old' bytes + strip.extra); accepted only
#            when the stripped bytes are one of the known classes (strip.classes): exactly GOG a062e34b, or 2ae4a13d = the MPA exe
#            aa08d9e3 with SizeOfImage / CheckSum as our patch left them (so not byte-identical to aa08d9e3; its result e9cd8e4b differs
#            from patching aa08d9e3 directly, 5fb99e62, only in the PE checksum) - else refused
#   saved:<rel>  ours but changed further: an original saved next to the game (Third Warhead / earlier Sandstorm backups) that passes
# Refusals carry a family (ours-changed | overlay | site | size | layout) so Setup can say what to do.
# v1.8.2 (12-12): the CALLER enumerates the saved list (patch_check.saved_exes = Setup's SavedExeRels): SAVED_EXES, then every
#   _Sandstorm_originals\_Sandstorm_backup-*\files\igi2.exe (a foreign backup folder v1.8.2 moved aside / an older take-over's leftovers),
#   newest name first; _Sandstorm_backup\files\igi2.exe is left out only when OUR manifest has an igi2.exe file row (it is then our backup).
SAVED_EXES = [r'_ThirdWarhead_backup\files\igi2.exe', r'_Sandstorm_originals\igi2.exe', r'_Sandstorm_backup\files\igi2.exe']


def _pe_head(b, p):
    """(pe, opt, ns) when the PE header sits where the GOG build has it, else None"""
    import struct
    try:
        pe = struct.unpack_from('<I', b, 0x3c)[0]
        if pe != p['pe']:
            return None
        return pe, struct.unpack_from('<H', b, pe + 20)[0], struct.unpack_from('<H', b, pe + 6)[0]
    except struct.error:
        return None


def exe_is_ours(b, p):
    """an exe our pipeline wrote: section 6 is our .aipool (VirtualSize / RVA as every chain build has it), or a known sha1 of ours"""
    import struct
    s = p.get('strip') or {}
    if hashlib.sha1(b).hexdigest() in (s.get('known') or {}):
        return True
    o = s.get('ours')
    h = _pe_head(b, p)
    if not o or not h or h[1] != p['opt'] or h[2] <= o['index']:
        return False
    at = h[0] + 24 + h[1] + 40 * o['index']
    if at + 40 > len(b):
        return False
    return b[at:at + 8].rstrip(b'\0') == o['name'].encode('ascii') and struct.unpack_from('<II', b, at + 8) == (o['vsize'], o['rva'])


def exe_slot_padding(b, p):
    """True when b has the GOG layout (5 sections) and the two slots [s0, s1) past its section table hold something other than zero
    but are header padding: SizeOfHeaders >= s1, no section's raw data starts below s1, no data directory points into them"""
    import struct
    h = _pe_head(b, p)
    s0, s1 = p['slots']
    if not h or h[1] != p['opt'] or h[2] != p['ns_gog'] or len(b) < s1 or not any(b[s0:s1]):
        return False
    pe, opt, ns = h
    if struct.unpack_from('<I', b, pe + 0x54)[0] < s1:
        return False
    sec0 = pe + 24 + opt
    for k in range(ns):
        raw = struct.unpack_from('<I', b, sec0 + 40 * k + 20)[0]
        if raw and raw < s1:
            return False
    ndir = min(16, struct.unpack_from('<I', b, pe + 24 + 92)[0])
    for i in range(ndir):
        rva, size = struct.unpack_from('<II', b, pe + 24 + 96 + 8 * i)
        if size and rva < s1 and rva + size > s0:
            return False
    return True


def exe_zero_overlay(b, p):
    """True when b is longer than the GOG build only by zero bytes (no section's raw data and no certificate past the GOG size)"""
    import struct
    gl = p['gog_len']
    h = _pe_head(b, p)
    if len(b) <= gl or not h or h[1] != p['opt'] or h[2] != p['ns_gog'] or any(b[gl:]):
        return False
    pe, opt, ns = h
    sec0 = pe + 24 + opt
    for k in range(ns):
        rs, raw = struct.unpack_from('<II', b, sec0 + 40 * k + 16)
        if raw + rs > gl:
            return False
    ndir = struct.unpack_from('<I', b, pe + 24 + 92)[0]
    return ndir <= 4 or struct.unpack_from('<II', b, pe + 24 + 96 + 8 * 4) == (0, 0)


def exe_strip(b, p):
    """our old fixes out: the first gog_len bytes with the GOG bytes written back at every run site and every strip.extra site"""
    gl = p['gog_len']
    s = bytearray(b[:gl])
    for run in p['runs']:
        ob = bytes.fromhex(run[2]); s[run[0]:run[0] + len(ob)] = ob
    for off, old in (p.get('strip') or {}).get('extra', []):
        ob = bytes.fromhex(old); s[off:off + len(ob)] = ob
    return bytes(s)


def _family(src, p):
    out, why = apply_exe_patch2(src, p)
    if len(src) != p['gog_len']:
        return 'size'
    if why and why.startswith('PE header'):
        return 'layout'
    return 'site'


def plan_exe(src, p, saved=()):
    """the Python twin of Setup.exe's PlanExe -> dict(out=bytes|None, route, family, why, label, expect).
    saved = [(rel, bytes)] of the saved originals that exist, in Setup's order (the caller applies the _Sandstorm_backup rule and the
    v1.8.2 glob: patch_check.saved_exes)"""
    s = p.get('strip') or {}
    r = dict(out=None, route='', family='', why='', label=(s.get('known') or {}).get(hashlib.sha1(src).hexdigest(), ''), expect=None)
    out, why = apply_exe_patch2(src, p)
    if out is not None:
        return dict(r, out=out, route='gog')
    r['why'] = why
    if not s:
        return dict(r, family=_family(src, p))
    classes, gl, s0, s1 = s.get('classes') or {}, p['gog_len'], p['slots'][0], p['slots'][1]

    def expect_of(b):
        h = hashlib.sha1(b).hexdigest()
        if h in classes:
            return classes[h]['result']
        return None

    # 1. harmless differences (each only when the patch still refuses without it)
    prep, notes = src, []
    if exe_zero_overlay(prep, p):
        prep = prep[:gl]; notes.append('overlay')
        out, w = apply_exe_patch2(prep, p)
        if out is not None:
            return dict(r, out=out, route='overlay', expect=expect_of(prep))
    if exe_slot_padding(prep, p):
        prep = prep[:s0] + bytes(s1 - s0) + prep[s1:]; notes.append('slot')
        out, w = apply_exe_patch2(prep, p)
        if out is not None:
            return dict(r, out=out, route='+'.join(notes), expect=expect_of(prep))
    # 2. ours: back to the original bytes, only when the stripped bytes are a known class (strip.classes)
    if exe_is_ours(src, p) and len(src) >= gl:
        st = exe_strip(src, p)
        cls = classes.get(hashlib.sha1(st).hexdigest())
        if cls:
            out, w = apply_exe_patch2(st, p)
            if out is not None:
                return dict(r, out=out, route='ours', expect=cls['result'], label=r['label'] or cls['label'])
        for rel, b in saved:
            q = plan_exe(b, p)
            if q['out'] is not None:
                return dict(r, out=q['out'], route='saved:' + rel, expect=q['expect'])
        return dict(r, family='ours-changed',
                    why='an Operation Sandstorm / Third Warhead igi2.exe%s that was changed again after it was made: with its old fixes taken out it '
                        'is not an igi2.exe Setup knows' % (' (%s)' % r['label'] if r['label'] else ''))
    # 3. refused: which family
    if len(src) > gl:
        head = src[:gl]
        if exe_slot_padding(head, p):
            head = head[:s0] + bytes(s1 - s0) + head[s1:]
        if apply_exe_patch2(head, p)[0] is not None:
            return dict(r, family='overlay', why='%d bytes appended after the GOG build\'s %d bytes' % (len(src) - gl, gl))
    return dict(r, family=_family(src, p))


def strip_data(gog, p, union_ranges, known, originals, ours=None):
    """v1.8.1 build step (release2): the payload's exe_patch['strip'] for exe_patch p.
    gog = the GOG exe bytes; union_ranges = [[off, len]] every offset any exe of our pipeline ever changed (work/release/setup/v18/strip181.json);
    known = {sha1: label} of our exes; originals = [(label, bytes)] the exes a stripped exe may come back to (GOG first).
    extra = the union sites the runs do not cover, with the GOG bytes; classes = sha1(strip(patch(original))) -> label + the result sha1"""
    gl = p['gog_len']
    cov = set()
    for run in p['runs']:
        cov.update(range(run[0], run[0] + len(run[2]) // 2))
    extra = []
    for off, n in union_ranges:
        for o in range(off, off + n):
            if o >= gl or o in cov:
                continue
            if extra and extra[-1][0] + len(extra[-1][1]) // 2 == o:
                extra[-1][1] += '%02x' % gog[o]
            else:
                extra.append([o, '%02x' % gog[o]])
    st = {'v': 1, 'extra': extra, 'ours': ours or {'index': 5, 'name': '.aipool', 'vsize': 0x60000, 'rva': 0x8292000},
          'known': dict(known), 'classes': {}}
    p2 = dict(p, strip=st)
    for label, ob in originals:
        pt, why = apply_exe_patch2(ob, p)
        assert pt is not None, (label, why)
        assert exe_is_ours(pt, p2), label                       # a result of this patch is recognised as ours
        s = exe_strip(pt, p2)
        out, why = apply_exe_patch2(s, p)
        assert out is not None, (label, why)
        h = hashlib.sha1(s).hexdigest()
        if h in st['classes']:
            assert st['classes'][h]['result'] == hashlib.sha1(out).hexdigest(), label
            st['classes'][h]['label'] += ' / ' + label
        else:
            st['classes'][h] = {'label': label, 'result': hashlib.sha1(out).hexdigest()}
    return st
