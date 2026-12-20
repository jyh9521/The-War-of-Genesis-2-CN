"""Offline check of the frame limits and the dialogue position in the built
executables: run the hooked routines under Unicorn with a simulated 70 Hz
vertical retrace.

Usage: emu_pace.py <built_dir>
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_INSN, UC_MODE_32
from unicorn import x86_const as X
from le import LE

STACK, RET = 0x510000, 0x520000
FRAME_US, RETRACE_US = 1e6 / 70.086, 64.0     # mode 13h: 449 lines, 2 of them retrace
REGS = [getattr(X, 'UC_X86_REG_' + n) for n in ('EAX', 'EBX', 'ECX', 'EDX', 'ESI', 'EDI', 'EBP')]


class Machine:
    def __init__(self, path, stubs=()):
        self.le = le = LE(path)
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(0, 0x600000)
        for i, o in enumerate(le.objs):
            mu.mem_write(o['base'], bytes(le.mem[i][:o['vsize']]))
        self.us, self.shown = 5000.0, []
        mu.hook_add(UC_HOOK_INSN, self.port, None, 1, 0, X.UC_X86_INS_IN)
        for va in stubs:
            mu.hook_add(UC_HOOK_CODE, self.stub, None, va, va)

    def port(self, mu, port, size, user):
        if port != 0x3da:
            raise SystemExit(f'unexpected read of port {port:#x}')
        self.us += 1.0
        return 8 if self.us % FRAME_US < RETRACE_US else 0

    def stub(self, mu, va, size, user):
        self.shown.append(self.us)
        sp = mu.reg_read(X.UC_X86_REG_ESP)
        mu.reg_write(X.UC_X86_REG_EIP, struct.unpack('<I', mu.mem_read(sp, 4))[0])
        mu.reg_write(X.UC_X86_REG_ESP, sp + 4)

    def step(self, va, stack=b''):
        """Run the 5-byte call at `va` and stop after it."""
        mu = self.mu
        mu.mem_write(STACK, stack.ljust(0x100, b'\0'))
        mu.reg_write(X.UC_X86_REG_ESP, STACK)
        for i, r in enumerate(REGS):
            mu.reg_write(r, 0x01010101 * (i + 1))
        mu.emu_start(va, va + 5, count=5_000_000)
        if mu.reg_read(X.UC_X86_REG_EIP) != va + 5 or mu.reg_read(X.UC_X86_REG_ESP) != STACK:
            raise SystemExit(f'{va:#x}: did not return cleanly')
        if [mu.reg_read(r) for r in REGS] != [0x01010101 * (i + 1) for i in range(len(REGS))]:
            raise SystemExit(f'{va:#x}: registers changed')


def main(root):
    # call site, routine that shows the frame
    for name, va, show in (('COMBATII.EXE', 0x4553e, 0x5e980), ('CHP.EXE', 0x2030d, 0x1da88)):
        m = Machine(os.path.join(root, name), (show,))
        for _ in range(8):
            m.step(va)
        gaps = [(b - a) / 1000 for a, b in zip(m.shown, m.shown[1:])]
        if len(m.shown) != 8 or not all(28 < g < 29.5 for g in gaps):
            raise SystemExit(f'{name}: frame times {gaps}')
        print(f'{name}: {1000 * len(gaps) / sum(gaps):.1f} frames per second')
    m = Machine(os.path.join(root, 'CHP.EXE'))
    for text, want in ((b'\0', 160), (b'\xc8\xcb\0', 168)):
        stack = bytearray(0x100)
        stack[0xc:0xc + len(text)] = text
        struct.pack_into('<I', stack, 0x88, 168)
        stack[0xa0] = 1
        m.step(0x2b4d8, bytes(stack))
        after = m.mu.mem_read(STACK, 0x100)
        if struct.unpack_from('<I', after, 0x88)[0] != want or after[0xa0] != 4:      # dl = 4
            raise SystemExit(f'dialogue position: {after[0x88]} instead of {want}')
    print('dialogue position OK')


if __name__ == '__main__':
    main(sys.argv[1])
