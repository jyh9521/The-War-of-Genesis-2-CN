"""Offline check of the animation delay in the built TTL.EXE: run the routine
under Unicorn with a simulated 1.193182 MHz timer and compare the waits.

Usage: emu_delay.py <original_dir> <built_dir>
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_INSN, UC_MODE_32
from unicorn import x86_const as X
from le import LE

DELAY, PROBE = 0x1a4a5, 0x1bd5e       # the routine and its stack check
STACK, RET = 0x510000, 0x520000
CLOCK, PORT_US = 1193182, 1.0         # timer rate, time of one port access


class Machine:
    """Ports 61h, 42h and 43h as DOSBox presents them."""

    def __init__(self, path):
        le = LE(path)
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(0, 0x600000)
        for i, o in enumerate(le.objs):
            mu.mem_write(o['base'], bytes(le.mem[i][:o['vsize']]))
        mu.mem_write(PROBE, b'\xc2\x04\x00')
        mu.hook_add(UC_HOOK_INSN, self.read, None, 1, 0, X.UC_X86_INS_IN)
        mu.hook_add(UC_HOOK_INSN, self.write, None, 1, 0, X.UC_X86_INS_OUT)
        self.us, self.p61, self.start, self.bytes = 0.0, 0x03, 0.0, []

    def read(self, mu, port, size, user):
        self.us += PORT_US
        if port == 0x61:
            self.p61 ^= 0x10
            return self.p61
        if port == 0x42:
            return self.bytes.pop(0)
        raise SystemExit(f'unexpected read of port {port:#x}')

    def write(self, mu, port, size, value, user):
        self.us += PORT_US
        if port == 0x61:
            self.p61 = value & 0xff
        elif port == 0x43 and value & 0xff == 0x80:
            count = -int((self.us - self.start) * CLOCK / 1e6) & 0xffff
            self.bytes = list(struct.pack('<H', count))
        elif port == 0x42:
            self.start = self.us
        elif not (port == 0x43 and value & 0xff == 0xb4):
            raise SystemExit(f'unexpected write {value:#x} to port {port:#x}')

    def wait(self, ms):
        mu, t0 = self.mu, self.us
        mu.mem_write(STACK, struct.pack('<I', RET))
        mu.reg_write(X.UC_X86_REG_ESP, STACK)
        keep = {X.UC_X86_REG_EBX: 0x1111, X.UC_X86_REG_ECX: 0x2222, X.UC_X86_REG_EDX: 0x3333,
                X.UC_X86_REG_ESI: 0x4444, X.UC_X86_REG_EDI: 0x5555, X.UC_X86_REG_EBP: 0x6666}
        for r, v in keep.items():
            mu.reg_write(r, v)
        mu.reg_write(X.UC_X86_REG_EAX, ms)
        mu.emu_start(DELAY, RET)
        if any(mu.reg_read(r) != v for r, v in keep.items()) or mu.reg_read(X.UC_X86_REG_ESP) != STACK + 4:
            raise SystemExit('registers were not restored')
        return (self.us - t0) / 1000


if __name__ == '__main__':
    old, new = (Machine(os.path.join(d, 'TTL.EXE')) for d in sys.argv[1:3])
    for ms in (0, 14, 28, 42, 56, 70, 400):
        a, b = old.wait(ms), new.wait(ms)
        print(f'{ms:4} ms requested: original {a:6.1f} ms, built {b:6.1f} ms')
        if abs(b - ms) > 0.1:
            raise SystemExit('animation delay: wrong wait')
    if new.p61 & 2:
        raise SystemExit('animation delay: the speaker is on')
    print('animation delay OK')
