# 已知问题

状态、严重程度和归因分开记录。“待验证”表示代码已改、离线检查通过，还没有在游戏里确认。

| 编号 | 问题 | 状态 | 严重程度 | 归因 | 说明 |
|---|---|---|---|---|---|
| GC-001 | 主菜单文字没有对齐 | fix_pending_verification | cosmetic | localization | 四行改为以屏幕中线居中 |
| GC-002 | 世界地图地名和剩余天数是英文 | fix_pending_verification | medium | localization | 旧存档里的地名到下一章才会更新 |
| GC-003 | 战斗中的等待、士气、传送等提示是英文 | fix_pending_verification | medium | localization | 包括图片文字和浮动提示 |
| GC-004 | 角色、转职、装备、选项画面和职业名是英文 | fix_pending_verification | medium | localization | |
| GC-005 | 存档读档画面的空位显示 NOT SAVED | fix_pending_verification | medium | localization | |
| GC-006 | 开头第二段剧情的人名乱码 | fix_pending_verification | high | localization | 名字在 `.EVE` 文件里，已回填 351 处 |
| GC-007 | 开头洞窟一段没有背景音乐 | wont_fix | low | original_game | 已从场景数据和程序代码确认，原版就是无音乐 |
| GC-008 | 开场动画里的对白、回合提示和地名没有汉化 | fix_pending_verification | low | localization | 逐帧重画 232 帧，改好的动画放在游戏目录 |
| GC-009 | 部分译文未经第二遍校对 | open | low | localization | 剧情和对话已对照原文校对；程序文字、名字和地名的 `review` 仍为待校对 |
| GC-010 | 后续章节没有在游戏内跑过 | open | medium | unknown | 换行、溢出和流程都需要实测 |
| GC-011 | 退出等按钮按下后变回英文 | fix_pending_verification | low | localization | 按下状态的图片在 `CHP.EXE` 和 `PACK.EXE` 里 |
| GC-012 | 任务说明里的战斗目标是韩文编码，显示为乱码 | fix_pending_verification | medium | localization | 文字在 SCE 文件头，共 108 条 |

新问题按这些字段补充：章节和场景、复现步骤、预期和实际结果、提交号、原版是否相同。
