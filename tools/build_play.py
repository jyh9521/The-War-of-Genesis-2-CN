"""Assemble the one-click playable folder from local inputs.

  play/game      installed game files (DOSINST.ARJ) + localized files
  play/game/SOFTMAX.FLI  opening animation from the disc with the text redrawn;
                 the game looks here before it looks on the disc
  play/dosbox    DOSBox Staging (official portable build, unmodified)
  play/genesis2.conf, play/开始游戏.bat
The disc image is mounted from its original place and is never written.

Usage: build_play.py <original_dir> <patched_dir> <disc.cue> <dosbox_zip> <out_dir>
"""
import glob, hashlib, os, shutil, sys, tempfile, zipfile

import extract_iso, intro

INTRO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'locales', 'zh-CN', 'intro.json')

DOSBOX_SHA256 = '22026101687c74f6d7b5443a114a3236f419d3651b20d09aec973031e8a1aec0'

CONF = """# DOSBox Staging settings for this game
[sdl]
# borderless full-screen window; Alt+Enter switches to a small frameless window
fullscreen = on
fullscreen_mode = forced-borderless
window_decorations = off
window_size = 1280x960

[dosbox]
machine = svga_s3
memsize = 16

[sblaster]
sbtype = sb16
sbbase = 220
irq = 7
dma = 1

[autoexec]
@echo off
mount c game
imgmount d "{cue}" -t iso
c:
gene2.com
exit
"""

BAT = '@echo off\r\ncd /d "%~dp0"\r\nstart "" dosbox\\dosbox.exe --noprimaryconf --nolocalconf --conf genesis2.conf\r\n'


def main(orig, patched, cue, dbzip, out):
    if hashlib.sha256(open(dbzip, 'rb').read()).hexdigest() != DOSBOX_SHA256:
        raise SystemExit('DOSBox archive: SHA-256 mismatch')
    if not os.path.isfile(cue):
        raise SystemExit(f'disc image not found: {cue}')
    game, db = os.path.join(out, 'game'), os.path.join(out, 'dosbox')
    # saves and GAME.CFG created by the player are kept: files are only added/overwritten
    shutil.copytree(orig, game, dirs_exist_ok=True)
    shutil.copytree(patched, game, dirs_exist_ok=True)
    track, = glob.glob(os.path.join(os.path.dirname(os.path.abspath(cue)), 'Genesis2.bin'))
    with tempfile.TemporaryDirectory() as tmp:
        fli = os.path.join(tmp, 'SOFTMAX.FLI')
        with open(fli, 'wb') as w:
            w.write(extract_iso.read_file(track, 'GENESIS2/SOFTMAX.FLI'))
        intro.build(fli, INTRO, os.path.join(game, 'SOFTMAX.FLI'))
    with zipfile.ZipFile(dbzip) as z:
        for i in z.infolist():
            rel = i.filename.split('/', 1)[1] if '/' in i.filename else ''
            if not rel or i.is_dir():
                continue
            dst = os.path.abspath(os.path.join(db, rel))
            assert dst.startswith(os.path.abspath(db) + os.sep)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with z.open(i) as s, open(dst, 'wb') as d:
                shutil.copyfileobj(s, d)
    write_launcher(out, os.path.relpath(cue, out))
    print('ready:', os.path.abspath(out))


def write_launcher(out, rel_cue):
    open(os.path.join(out, 'genesis2.conf'), 'w', encoding='utf-8', newline='\r\n').write(CONF.format(cue=rel_cue))
    open(os.path.join(out, '开始游戏.bat'), 'w', encoding='ascii', newline='').write(BAT)


if __name__ == '__main__':
    main(*sys.argv[1:6])
