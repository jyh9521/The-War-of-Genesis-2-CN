"""Manifest of the original files: path, size, SHA-256 and role.

Usage: inputs.py write <original_dir> <built_dir> <disc_dir>   create inputs.tsv
       inputs.py check <original_dir> [disc_dir]               verify (used by build_all.py)
       inputs.py digest <dir>                                   one SHA-256 over all paths and contents
"""
import hashlib, os, sys

MANIFEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'inputs.tsv')
DISC = {'Genesis2.bin': 'disc image, mounted as drive D', 'Genesis2.cue': 'track list of the disc image'}
EXTRA = {'GENESIS.PAL': 'palette for sprite text', 'NEWASCII.FNT': 'single-byte font, read by the text check'}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def write(orig, built, disc):
    rows = [('disc/' + n, os.path.join(disc, n), r) for n, r in DISC.items()]
    names = [os.path.relpath(os.path.join(d, f), built).replace(os.sep, '/') for d, _, fs in os.walk(built) for f in fs]
    rows += [('game/' + n, os.path.join(orig, n), EXTRA.get(n, 'replaced by the build')) for n in sorted(names + list(EXTRA))]
    with open(MANIFEST, 'w', encoding='utf-8', newline='\n') as f:
        f.write('path\tsize\tsha256\trole\n')
        for n, p, r in rows:
            f.write(f'{n}\t{os.path.getsize(p)}\t{sha(p)}\t{r}\n')
    print(len(rows), 'files listed')


def check(orig, disc=None):
    bad = n = 0
    for line in open(MANIFEST, encoding='utf-8').read().splitlines()[1:]:
        name, size, digest, _ = line.split('\t')
        kind, rel = name.split('/', 1)
        root = {'disc': disc, 'game': orig}[kind]
        if root is None:
            continue
        p = os.path.join(root, rel)
        n += 1
        if not os.path.isfile(p) or os.path.getsize(p) != int(size) or sha(p) != digest:
            print('input differs:', name)
            bad += 1
    if bad:
        raise SystemExit(f'{bad} of {n} original files are missing or different')
    print(n, 'original files match inputs.tsv')


def digest(root):
    rows = sorted((os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/'), sha(os.path.join(d, f)))
                  for d, _, fs in os.walk(root) for f in fs)
    print(len(rows), 'files', hashlib.sha256(''.join(f'{n}\t{h}\n' for n, h in rows).encode()).hexdigest())


if __name__ == '__main__':
    {'write': write, 'check': check, 'digest': digest}[sys.argv[1]](*sys.argv[2:])
