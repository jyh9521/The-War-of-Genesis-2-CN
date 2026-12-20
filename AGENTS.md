# 维护说明

动手前先看 [README.md](README.md) 和 [docs/STATUS.md](docs/STATUS.md)，再按改动内容查对应文档。

| 改动 | 文档 |
|---|---|
| 译文、术语、图片文字 | [TRANSLATING.md](TRANSLATING.md)、[STYLE.md](locales/zh-CN/STYLE.md) |
| 程序补丁、字体、排版 | [TECHNICAL.md](TECHNICAL.md)、[docs/PITFALLS.md](docs/PITFALLS.md) |
| 文件格式 | [docs/FILE_FORMATS.md](docs/FILE_FORMATS.md) |
| 构建、检查 | [BUILDING.md](BUILDING.md) |
| 验收、问题 | [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)、[docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) |
| 第三方内容 | [LICENSING.md](LICENSING.md) |

约定：

- 原版文件只读。镜像、程序、存档和构建结果不进仓库。
- 字体只用 GameHanFont。
- 程序改动写进 `patch_exe.py` 或 `patch_ui.py`，每处都核对原字节；不手工改二进制。
- 译文改在 `locales/zh-CN`，不写进工具代码。
- 每次改动后运行 [BUILDING.md](BUILDING.md) 的检查，更新受影响的文档，再提交并推送。
- 离线检查通过不等于游戏内验证过，两者分开记录。
