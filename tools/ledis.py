import sys; sys.path.insert(0,'tools')
from le import LE
import capstone
cs=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
def dis(le, va, n=60):
    b=le.read(va, n*8)
    for k,ins in enumerate(cs.disasm(b, va)):
        if k>=n: break
        print(f'{ins.address:08x}: {ins.mnemonic} {ins.op_str}')
def func_start(le, va):
    # scan backward for typical prologue after ret/padding
    return va
