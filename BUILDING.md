# 构建

以下命令在仓库根目录的 PowerShell 里执行，环境为 64 位 Windows 11 和 Python 3.15.2。依赖版本固定在 `requirements.txt`。

## 准备

1. 把 `Genesis2.bin` 和 `Genesis2.cue` 放进 `Original Game iso` 文件夹。
2. 把 `dosbox-staging-windows-x64-v0.83.1.zip` 放进 `third_party/downloads`。构建会核对它的 SHA-256。
3. 安装依赖：

```powershell
python -m pip install -r requirements.txt
```

## 解出原版文件

```powershell
python tools/extract_iso.py "Original Game iso/Genesis2.bin" work/genesis2.iso work/disc
python tools/arj_extract.py work/disc/DOSINST.ARJ work/dos
python tools/inputs.py check work/dos "Original Game iso"
```

最后一条应输出 `829 original files match inputs.tsv`。原版文件只读取，不修改。

## 生成中文版

```powershell
python tools/build_all.py work/dos work/out
python tools/build_play.py work/dos work/out "Original Game iso/Genesis2.cue" third_party/downloads/dosbox-staging-windows-x64-v0.83.1.zip play
```

`work/out` 每次都会清空重建，里面只有改动过的文件。`play` 是可以直接运行的文件夹，重复构建时保留其中的存档；构建前先退出游戏。

## 打包硬盘版

```powershell
python tools/package.py work/dos work/out "Original Game iso/Genesis2.cue" third_party/downloads/dosbox-staging-windows-x64-v0.83.1.zip dist/创世纪战2中文版-硬盘版.zip
```

需要 PATH 里有 ffmpeg，用来把光盘音乐转成 Ogg Vorbis。压缩包解压后不再需要光盘镜像，也不含 `play` 里的存档。里面有完整的游戏文件，只供持有原版的人自己使用，不要上传或公开分发。`dist` 不进入 Git。

## 检查

```powershell
python -m unittest discover -s tests
python tools/check_catalogs.py
python tools/glossary.py check
python tools/emu_text.py work/out work/dos
python tools/emu_ui.py work/out work/emu_ui.png
python tools/emu_fixes.py work/dos work/out
python tools/emu_delay.py work/dos work/out
python tools/emu_pace.py work/out
python tools/image_text.py sheet work/dos locales/zh-CN/images.json work/out work/images.png
python tools/inputs.py digest work/out
python tools/intro.py verify work/disc/GENESIS2/SOFTMAX.FLI locales/zh-CN/intro.json play/game/SOFTMAX.FLI
python tools/check_docs.py
python tools/check_doc_voice.py
```

`emu_text.py` 和 `emu_ui.py` 在模拟器里单独执行改过的绘字函数，不启动游戏。`emu_fixes.py` 用同样的方法对比原版和中文版，确认重复附魔等情况不再停下来等按键。`emu_delay.py` 检查片头动画的延时长度。`emu_pace.py` 检查地图滚动和大地图移动的帧率，以及对话框正文的位置。`image_text.py sheet` 输出每张图片改前改后的对比。`inputs.py digest` 输出整个构建结果的摘要，同样的输入和提交应得到同样的值。
