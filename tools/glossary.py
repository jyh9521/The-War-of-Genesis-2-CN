"""Glossary (locales/zh-CN/glossary.tsv): the single source for proper names and terms.

Usage: glossary.py build     write docs/GLOSSARY.md
       glossary.py check     the page is current and every name table follows the glossary
       glossary.py report    dialogue lines whose source holds a term but whose target does not
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOC = os.path.join(ROOT, 'locales', 'zh-CN')
PAGE = os.path.join(ROOT, 'docs', 'GLOSSARY.md')
INTRO = """# 名词表

人名、地名、职业、道具、魔法等专有名词的统一译法，共 {n} 条。剧情、对话、菜单和图片都以此为准。

本页由 [glossary.tsv](../locales/zh-CN/glossary.tsv) 生成。修改译名时先改这个文件，再运行 `python tools/glossary.py build`。
"""


def load():
    rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(LOC, 'glossary.tsv'), encoding='utf-8')]
    if rows[0] != ['category', 'source', 'english', 'target', 'note'] or any(len(r) != 5 for r in rows):
        raise SystemExit('glossary.tsv: five columns expected')
    return rows[1:]


def page(rows):
    out, groups = [INTRO.format(n=len(rows))], {}
    for r in rows:
        groups.setdefault(r[0], []).append(r)
    for name, items in groups.items():
        cols = [i for i, t in ((1, '韩文原文'), (2, '英文原文'), (3, '译名'), (4, '备注')) if any(r[i] for r in items)]
        head = {1: '韩文原文', 2: '英文原文', 3: '译名', 4: '备注'}
        out += [f'\n## {name}（{len(items)}）\n', '| ' + ' | '.join(head[i] for i in cols) + ' |', '|' + '---|' * len(cols)]
        out += ['| ' + ' | '.join(r[i].replace('|', '\\|') for i in cols) + ' |' for r in items]
    return '\n'.join(out) + '\n'


def squeeze(s):
    return re.sub(r'\s', '', s)


def check(rows):
    bad = []
    if open(PAGE, encoding='utf-8').read() != page(rows):
        bad.append('docs/GLOSSARY.md is out of date')
    unit = {squeeze(r[1]): r[3] for r in rows if r[1] and r[0] in ('人物', '兵种与怪物', '身份称谓')}
    item = {squeeze(r[1]): r[3] for r in rows if r[0] == '道具'}
    english = {(r[0], r[2]): r[3] for r in rows if r[2]}
    done = lambda cat: (e for e in C.load(os.path.join(LOC, 'catalog', cat + '.json')) if e['disposition'] == 'translated')
    for e in done('names'):
        want = (item if e['id'].startswith('item') else unit).get(squeeze(e['source']))
        if want and e['target'] != want:
            bad.append(f"{e['id']}: {e['target']} / {want}")
    for e in done('exe'):
        kind = '职业' if 'class name' in e['context'] else '魔法' if 'spell name' in e['context'] else None
        if kind and english.get((kind, e['source'].strip())) != e['target']:
            bad.append(f"{e['id']}: {e['target']} / {english.get((kind, e['source'].strip()))}")
    for e in done('places'):
        if e['target'] not in {t for (c, _), t in english.items() if c == '地图地名'}:
            bad.append(f"{e['id']}: {e['target']}")
    if bad:
        raise SystemExit('\n'.join(bad))
    print(f'glossary PASS: {len(rows)} terms')


def report(rows):
    terms = sorted({(s, r[3]) for r in rows if r[0] not in ('身份称谓', '兵种与怪物') for s in r[1].split('/') if len(s) > 2},
                   key=lambda t: -len(t[0]))
    for cat in ('sce', 'talk'):
        for e in C.load(os.path.join(LOC, 'catalog', cat + '.json')):
            src = squeeze(e['source'])
            for s, t in terms:
                if e['disposition'] == 'translated' and squeeze(s) in src:
                    if t not in e['target'].replace('\n', ''):
                        print(f"{e['id']}\t{s}={t}\t{e['target']!r}")
                    src = src.replace(squeeze(s), ' ')


if __name__ == '__main__':
    cmd, rows = sys.argv[1], load()
    if cmd == 'build':
        open(PAGE, 'w', encoding='utf-8', newline='\n').write(page(rows))
        print(f'{len(rows)} terms -> docs/GLOSSARY.md')
    else:
        {'check': check, 'report': report}[cmd](rows)
