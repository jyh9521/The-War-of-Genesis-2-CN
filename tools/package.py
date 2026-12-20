"""Build the hard-disk edition: a self-contained folder that needs no disc image.

  game/    installed files, localized files, and the maps, chapter data and
           animations that the original reads from the disc. The programs look in
           the game folder first, so no program change is needed for them.
  music/   the audio tracks as Ogg Vorbis files plus a track list. The game plays
           music by CD track number, so the list keeps the original numbering; its
           first track is an empty data track.

The archive contains the game, so it stays under /dist/ (ignored by git) and is for
the owner of the original disc only. Saves in play/ are not included.

Usage: package.py <original_dir> <patched_dir> <disc.cue> <dosbox_zip> <out.zip>
Needs ffmpeg in PATH.
"""
import os, re, shutil, struct, subprocess, sys, tempfile, zipfile

import build_play, extract_iso

NAME = '创世纪战2中文版'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LICENSES = {'GameHanFont-OFL.txt': 'third_party/GameHanFont/LICENSE',
            '译文许可.txt': 'LICENSE-translations.md'}
SECTOR = 2352
DATA_SECTORS = 300      # length of the empty data track: 4 seconds
README = """《创世纪战2》简体中文版（测试版，硬盘版）

1. 把整个压缩包解压到硬盘上，不要在压缩软件里直接运行。
2. 双击“开始游戏.bat”。
3. 第一次运行会先进入声卡设置，选“有”，确认端口 220、IRQ 7、DMA 1，听到测试音后选“是”。
4. 按 Alt+Enter 在全屏和小窗口之间切换。

不需要光盘或光盘镜像。music 文件夹是背景音乐，不要删除或改名。
存档在 game 文件夹里，更新版本前请先备份。

文字使用 GameHanFont 字体，游戏由 DOSBox Staging 运行，许可文件在 licenses 和 dosbox 文件夹。
游戏本身的权利属于原权利人。
"""


def track_starts(cue):
    """Start sector of every track, from the INDEX 01 lines."""
    text = open(cue, encoding='latin1').read()
    return [(int(m) * 60 + int(s)) * 75 + int(f)
            for m, s, f in re.findall(r'INDEX 01 (\d+):(\d+):(\d+)', text)]


def empty_iso(sectors=DATA_SECTORS):
    """ISO 9660 image with an empty root directory."""
    both16 = lambda v: struct.pack('<H', v) + struct.pack('>H', v)
    both32 = lambda v: struct.pack('<I', v) + struct.pack('>I', v)
    root = lambda name: (bytes([34, 0]) + both32(20) + both32(2048) + bytes([96, 1, 1, 0, 0, 0, 0])
                         + bytes([2, 0, 0]) + both16(1) + bytes([1, name]))
    date = b'0' * 16 + b'\0'
    pvd = (b'\x01CD001\x01\0' + b' ' * 32 + b'GENESIS2'.ljust(32) + bytes(8) + both32(sectors) + bytes(32)
           + both16(1) + both16(1) + both16(2048) + both32(10)
           + struct.pack('<II', 18, 0) + struct.pack('>II', 19, 0) + root(0)
           + b' ' * (128 * 4 + 37 * 3) + date * 4 + b'\x01\0')
    img = bytearray(sectors * 2048)
    img[16 * 2048:16 * 2048 + len(pvd)] = pvd
    img[17 * 2048:17 * 2048 + 7] = b'\xffCD001\x01'
    img[18 * 2048:18 * 2048 + 10] = b'\x01\0' + struct.pack('<IH', 20, 1) + b'\0\0'
    img[19 * 2048:19 * 2048 + 10] = b'\x01\0' + struct.pack('>IH', 20, 1) + b'\0\0'
    img[20 * 2048:20 * 2048 + 68] = root(0) + root(1)
    return bytes(img)


def build_music(cue, track, out):
    starts = track_starts(cue) + [os.path.getsize(track) // SECTOR]
    os.makedirs(out)
    with open(os.path.join(out, 'data.iso'), 'wb') as f:
        f.write(empty_iso())
    lines = ['FILE "data.iso" BINARY', '  TRACK 01 MODE1/2048', '    INDEX 01 00:00:00']
    with open(track, 'rb') as f:
        for n in range(2, len(starts)):
            f.seek(starts[n - 1] * SECTOR)
            pcm = f.read((starts[n] - starts[n - 1]) * SECTOR)
            name = f'track{n:02d}.ogg'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', '44100', '-ac', '2', '-i', '-',
                            '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '8', os.path.join(out, name)],
                           input=pcm, check=True)
            lines += [f'FILE "{name}" OGG', f'  TRACK {n:02d} AUDIO', '    INDEX 01 00:00:00']
    with open(os.path.join(out, 'music.cue'), 'w', encoding='ascii', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')


def copy_disc_files(track, game):
    """Disc files the installed game does not have; localized files are never replaced."""
    with tempfile.TemporaryDirectory() as tmp:
        iso = os.path.join(tmp, 'disc.iso')
        extract_iso.extract(track, iso, os.path.join(tmp, 'disc'))
        src, count = os.path.join(tmp, 'disc', 'GENESIS2'), 0
        for d, _, files in os.walk(src):
            for n in files:
                dst = os.path.join(game, os.path.relpath(d, src), n)
                if not os.path.exists(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copyfile(os.path.join(d, n), dst)
                    count += 1
    print(f'{count} disc files added to the game folder')


def main(orig, patched, cue, dbzip, out):
    track = os.path.join(os.path.dirname(os.path.abspath(cue)), 'Genesis2.bin')
    base = os.path.dirname(os.path.abspath(out))
    os.makedirs(base, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        top = os.path.join(tmp, NAME)
        build_play.main(orig, patched, cue, dbzip, top)
        copy_disc_files(track, os.path.join(top, 'game'))
        build_music(cue, track, os.path.join(top, 'music'))
        build_play.write_launcher(top, r'music\music.cue')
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
            count, size = len(z.namelist()), sum(i.file_size for i in z.infolist())
        os.replace(part, out)
    print(f'{out}: {count} files, {os.path.getsize(out)} bytes, {size} bytes unpacked')


if __name__ == '__main__':
    main(*sys.argv[1:6])
