"""Offline check of patch_ui.py: call every hooked routine of the built
executables under Unicorn, verify the stack and the drawn area, save a picture.

Usage: emu_ui.py <built_dir> <out.png>
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_32
from unicorn import x86_const as X
from PIL import Image
from le import LE
import patch_ui as U
from catalog import gb

STACK, TEXT, SCREEN, RET = 0x500000, 0x510000, 0x520000, 0x5F0000
FONT_VA = {'CHP.EXE': 0x13b000, 'PACK.EXE': 0x1b8000, 'COMBATII.EXE': 0x12a000}
REG = {n: getattr(X, 'UC_X86_REG_' + n.upper()) for n in ('eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp')}


class Machine:
    def __init__(self, root, name, pitch):
        self.le = le = LE(os.path.join(root, name))
        self.ui, self.pitch = U.UI[name], pitch
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(0, 0x600000)
        for i, o in enumerate(le.objs):
            mu.mem_write(o['base'], bytes(le.mem[i][:o['vsize']]))
        mu.mem_write(FONT_VA[name], open(os.path.join(root, 'NEWHAN.FNT'), 'rb').read())
        self.shot = bytearray(b'\xff' * (pitch * 200))
        self.poke(self.ui['screen'], SCREEN)

    def poke(self, va, value):
        self.mu.mem_write(va, struct.pack('<I', value))

    def call(self, fn, text, stack=(), pop=0, **regs):
        mu = self.mu
        mu.mem_write(TEXT, gb(text) + b'\0')
        mu.mem_write(SCREEN, b'\xff' * (self.pitch * 200))
        mu.mem_write(STACK, struct.pack('<I', RET) + b''.join(struct.pack('<i', v) for v in stack))
        mu.reg_write(X.UC_X86_REG_ESP, STACK)
        for k, r in REG.items():
            mu.reg_write(r, regs.get(k, 0x1234) & 0xffffffff)
        try:
            mu.emu_start(fn, RET, count=5_000_000)
        except UcError as e:
            raise SystemExit(f'{fn:#x}: {e} at {mu.reg_read(X.UC_X86_REG_EIP):#x}')
        if mu.reg_read(X.UC_X86_REG_EIP) != RET or mu.reg_read(X.UC_X86_REG_ESP) != STACK + 4 + pop:
            raise SystemExit(f'{fn:#x}: did not return cleanly')
        after = mu.mem_read(SCREEN, self.pitch * 200)
        hit = [i for i, b in enumerate(after) if b != 0xff]
        for i in hit:
            self.shot[i] = after[i]
        px = [(i % self.pitch, i // self.pitch) for i in hit]
        box = (min(p[0] for p in px), min(p[1] for p in px), max(p[0] for p in px), max(p[1] for p in px)) if px else None
        return mu.reg_read(X.UC_X86_REG_EAX), box

    def target(self, va):
        return va + 5 + struct.unpack('<i', self.le.read(va + 1, 4))[0]


def expect(what, got, want):
    if got != want:
        raise SystemExit(f'{what}: {got} instead of {want}')


def inside(what, box, area):
    if not box or box[0] < area[0] or box[1] < area[1] or box[2] > area[2] or box[3] > area[3]:
        raise SystemExit(f'{what}: drawn at {box}, expected inside {area}')


def main(root, png):
    shots = []
    for name in ('CHP.EXE', 'PACK.EXE'):
        m = Machine(root, name, 320)
        ui = m.ui
        m.poke(ui['colour'], 1)
        m.poke(ui['mode'], 4)
        m.poke(ui['fg'], 0x0100)
        _, box = m.call(ui['string'][0], '圣骑士 阿巴雷斯特 JOB', eax=10, edx=10, ebx=TEXT)
        inside(name + ' small string', box, (10, 7, 10 + 10 * 8 + 5 * 5, 18))
        expect(name + ' width', m.call(ui['width'][0] - 4, '阿巴雷斯特', eax=TEXT)[0], 50)
        for va, _ in ui['names']:
            inside(name + ' name', m.call(m.target(va), ' 斯特赖德', (10, 40, TEXT))[1], (20, 39, 80, 52))
        for va, _ in ui['classes']:
            inside(name + ' class', m.call(m.target(va), '巴尔坦突击兵', eax=10, edx=64, ebx=TEXT)[1], (10, 56, 70, 72))
        if 'map_label' in ui:
            for c in range(5):
                box = m.call(ui['map_label'][0], '阿斯塔尼亚', eax=100, edx=40 + c * 18, ebx=TEXT, ecx=c)[1]
                inside('map label', box, (99, 39 + c * 18, 161, 53 + c * 18))
            m.call(ui['map_label'][0], '剩余     天', eax=8, edx=0xba, ebx=TEXT, ecx=0)
            m.call(ui['map_label'][0], '边界测试', eax=300, edx=195, ebx=TEXT, ecx=0)
            m.call(ui['map_label'][0], '边界测试', eax=-10, edx=-4, ebx=TEXT, ecx=0)
        shots.append(m)
    m = Machine(root, 'COMBATII.EXE', 480)
    m.poke(m.ui['bias'], 0)
    m.poke(m.ui['pitch'], 480)
    inside('battle text', m.call(m.ui['outlined'][0], '传送', (1,), 4, eax=20, edx=20, ebx=TEXT, ecx=0)[1], (20, 17, 40, 29))
    for y, t in ((20, '传送'), (40, '必胜的信念！'), (60, '士气下降！')):
        half = 5 * len(t)
        inside('floating text', m.call(0x484a7, t, (0x24,), 4, eax=200, edx=y, ebx=TEXT, ecx=0x24)[1],
               (199 - half, y - 4, 201 + half, y + 10))
    shots.append(m)
    out = Image.new('L', (960, 1200))
    for i, m in enumerate(shots):
        im = Image.frombytes('L', (m.pitch, 200), bytes({0xff: 60, 0: 0}.get(b, 255) for b in m.shot))
        out.paste(im.resize((m.pitch * 2, 400), 0), (0, 400 * i))
    out.save(png)
    print('interface text routines OK')


if __name__ == '__main__':
    main(*sys.argv[1:3])
