# 翻译

译文在 `locales/zh-CN`：

| 文件 | 内容 | 长度限制 |
|---|---|---|
| `catalog/sce.json` | 战斗剧情 | 每行 32 字节，3 行，总长 100 字节；旁白 191 字节；任务说明每行 24 字节，7 行 |
| `catalog/talk.json` | 城镇和剧情对话 | 每行 26 字节，自动换行，每页 4 行 |
| `catalog/exe.json` | 程序内文字 | `context` 里的 slot 字节数 |
| `catalog/names.json` | 人名和物品名 | 人物 10 字节，村民 20 字节，物品 15 字节 |
| `catalog/places.json` | 地图地名 | 10 字节，即 5 个汉字 |
| `images.json` | 图片里的文字和绘制步骤 | 以对比图为准 |
| `glossary.tsv` | 名词表，网页版是 [docs/GLOSSARY.md](docs/GLOSSARY.md) | |

一个汉字占 2 字节，字符必须在 GB2312 内，间隔号写 `·`。标点和语气规则见 [STYLE.md](locales/zh-CN/STYLE.md)，其中非剧情、非对话的句子没有逗号或顿号时，句末不加句号。

每条记录的 `source` 和 `source_sha256` 不要改。改 `target` 后把 `disposition` 设为 `translated`，`review` 设为 `needs_review`，对照原文重读无误后再改为 `reviewed`，并把 `review_source_sha256` 写成当前的 `source_sha256`；保留原文时用 `keep_source` 并写明 `reason`。

译名以 `glossary.tsv` 为准，剧情、地图和人名表里要一致。新增或修改译名时先改它，再运行 `python tools/glossary.py build`；`glossary.py report` 列出原文有某个名词、译文里却没有对应译名的对话。改完运行：

```powershell
python tools/check_catalogs.py
python tools/glossary.py check
python tools/build_all.py work/dos work/out
```

超长、编码不支持、原文变化都会让构建停止，并指出具体条目。

图片里的文字按 `images.json` 的步骤绘制：先用 `clear`、`grow` 或 `clone` 去掉原来的字，再用 GameHanFont 写上中文。改完用 `image_text.py sheet` 看对比图。
