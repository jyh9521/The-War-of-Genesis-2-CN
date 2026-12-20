# 《创世纪战2》简体中文汉化

韩国 SOFTMAX 1996 年的 DOS 战棋角色扮演游戏《창세기전 2》（The War of Genesis II）的简体中文补丁工程。工具从自己手里的原版光盘镜像生成中文版文件，再配好 DOSBox Staging，双击就能玩。

**当前状态：测试版。** 文本已全部回填，离线检查通过；游戏内只验证过开头部分，后续章节还没有完整跑过。仓库里没有游戏文件，目前也没有提供打包好的下载，需要按下面的步骤自己构建。

## 需要准备

- 韩文原版光盘镜像 `Genesis2.bin` 和 `Genesis2.cue`。只支持 [inputs.tsv](inputs.tsv) 里记录的这一版，校验不符时构建会直接停止。
- 64 位 Windows 和 Python 3。
- [DOSBox Staging 0.83.1](https://github.com/dosbox-staging/dosbox-staging/releases/tag/v0.83.1) 的 Windows 便携版压缩包。

具体命令见 [BUILDING.md](BUILDING.md)。

## 开始游戏

构建完成后，双击 `play` 文件夹里的 `开始游戏.bat`。游戏以无边框全屏窗口运行，按 Alt+Enter 可以切换成小窗口。光盘音乐从镜像播放，所以镜像要留在原来的位置。

重新构建会更新程序和文本，不会动 `play/game` 里的存档。在旧版本里存的档，世界地图地名会保留存档时的英文，进入下一章后变成中文。

## 汉化内容

| 内容 | 数量 | 情况 |
|---|---|---|
| 战斗剧情、旁白和任务说明 | 4825 条 | 已翻译，已对照原文校对 |
| 城镇和剧情对话 | 2017 条 | 已翻译，已对照原文校对 |
| 程序内文字：菜单、提示、职业、魔法 | 1106 条 | 玩家看得到的已翻译，调试用文字保留原文 |
| 人名、物品名 | 539 条 | 已翻译，待校对 |
| 世界地图地名 | 133 条 | 已翻译，待校对 |
| 画在图片里的英文 | 80 处 | 已重绘，包括按钮按下的状态 |
| 开场动画 | 232 帧 | 对白、回合提示和地图地名已重画 |

没有处理的部分：标志图里的 Genesis II，LV、HP、MP、EXP、MR、TP 等缩写，以及必杀技图标上的汉字。问题清单见 [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md)。

## 文档

- [BUILDING.md](BUILDING.md)：构建和检查
- [docs/GLOSSARY.md](docs/GLOSSARY.md)：名词表
- [TRANSLATING.md](TRANSLATING.md)：修改译文
- [TECHNICAL.md](TECHNICAL.md)：程序改动的原理
- [docs/FILE_FORMATS.md](docs/FILE_FORMATS.md)：文件格式
- [docs/PITFALLS.md](docs/PITFALLS.md)：踩过的坑
- [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)：验收记录
- [docs/STATUS.md](docs/STATUS.md)：进度

报告问题时请写明章节、场景、截图和提交号，并说明原版是否也有同样的现象。

## 许可

代码使用 [MIT](LICENSE)，译文使用 [CC BY-SA 4.0](LICENSE-translations.md)，字体 [GameHanFont](https://github.com/kiler398/GameHanFont) 使用 OFL-1.1。游戏本身的权利属于原权利人。详见 [LICENSING.md](LICENSING.md)。
