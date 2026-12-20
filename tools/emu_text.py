"""Offline check: run the patched text routine of each EXE under Unicorn and
save what it draws.  No DOS environment and no game start is involved."""
import sys, os, re, struct
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), '..', 'work', 'py')]
from unicorn import *
from unicorn.x86_const import *
from le import LE
from PIL import Image

# name: (print_string(x=eax,y=edx,str=ebx), pixel-mode word, plain blitter patched out?)
FUNCS = {'CHP.EXE': 0x2cfed, 'COMBATII.EXE': 0x5dcf1, 'SNDSETUP.EXE': 0x1411e}


def find_func(name, le):
    if name in FUNCS:
        return FUNCS[name]
    # same code, different address: match the prologue of a known variant
    ref = {'PACK.EXE': 'CHP.EXE', 'TTL.EXE': 'SNDSETUP.EXE'}[name]
    r = LE(os.path.join(sys.argv[1], ref))
    sig = r.read(FUNCS[ref], 11 if ref == 'SNDSETUP.EXE' else 12)[:9]
    code = bytes(le.mem[0]); hits = []; i = code.find(sig)
    while i >= 0:
        hits.append(le.objs[0]['base'] + i); i = code.find(sig, i + 1)
    entry = __import__('patch_exe').PROFILES[name]['entry']
    return max(h for h in hits if h < entry)


def run(path, text):
    import capstone
    from patch_exe import PROFILES
    name = os.path.basename(path); le = LE(path); prof = PROFILES[name]
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    mu = Uc(UC_ARCH_X86, UC_MODE_32)
    mu.mem_map(0, 0x400000)
    for i, o in enumerate(le.objs):
        # Unicorn runs flat without a GDT: drop the ES:=DS reload inside memcpy
        img = bytes(le.mem[i][:o['vsize']]).replace(
            bytes.fromhex('8cda89c7068ec251'), bytes.fromhex('8cda89c790909051')).replace(
            bytes.fromhex('f3a4075f5e59c3'), bytes.fromhex('f3a4905f5e59c3'))
        mu.mem_write(o['base'], img)
    S, STK, RET, SCR = 0x300000, 0x3F0000, 0x3FF000, 0x310000
    # font loader: first read site .. its calls are open, read, read, read, close, ...
    code = bytes(le.mem[0]); base = le.objs[0]['base']
    site = prof['font_fix'][0]
    sub = code.rfind(b'\x53\x51\x56', 0, site - base) + base
    calls = [int(i.op_str, 16) for i in cs.disasm(le.read(sub, 0x90), sub) if i.mnemonic == 'call'][:5]
    f_open, f_read, f_close = calls[0], calls[1], calls[4]
    # init function = the one whose call targets sub
    init = next(a for a in range(sub - 0x80, sub)
                if code[a - base] == 0xE8 and a + 5 + struct.unpack_from('<i', code, a - base + 1)[0] == sub) - 2
    files = [open(os.path.join(os.path.dirname(path), 'NEWHAN.FNT'), 'rb'),
             open(os.path.join(sys.argv[2], 'NEWASCII.FNT'), 'rb')]
    opened = []
    glyphs, reads = [], []
    buf = struct.unpack('<I', le.read(prof['join'] + (0x10 if prof['join_kind'] == 'eax' else 0x16), 4))[0]
    R = lambda r: mu.reg_read(r)

    def ret(val):
        esp = R(UC_X86_REG_ESP)
        mu.reg_write(UC_X86_REG_EAX, val & 0xffffffff)
        mu.reg_write(UC_X86_REG_EIP, struct.unpack('<I', mu.mem_read(esp, 4))[0])
        mu.reg_write(UC_X86_REG_ESP, esp + 4)

    trace = []

    def hook(uc, addr, size, _):
        if addr >= 0x10000 or not trace or trace[-1] >= 0x10000:
            trace.append(addr); del trace[:-12]
        if addr == prof['skip_to']:
            glyphs.append(bytes(uc.mem_read(buf, 32)))
        elif addr == f_open:
            opened.append(files[len(opened)]); ret(len(opened))
        elif addr == f_read:
            f = opened[R(UC_X86_REG_EAX) - 1]; n = R(UC_X86_REG_EBX)
            d = f.read(n); mu.mem_write(R(UC_X86_REG_EDX), d); reads.append((hex(R(UC_X86_REG_EDX)), n, len(d))); ret(len(d))
        elif addr == f_close:
            ret(0)
    mu.hook_add(UC_HOOK_CODE, hook)

    def call(fn, eax, edx, ebx):
        mu.mem_write(STK, struct.pack('<I', RET)); mu.reg_write(UC_X86_REG_ESP, STK)
        for r, v in ((UC_X86_REG_EAX, eax), (UC_X86_REG_EDX, edx), (UC_X86_REG_EBX, ebx)):
            mu.reg_write(r, v)
        try:
            mu.emu_start(fn, RET, count=20_000_000)
            return R(UC_X86_REG_EIP) == RET and R(UC_X86_REG_ESP) == STK + 4
        except UcError as e:
            return f'{e} at {R(UC_X86_REG_EIP):#x} trace ' + ' '.join(map(hex, trace))
    ok1 = call(init, S, S, 0xff)
    mu.mem_write(S, text.encode('gb2312') + b'\0')
    fn = find_func(name, le)
    # y*pitch + x + [screen]: take both addresses from the pixel-address helper
    i = re.search(rb'\x8b\x15(....)\xf7\xe2(?:\x01\xc8|\x03\xc1)\x03\x05(....)', code, re.S)
    if i:
        pitch, scr = (struct.unpack('<I', g)[0] for g in i.groups())
        mu.mem_write(scr, struct.pack('<I', SCR)); mu.mem_write(pitch, struct.pack('<I', 320))
    if prof['join_kind'] == 'eax':   # CHP/PACK layout: background, foreground colour
        mu.mem_write(buf - 0x28, struct.pack('<II', 0xff, 1))
    ok2 = call(fn, 8, 8, S)
    if prof['join_kind'] == 'eax':
        Image.frombytes('L', (320, 40), bytes(255 * (b == 1) for b in mu.mem_read(SCR, 320 * 40))).resize(
            (960, 120), 0).save(os.path.join(sys.argv[1], '..', f'emu_{name[:-4]}.png'))
    return name, hex(fn), glyphs, (ok1, ok2, reads)


if __name__ == '__main__':
    # usage: emu_text.py <patched_dir> <original_dir>
    text = '创世纪战２：啊齄，中文A显示！'
    raw = open(os.path.join(sys.argv[1], 'NEWHAN.FNT'), 'rb').read()
    want = [raw[((a - 0xA1) * 94 + b - 0xA1) * 32:][:32] for a, b in
            (c.encode('gb2312') for c in text if ord(c) > 127)]
    bad = 0
    for n in ('CHP.EXE', 'PACK.EXE', 'COMBATII.EXE', 'TTL.EXE', 'SNDSETUP.EXE'):
        name, fn, gl, info = run(os.path.join(sys.argv[1], n), text)
        ok = gl == want and info[0] is True and info[1] is True
        bad += not ok
        print(name, fn, f'{len(gl)}/{len(want)} glyphs', 'OK' if ok else 'FAIL', info)
    sys.exit(bool(bad))
