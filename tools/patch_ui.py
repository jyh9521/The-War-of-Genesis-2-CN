"""Interface patches applied on top of the font patch in patch_exe.py.

1. A small text routine (12 and 10 pixel GameHanFont tables that follow the
   16 pixel table in NEWHAN.FNT) is placed in the zero-filled tail of the code
   object.  The original 5x7 and 4x7 routines jump to it when a string contains
   double-byte text; plain ASCII still uses the original code.
2. Positions and widths that were computed for the original text are adjusted.
3. Walking and scrolling get a frame limit; on a fast machine the original
   moves as quickly as it can draw.

Every site pins its original bytes.  The added code needs no new fixups: it
finds the load address of the data object from an operand that is already
relocated.
"""
GLYPHS = 87 * 94 + 96                     # GB 2312 cells, then ASCII 0x20-0x7F
BIG = 87 * 94 * 32
FONT12, FONT10 = BIG, BIG + GLYPHS * 24
FONT_TOTAL = FONT10 + GLYPHS * 20

CHP = dict(
    tail=0x4143e, screen=0xc5ea4, colour=0x5ae1d, mode=0x1164c0, fg=0x1164b8,
    string=(0x17fbf, '803b0074ed', 0x17fc4), y_shift=2,
    width=(0x17fe4, '8038007415', 0x17fe9, 0x17ffe),
    map_label=(0x18047, '56575583ec10', 0x1804d),
    names=[(0x11e8c, 0x2d2f4), (0x3022d, 0x2d2f4)],
    classes=[(0x11eca, 0x17fb2), (0x30268, 0x17fb2)],
    bytes=[
        # class names in the party lists: centre by 5 pixels per byte, not 6 per character
        (0x11eb9, '29c8', '01c8'), (0x11ec0, '01c0', '9090'),
        (0x30257, '29c8', '01c8'), (0x3025e, '01c0', '9090'),
        # class tooltip: width and box
        (0x124b6, '6bd906', '6bd905'), (0x1249f, '83c005', '83c008'), (0x124bd, '83ea02', '83ea04'),
        # map labels: 12 pixels per character
        (0x1f272, '83c704', '83c706'), (0x1f2e2, '83c604', '83c606'),
        # map locations: clickable 16 pixels around the icon, no two are closer than 34
        *[(va, '83f80e', '83f811') for va in (0x1f36a, 0x1f37e, 0x219c2, 0x219d6)],
        # discard button in the equipment list: two characters instead of three
        *[(va, '68e6000000', '68ea000000') for va in (0x32fb8, 0x3389b, 0x338cf)],
        # "days remaining": label around the number
        (0x231f2, '6a08', '6a24'), (0x231f6, 'babf000000', 'baba000000'), (0x23208, 'b823000000', 'b808000000'),
        # empty save slot: centre four characters; 127 is the largest positive operand of push imm8
        *[(va, '6a7d', '6a7f') for va in (
            0x16ba1, 0x16bc8, 0x16bef, 0x16c16, 0x16c40, 0x16fc7, 0x17088,
            0x17215, 0x1723c, 0x17263, 0x1728a, 0x172b4, 0x175d6, 0x17697)],
    ],
    retarget=[(0x51de3, 0x51de2)],
    hooks=[
        (0x2b4d8, '889424a0000000', 'unnamed'),     # map dialogue, after the name row of the first page
        (0x2030d, 'e876d7ffff', 'travel'),          # travelling on the world map, one pixel per frame
    ],
    extra='''
unnamed:
    mov byte ptr [esp + 0xa4], dl
    cmp byte ptr [esp + 0x10], 0
    jne named
    sub dword ptr [esp + 0x8c], 8
named:
    ret
travel:
    call 0x1d83a
    call 0x1d83a
    jmp 0x1da88
''',
)
PACK = dict(
    tail=0x41ab5, screen=0x15b9cc, colour=0x529fd, mode=0x1a4048, fg=0x1a4040,
    string=(0x18280, '803b0074ee', 0x18285), y_shift=1,
    width=(0x182a4, '8038007415', 0x182a9, 0x182be),
    names=[(0x2ed2f, 0x2c6ab), (0x33478, 0x2c6ab)],
    classes=[(0x2ed6f, 0x18274), (0x334b3, 0x18274)],
    bytes=[
        (0x2ed5e, '29f0', '01f0'), (0x2ed65, '01c0', '9090'),
        (0x334a2, '29c8', '01c8'), (0x334a9, '01c0', '9090'),
        (0x2f365, '6bd906', '6bd905'), (0x2f34e, '83c005', '83c008'), (0x2f36c, '83ea02', '83ea04'),
        # shop buttons: two characters centred in the 60-pixel button
        *[(va, '68e6000000', '68ea000000') for va in (0x33758, 0x3378b, 0x33fb1, 0x33ff7, 0x34b2f, 0x34b63)],
    ],
    retarget=[(0x521c7, 0x521c6)],
)
COMBATII = dict(
    tail=0x69ddf, screen=0x755d0, bias=0x755d6, pitch=0x755da,
    outlined=(0x6087e, '56575583ec04', 0x60884),
    # floating messages: x -= half of the width
    centre=(0x484c1, '6bc9038b54240429ca8b5c240c6689542404', '66294c24048b5c240c'),
    bytes=[
        # class name in the status line: 0x4c - len * 5 / 2
        (0x4876d, '6bc903b84c00000029c898', '8d0c89d1e96a4c5829c898'),
        # walking: timer ticks (175 Hz) for a step of 4 pixels
        (0x71115, '0500', '0a00'),
    ],
    # spell names longer than the English original: moved to the unused end of long message slots
    retarget=[(0x77442, 0x76f6c), (0x774ea, 0x76fce), (0x774f2, 0x7703e), (0x7749a, 0x76f8b),
              (0x77608, 0x76f4b), (0x7760c, 0x76fad), (0x775fb, 0x77011), (0x775f7, 0x77ece)],
    hooks=[(0x4553e, 'e83d940100', 'scroll')],      # map scrolling had no frame limit
    extra='''
scroll:
    pushad
    call 0x5e8db
    call 0x5e8db
    popad
    jmp 0x5e980
''',
)
TTL = dict(
    bytes=[
        # title menu: centre every line on x = 160
        (0x13813, '6a64', '6a70'), (0x13824, '6a64', '6a70'), (0x1383a, '6a5a', '6a70'), (0x1384e, '6a64', '6a70'),
        (0x138f5, 'bd64000000', 'bd70000000'), (0x13ac6, '6a5a', '6a70'), (0x13b1e, '6a5a', '6a70'),
        # empty save slot
        *[(va, '6a7d', '6a7f') for va in (
            0x130df, 0x1310b, 0x13137, 0x13163, 0x13192, 0x135c8, 0x136a1)],
    ],
)
UI = {'CHP.EXE': CHP, 'PACK.EXE': PACK, 'COMBATII.EXE': COMBATII, 'TTL.EXE': TTL}

# in: eax=x edx=y esi=string edi=screen ecx=cell size bl=colour ebp=data delta; out: eax=end x
DRAW = """
draw:
    pushad
next:
    movzx eax, byte ptr [esi]
    inc esi
    test eax, eax
    jz fin
    push dword ptr [esp + 24]
    cmp eax, 0x80
    jae wide
    shr dword ptr [esp], 1
    add eax, {ascii}
    jmp found
wide:
    movzx edx, byte ptr [esi]
    inc esi
    imul eax, eax, 94
    lea eax, [eax + edx - {first}]
    cmp eax, {cells}
    jb found
    xor eax, eax
found:
    mov ecx, dword ptr [esp + 28]
    mov edx, dword ptr [esp + 12]
    lea edx, [edx + {font12}]
    cmp ecx, 12
    je size12
    add edx, {step}
size12:
    imul eax, ecx
    lea edi, [edx + eax * 2]
    mov edx, dword ptr [esp + 24]
    mov ch, cl
    mov cl, byte ptr [esp + 20]
row:
    cmp edx, 200
    jae skip
    movzx eax, word ptr [edi]
    xchg al, ah
    {pitch}
    add ebp, dword ptr [esp + 4]
    mov ebx, dword ptr [esp + 32]
pixel:
    add ax, ax
    jnc clear
    cmp ebx, 320
    jae clear
    mov byte ptr [ebp + ebx], cl
clear:
    inc ebx
    test ax, ax
    jnz pixel
skip:
    add edi, 2
    inc edx
    dec ch
    jnz row
    pop eax
    add dword ptr [esp + 28], eax
    jmp next
fin:
    popad
    ret
has_wide:
    push eax
    push ebx
scan:
    mov al, byte ptr [ebx]
    inc ebx
    test al, al
    jz narrow
    jns scan
    stc
    jmp scanned
narrow:
    clc
scanned:
    pop ebx
    pop eax
    ret
"""
PITCH_320 = "lea ebp, [edx + edx * 4]\nshl ebp, 6"
PITCH_VAR = "mov ebp, dword ptr [esp + 12]\nmov ebp, dword ptr [ebp + {pitch:#x}]\nimul ebp, edx"

STRING = """
string:
    cmp byte ptr [ebx], 0
    je done
    call has_wide
    jnc {cont:#x}
    pushad
    call delta
    movsx eax, ax
    movsx edx, dx
    sub edx, {shift}
    mov esi, ebx
    mov edi, dword ptr [ebp + {screen:#x}]
    mov bl, byte ptr [ebp + {colour:#x}]
    push 10
    pop ecx
    call draw
    popad
done:
    ret
width:
    cmp byte ptr [eax], 0
    je {wend:#x}
    jns {wcont:#x}
    inc eax
    add ebx, 5
    jmp width
name:
    pushad
    call delta
    movsx eax, word ptr [esp + 0x24]
    movsx edx, word ptr [esp + 0x28]
    mov esi, dword ptr [esp + 0x2c]
    add eax, 10
    dec edx
    mov edi, dword ptr [ebp + {screen:#x}]
    mov ebx, dword ptr [ebp + {fg:#x}]
    push 12
    pop ecx
    cmp dword ptr [ebp + {mode:#x}], 4
    jne flat
    push eax
    inc eax
    inc edx
    call draw
    dec edx
    pop eax
    mov bl, bh
flat:
    call draw
    popad
    ret
class:
    sub edx, 3
    jmp {orig_string:#x}
"""
MAP_LABEL = """
map_label:
    call has_wide
    jnc map_old
    pushad
    call delta
    mov esi, ebx
    mov edi, dword ptr [ebp + {screen:#x}]
    mov ebx, 0x22523a01
    cmp ecx, 4
    jb shift
    mov ebx, 0x4a
    xor ecx, ecx
shift:
    shl ecx, 3
    shr ebx, cl
    push ebx
    xor ebx, ebx
    push 12
    pop ecx
    push eax
    dec eax
    call draw
    mov eax, dword ptr [esp]
    inc eax
    call draw
    mov eax, dword ptr [esp]
    dec edx
    call draw
    mov eax, dword ptr [esp]
    inc edx
    inc edx
    call draw
    dec edx
    pop eax
    pop ebx
    call draw
    popad
    ret
map_old:
    push esi
    push edi
    push ebp
    sub esp, 0x10
    jmp {cont:#x}
"""
OUTLINED = """
string:
    call has_wide
    jnc old
    pushad
    call delta
    movsx eax, ax
    movsx edx, dx
    dec edx
    dec edx
    mov esi, ebx
    mov bl, byte ptr [esp + 0x24]
    mov edi, dword ptr [ebp + {screen:#x}]
    add edi, dword ptr [ebp + {bias:#x}]
    push 10
    pop ecx
    call draw
    popad
    ret 4
old:
    push esi
    push edi
    push ebp
    sub esp, 4
    jmp {cont:#x}
centre:
    push ebx
    mov ebx, esi
    call has_wide
    pop ebx
    jc centre_wide
    lea ecx, [ecx + ecx * 2]
    ret
centre_wide:
    lea ecx, [ecx + ecx * 4]
    shr ecx, 1
    ret
"""


def build_code(ks, ui, font_va, font_site):
    """-> (machine code, {label: address}).  The first instructions are `delta`."""
    base = ui['tail']
    head = (f"delta:\ncall here\nhere:\npop ebp\nmov ebp, dword ptr [ebp + {font_site - base - 5}]\n"
            f"sub ebp, {font_va:#x}\nret\n")
    src = head + DRAW.format(
        ascii=87 * 94 - 0x20, first=0xa1 * 94 + 0xa1, cells=87 * 94, font12=font_va + FONT12, step=FONT10 - FONT12,
        pitch=PITCH_VAR.format(pitch=ui['pitch']) if 'pitch' in ui else PITCH_320)
    if 'string' in ui:
        src += STRING.format(cont=ui['string'][2], shift=ui['y_shift'], screen=ui['screen'], colour=ui['colour'],
                             wcont=ui['width'][2], wend=ui['width'][3], fg=ui['fg'], mode=ui['mode'],
                             orig_string=ui['classes'][0][1])
    if 'map_label' in ui:
        src += MAP_LABEL.format(screen=ui['screen'], cont=ui['map_label'][2])
    if 'outlined' in ui:
        src += OUTLINED.format(screen=ui['screen'], bias=ui['bias'], cont=ui['outlined'][2])
    src += ui.get('extra', '')
    names = [n for n in ('string', 'width', 'name', 'class', 'map_label', 'centre', 'unnamed', 'travel', 'scroll') if f'\n{n}:\n' in src]
    code = bytes(ks.asm(src + '\n' + '\n'.join(f'.long {n}' for n in names), base)[0])
    table, code = code[-4 * len(names):], code[:-4 * len(names)]
    return code, {n: int.from_bytes(table[4 * i:4 * i + 4], 'little') for i, n in enumerate(names)}


def apply(p, name, ks, font_va, font_site):
    """Apply the interface patches of one executable to Patcher `p`."""
    ui = UI.get(name)
    if not ui:
        return
    le = p.le

    def replace(va, old, new):
        p.expect(va, old)
        p.write(va, bytes.fromhex(new))

    def branch(op, va, target):
        return op + (target - va - 5).to_bytes(4, 'little', signed=True)

    for va, old, new in ui['bytes']:
        assert len(old) == len(new), hex(va)
        # push imm8 is sign-extended: 0x80 and above become negative coordinates
        assert not (len(new) == 4 and new.startswith('6a') and int(new[2:], 16) > 0x7f), hex(va)
        replace(va, old, new)
    for old, new in ui.get('retarget', ()):
        n = 0
        for r in le.records:
            if r['src'] == 7 and le.objs[r['tobj']]['base'] + r['toff'] == old:
                size = 4 if r['is32'] else 2
                p.buf[r['toff_pos']:r['toff_pos'] + size] = (new - le.objs[r['tobj']]['base']).to_bytes(size, 'little')
                n += 1
        assert n, hex(old)
    if 'tail' not in ui:
        return

    code, at = build_code(ks, ui, font_va, font_site)
    o = le.objs[0]
    end = o['base'] + o['pcnt'] * le.page_size
    assert ui['tail'] >= o['base'] + o['vsize'] and ui['tail'] + len(code) <= end, (name, len(code))
    o['vsize'] = end - o['base']
    for va in range(ui['tail'], ui['tail'] + len(code)):       # may span a file page boundary
        off = le.va_to_file(va)
        assert p.buf[off] == 0, hex(va)
        p.buf[off] = code[va - ui['tail']]
    otab = le.h + int.from_bytes(le.data[le.h + 0x40:le.h + 0x44], 'little')
    p.buf[otab:otab + 4] = o['vsize'].to_bytes(4, 'little')

    for key, label in (('string', 'string'), ('width', 'width'), ('map_label', 'map_label'), ('outlined', 'string')):
        if key in ui:
            va, old = ui[key][:2]
            p.expect(va, old)
            p.write(va, branch(b'\xe9', va, at[label]).ljust(len(old) // 2, b'\x90'))
    if 'centre' in ui:
        va, old, rest = ui['centre']
        p.expect(va, old)
        p.write(va, (branch(b'\xe8', va, at['centre']) + bytes.fromhex(rest)).ljust(len(old) // 2, b'\x90'))
    for key, label in (('names', 'name'), ('classes', 'class')):
        for va, target in ui.get(key, ()):
            p.expect(va, branch(b'\xe8', va, target).hex())
            p.write(va, branch(b'\xe8', va, at[label]))
    for va, old, label in ui.get('hooks', ()):
        p.expect(va, old)
        p.write(va, branch(b'\xe8', va, at[label]).ljust(len(old) // 2, b'\x90'))
    return len(code)
