"""Offline check of the debug-stop patches: run both battle routines of the
original and the built COMBATII.EXE under Unicorn and count the key waits.

Usage: emu_fixes.py <original_dir> <built_dir>
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32
from unicorn import x86_const as X
from le import LE

UNIT, STACK, RET = 0x500000, 0x510000, 0x520000
GETCH, ENCHANT, CLEAR_LOOP, CLEAR_END = 0x61c79, 0x290f8, 0x11d68, 0x11d97
TARGET, SLOTS, SLOT_SIZE = 0xf0648, 0xbbfd6, 0x88
DURATION = 0x74488
# drawing, timing and text routines: return at once
STUBS = (0x45507, 0x608dc, 0x5e980, 0x1033b, 0x13669, 0x49992, 0x12124, 0x61c57)


class Battle:
    def __init__(self, path):
        le = LE(path)
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(0, 0x600000)
        for i, o in enumerate(le.objs):
            mu.mem_write(o['base'], bytes(le.mem[i][:o['vsize']]))
        self.keys = 0
        for va in STUBS + (GETCH,):
            mu.hook_add(UC_HOOK_CODE, self.stub, None, va, va)

    def stub(self, mu, va, size, user):
        self.keys += va == GETCH
        sp = mu.reg_read(X.UC_X86_REG_ESP)
        mu.reg_write(X.UC_X86_REG_EIP, struct.unpack('<I', mu.mem_read(sp, 4))[0])
        mu.reg_write(X.UC_X86_REG_ESP, sp + 4)

    def run(self, start, end, **regs):
        mu, self.keys = self.mu, 0
        mu.mem_write(STACK, struct.pack('<I', RET))
        mu.reg_write(X.UC_X86_REG_ESP, STACK)
        for k, v in regs.items():
            mu.reg_write(getattr(X, 'UC_X86_REG_' + k.upper()), v)
        mu.emu_start(start, end, count=1_000_000)
        if mu.reg_read(X.UC_X86_REG_EIP) != end:
            raise SystemExit(f'{start:#x}: did not finish')
        return self.keys

    def enchant(self, old, new, level):
        """Cast attribute `new` on a unit that has attribute `old`."""
        mu = self.mu
        unit = bytearray(SLOT_SIZE)
        unit[0x15] = 0x80 | old
        mu.mem_write(UNIT, bytes(unit))
        mu.mem_write(TARGET, struct.pack('<I', UNIT))
        keys = self.run(ENCHANT, RET, eax=new, edx=level)
        want = bytes(mu.mem_read(DURATION + (level + 2) * 2, 2))
        if mu.mem_read(UNIT + 0x15, 1)[0] != 0x80 | new or bytes(mu.mem_read(UNIT + 0x16, 2)) != want:
            raise SystemExit(f'attribute {old} -> {new}: wrong state')
        return keys

    def clear(self, used):
        for i in range(500):
            self.mu.mem_write(SLOTS + i * SLOT_SIZE, bytes([1 if i < used else 0x7f]))
        return self.run(CLEAR_LOOP, CLEAR_END)


def main(orig, built):
    pairs = [(a, b, n) for a in (0, 1, 2, 4) for b in (1, 2, 4) for n in (0, 1, 2)]
    old, new = (Battle(os.path.join(d, 'COMBATII.EXE')) for d in (orig, built))
    for a, b, n in pairs:
        if (old.enchant(a, b, n), new.enchant(a, b, n)) != (int(a > 0), 0):
            raise SystemExit(f'attribute {a} -> {b}: unexpected key waits')
    if (old.clear(3), new.clear(3)) != (3, 0):
        raise SystemExit('unit slots: unexpected key waits')
    print(f'debug stops OK: {len(pairs)} attribute changes and the slot check run without a key wait')


if __name__ == '__main__':
    main(*sys.argv[1:3])
