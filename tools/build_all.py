"""Build every localized game file from the original install and the catalogs.

Usage: build_all.py <original_dir> <out_dir>
"""
import glob, os, shutil, subprocess, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(os.path.dirname(TOOLS), 'locales', 'zh-CN', 'catalog')
FONT = os.path.join(os.path.dirname(TOOLS), 'third_party', 'GameHanFont', 'dist')


def run(tool, *args):
    subprocess.run([sys.executable, os.path.join(TOOLS, tool), *args], check=True)


def cat(name):
    return os.path.join(CAT, name + '.json')


def main(orig, out):
    if os.path.abspath(out) == os.path.abspath(orig):
        raise SystemExit('output must not be the original directory')
    run('inputs.py', 'check', orig)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    o = lambda *p: os.path.join(orig, *p)
    t = lambda *p: os.path.join(out, *p)
    font = lambda n: os.path.join(FONT, n, f'GameHanFont-{n}.hex')
    run('make_font.py', '--hex', font('16px-bold'), '--hex12', font('12px'), '--hex10', font('10px'), '-o', t('NEWHAN.FNT'))
    run('patch_exe.py', orig, out)
    run('exe_strings.py', 'build', orig, cat('exe'), out)
    run('talk_tbl.py', 'build', o('TALK.TBL'), cat('talk'), t('TALK.TBL'))
    run('names.py', 'items', cat('names'), o('ITEM.DAT'), t('ITEM.DAT'))
    run('names.py', 'units', cat('names'), o('BLACKBOX.DEF'), out)
    run('names.py', 'units', cat('names'), o('CSTLDATA'), t('CSTLDATA'))
    run('names.py', 'events', cat('names'), o('CSTLDATA'), t('CSTLDATA'))
    run('sce_text.py', 'build', o('SCENARIO'), cat('sce'), t('SCENARIO'))
    run('names.py', 'units', cat('names'), t('SCENARIO'), t('SCENARIO'))
    run('image_text.py', 'build', orig, os.path.join(os.path.dirname(CAT), 'images.json'), out)
    run('places.py', 'build', orig, cat('places'), out)
    for d in ('CSTLDATA', 'CHAPDATA', 'SCENARIO'):
        for f in glob.glob(t(d, '*')):
            if not os.path.isfile(o(d, os.path.basename(f))):
                raise SystemExit('unexpected file: ' + f)


if __name__ == '__main__':
    main(*sys.argv[1:3])
