"""Build a clean, self-contained copy of the playable folder and zip it.

The archive contains the game and the disc image, so it stays under /dist/ (ignored
by git) and is for the owner of the original disc only. Saves in play/ are not included.

Usage: package.py <original_dir> <patched_dir> <disc.cue> <dosbox_zip> <out.zip>
"""
import os, shutil, sys, tempfile, zipfile

import build_play

NAME = '创世纪战2中文版'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LICENSES = {'GameHanFont-OFL.txt': 'third_party/GameHanFont/LICENSE',
            '译文许可.txt': 'LICENSE-translations.md'}
README = """《创世纪战2》简体中文版（测试版）

1. 把整个压缩包解压到硬盘上，不要在压缩软件里直接运行。
2. 双击“开始游戏.bat”。
3. 第一次运行会先进入声卡设置，选“有”，确认端口 220、IRQ 7、DMA 1，听到测试音后选“是”。
4. 按 Alt+Enter 在全屏和小窗口之间切换。

disc 文件夹是光盘镜像，背景音乐从这里播放，不要删除或改名。
存档在 game 文件夹里，更新版本前请先备份。

文字使用 GameHanFont 字体，游戏由 DOSBox Staging 运行，许可文件在 licenses 和 dosbox 文件夹。
游戏本身的权利属于原权利人。
"""


def main(orig, patched, cue, dbzip, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(out))) as tmp:
        top = os.path.join(tmp, NAME)
        disc = os.path.join(top, 'disc')
        os.makedirs(disc)
        for n in ('Genesis2.cue', 'Genesis2.bin'):
            shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(cue)), n), os.path.join(disc, n))
        build_play.main(orig, patched, os.path.join(disc, 'Genesis2.cue'), dbzip, top)
        os.makedirs(os.path.join(top, 'licenses'))
        for n, src in LICENSES.items():
            shutil.copyfile(os.path.join(ROOT, src), os.path.join(top, 'licenses', n))
        with open(os.path.join(top, '使用说明.txt'), 'w', encoding='utf-8-sig', newline='\r\n') as f:
            f.write(README)
        part = out + '.part'
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for d, dirs, files in os.walk(top):
                dirs.sort()
                for n in sorted(files):
                    p = os.path.join(d, n)
                    z.write(p, os.path.relpath(p, tmp))
        with zipfile.ZipFile(part) as z:
            bad = z.testzip()
            if bad:
                raise SystemExit(f'archive check failed: {bad}')
            count = len(z.namelist())
        os.replace(part, out)
    print(f'{out}: {count} files, {os.path.getsize(out)} bytes')


if __name__ == '__main__':
    main(*sys.argv[1:6])
