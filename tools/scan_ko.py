import sys, re
enc = sys.argv[1]
for fn in sys.argv[2:]:
    d = open(fn, 'rb').read()
    i = 0; runs = []
    while i < len(d) - 1:
        if d[i] >= 0x84:
            j = i; s = []
            while j < len(d) - 1:
                if d[j] >= 0x84:
                    try:
                        ch = d[j:j+2].decode(enc)
                        if '가' <= ch <= '힣' or ch in '…·「」『』“”‘’':
                            s.append(ch); j += 2; continue
                    except UnicodeDecodeError:
                        pass
                    break
                elif 0x20 <= d[j] < 0x7f:
                    s.append(chr(d[j])); j += 1
                else:
                    break
            t = ''.join(s)
            if sum(1 for c in t if c >= '가') >= 2:
                runs.append((i, t))
            i = max(j, i + 1)
        else:
            i += 1
    print(fn, enc, len(runs))
    for o, t in runs[:int(sys.argv[0] and 15)]:
        print(f'  {o:06x} {t}')
