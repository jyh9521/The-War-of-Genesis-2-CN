"""Patch the five text-drawing executables so that double-byte text is drawn
from a full-glyph 16x16 font instead of composing Korean Johab jamo.

Text encoding after the patch: GB2312 (EUC-CN), lead 0xA1-0xF7, trail 0xA1-0xFE.
Glyph index = (lead-0xA1)*94 + (trail-0xA1); out-of-range codes draw glyph 0
(the full-width space).  The font file keeps the original name NEWHAN.FNT.

Each profile pins the input SHA-256 and the original bytes at every patch site;
any mismatch aborts before writing.

Usage: patch_exe.py <original_dir> <output_dir>
"""
import hashlib, os, struct, sys
import keystone

sys.path.insert(0, os.path.dirname(__file__))
from le import LE
import patch_ui

FONT_GLYPHS = 87 * 94
FONT_SIZE = FONT_GLYPHS * 32          # 0x3FE40 bytes

PROFILES = {
    'CHP.EXE': dict(
        sha256='2ade6631a920842cfd71c8247ff80fa5df4b08626f0d251f80da901f5b627889',
        entry=0x2d074, entry_orig='31c06689c801f08a38', str_reg='esi',
        join=0x2d14a, join_orig='05b4270c00c1e205bb20000000', join_kind='eax',
        skip=0x2d163, skip_to=0x2d1d6, skip_orig='8a5c2418',
        font_fix=[0x2cd22, 0x2d14b], old_cho=0x1127b4,
        reads=[(0x2cd31, 0x1400), (0x2cd42, 0xb00), (0x2cd53, 0xe00)]),
    'PACK.EXE': dict(
        sha256='4b65d45f77ad49f366e15d5a407609f63fbb71a7c771ac52f9016e9fc5aaa874',
        entry=0x2c42b, entry_orig='31c06689c801f08a38', str_reg='esi',
        join=0x2c501, join_orig='053c031500c1e205bb20000000', join_kind='eax',
        skip=0x2c51a, skip_to=0x2c58d, skip_orig='8a5c2418',
        font_fix=[0x2c113, 0x2c502], old_cho=0x1a033c,
        reads=[(0x2c122, 0x1400), (0x2c133, 0xb00), (0x2c144, 0xe00)]),
    'COMBATII.EXE': dict(
        sha256='3e693d2128a806295e12cc72a659991fefbf8dc55b01ab02e85346e850988ace',
        entry=0x5dd78, entry_orig='31c06689c88a24288a', str_reg='ebp',
        join=0x5de3a, join_orig='81c2f8380b00', join_kind='edx',
        skip=0x5de59, skip_to=0x5debb, skip_orig='8a7c2410',
        font_fix=[0x5da5a, 0x5de3c], old_cho=0x1238f8,
        reads=[(0x5da49, 0x1400), (0x5da65, 0xb00), (0x5da76, 0xe00)]),
    'SNDSETUP.EXE': dict(
        sha256='881ef52b010ac67963cd9530e01889dd5e25ee5ff452aea084f843872d7e5f03',
        entry=0x141a5, entry_orig='31c06689c88a24288a', str_reg='ebp',
        join=0x14267, join_orig='81c244f20100', join_kind='edx',
        skip=0x14286, skip_to=0x142e8, skip_orig='8a7c2410',
        font_fix=[0x13e87, 0x14269], old_cho=0x3f244,
        reads=[(0x13e76, 0x1400), (0x13e92, 0xb00), (0x13ea3, 0xe00)]),
    'TTL.EXE': dict(
        sha256='b604c62e945cd1287f44476de4ac10ab6ef8200d1d4e8aa0ed1c8515512217f8',
        entry=0x151bb, entry_orig='31c06689c88a24288a', str_reg='ebp',
        join=0x1527d, join_orig='81c200ac0100', join_kind='edx',
        skip=0x1529c, skip_to=0x152fe, skip_orig='8a7c2410',
        font_fix=[0x14e9d, 0x1527f], old_cho=0x3ac00,
        reads=[(0x14e8c, 0x1400), (0x14ea8, 0xb00), (0x14eb9, 0xe00)]),
}

# Development checks left in the retail game: each prints a debug line and waits
# for a key.  The je that skips the check becomes a jmp to the same target.
DEBUG_STOPS = {
    'COMBATII.EXE': [
        (0x29181, '7430', 'eb30'),    # the unit already has a weapon attribute
        (0x11d7a, '7413', 'eb13'),    # a unit slot is still in use when a battle loads
    ],
}

# The FLIC player waits with a delay routine (eax = milliseconds) that counts
# the memory-refresh bit of port 61h, 32.768 periods per millisecond.  Emulators
# toggle that bit on every read, so the delay is many times too short.  The new
# body times the wait with channel 2 of the 1.193182 MHz timer, speaker off.
FLI_DELAY = {
    'TTL.EXE': (0x1a4af, 0x1a4ea,
                '535289c2c1e20fbbe803000089d0c1fa1ff7fb89c2eb1db861000000e85a1e0000'
                'a81075f2b861000000e84c1e0000a81074f24a85d27fdf5a5bc3'),
}
DELAY_CODE = """
    push ebx
    push ecx
    push edx
    imul ecx, eax, 1193
    in al, 0x61
    and al, 0xfc
    or al, 1
    out 0x61, al
    mov al, 0xb4
    out 0x43, al
    xor ebx, ebx
    mov al, bl
    out 0x42, al
    out 0x42, al
poll:
    mov al, 0x80
    out 0x43, al
    in al, 0x42
    mov dl, al
    in al, 0x42
    mov dh, al
    xchg ebx, edx
    sub edx, ebx
    movzx edx, dx
    sub ecx, edx
    jg poll
    pop edx
    pop ecx
    pop ebx
    ret
"""

ks = keystone.Ks(keystone.KS_ARCH_X86, keystone.KS_MODE_32)


def asm(src, addr):
    enc, _ = ks.asm(src, addr)
    return bytes(enc)


class Patcher:
    def __init__(self, le):
        self.le = le
        self.buf = bytearray(le.data)
        self.written = []   # (va, len)

    def expect(self, va, hexbytes):
        got = self.le.read(va, len(hexbytes) // 2).hex()
        # bytes covered by fixups are relocated in le.read; compare raw file bytes instead
        raw = bytes(self.buf[self.le.va_to_file(va):self.le.va_to_file(va) + len(hexbytes) // 2]).hex()
        if raw != hexbytes:
            raise SystemExit(f'unexpected bytes at {va:#x}: {raw} (expected {hexbytes})')

    def write(self, va, data, allow_fix=()):
        for site, *_ in self.le.fixups:
            if site in allow_fix:
                continue
            if site + 4 > va and site < va + len(data):
                raise SystemExit(f'patch at {va:#x}+{len(data)} overlaps fixup site {site:#x}')
        off = self.le.va_to_file(va)
        # a patch must not cross a page boundary of the file layout
        assert self.le.va_to_file(va + len(data) - 1) == off + len(data) - 1
        self.buf[off:off + len(data)] = data
        self.written.append((va, len(data)))


def patch(path, out):
    name = os.path.basename(path).upper()
    prof = PROFILES[name]
    raw = open(path, 'rb').read()
    if hashlib.sha256(raw).hexdigest() != prof['sha256']:
        raise SystemExit(f'{name}: unsupported input (SHA-256 mismatch)')
    le = LE(path)
    p = Patcher(le)
    d = le.data
    dobj = 1
    o = le.objs[dobj]
    newoff = (o['vsize'] + 0xfff) & ~0xfff
    font_va = o['base'] + newoff
    font_size = patch_ui.FONT_TOTAL if 'tail' in patch_ui.UI.get(name, {}) else FONT_SIZE
    new_vsize = newoff + ((font_size + 0xfff) & ~0xfff)

    # 1. glyph lookup code at the start of the composition block
    p.expect(prof['entry'], prof['entry_orig'])
    p.expect(prof['join'], prof['join_orig'])
    p.expect(prof['skip'], prof['skip_orig'])
    idx, other = ('eax', 'edx') if prof['join_kind'] == 'eax' else ('edx', 'eax')
    code = f"""
        movzx eax, cx
        movzx eax, byte ptr [{prof['str_reg']} + eax]
        movzx edx, byte ptr [esp + 0x14]
        sub eax, 0xa1
        sub edx, 0xa1
        imul edx, edx, 94
        add eax, edx
        cmp eax, {FONT_GLYPHS}
        jb ok
        xor eax, eax
    ok:
        shl eax, 5
    """
    if idx == 'edx':
        code += "mov edx, eax\nxor eax, eax\n"
    else:
        code += "xor edx, edx\n"
    code += f"jmp {prof['join']:#x}\n"
    p.write(prof['entry'], asm(code, prof['entry']))

    # 2. skip the medial/final jamo passes after the single glyph copy
    p.write(prof['skip'], asm(f"jmp {prof['skip_to']:#x}", prof['skip']))

    # 3. font loader: read the whole new font into the added region
    first = True
    for va, size in prof['reads']:
        p.expect(va, 'bb' + struct.pack('<I', size).hex())
        p.write(va, b'\xbb' + struct.pack('<I', font_size if first else 0))
        first = False

    # 4. retarget the two fixups that pointed at the initial-jamo table
    for site in prof['font_fix']:
        recs = [r for r in le.records if site in r['sites']]
        assert recs, f'no fixup record at {site:#x}'
        for r in recs:
            assert r['tobj'] == dobj and r['is32'] and r['src'] == 7
            assert o['base'] + r['toff'] == prof['old_cho'], hex(r['toff'])
            assert set(r['sites']) <= set(prof['font_fix'])
            struct.pack_into('<I', p.buf, r['toff_pos'], newoff)

    # 5. enlarge the data object; the new tail is zero-filled at load time
    otab = le.h + struct.unpack_from('<I', d, le.h + 0x40)[0] + dobj * 24
    assert struct.unpack_from('<I', p.buf, otab)[0] == o['vsize']
    struct.pack_into('<I', p.buf, otab, new_vsize)

    # 6. small text, positions and widths
    patch_ui.apply(p, name, ks, font_va, prof['font_fix'][1])

    # 7. leftover debug stops
    for va, old, new in DEBUG_STOPS.get(name, []):
        p.expect(va, old)
        p.write(va, bytes.fromhex(new))

    # 8. animation delay
    if name in FLI_DELAY:
        va, end, old = FLI_DELAY[name]
        p.expect(va, old)
        code = asm(DELAY_CODE, va)
        assert len(code) <= end - va
        p.write(va, code.ljust(end - va, b'\x90'))

    with open(out, 'wb') as f:
        f.write(p.buf)
    # verify: re-read output and check the font fixups now point to the new region
    le2 = LE(out)
    for site in prof['font_fix']:
        assert any(f[0] == site and f[1] == font_va for f in le2.fixups)
    diff = [i for i in range(len(raw)) if raw[i] != p.buf[i]]
    print(f'{name}: font at {font_va:#x}, data object vsize {o["vsize"]:#x} -> {new_vsize:#x}, '
          f'{len(diff)} bytes changed')


if __name__ == '__main__':
    src, dst = sys.argv[1:3]
    os.makedirs(dst, exist_ok=True)
    for n in PROFILES:
        patch(os.path.join(src, n), os.path.join(dst, n))
