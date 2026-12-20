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
| GC-013 | 给已有武器属性的角色再附魔时，出现怪异文字并卡住，按 ESC 才继续 | fix_pending_verification | high | original_game | 原版留下的调试停顿，已跳过；模拟器中 36 种属性组合都不再等待按键 |
| GC-014 | 有玩家报告用万·戴奇施放太阳光魔法后卡死 | open | high | original_game | 没有复现。太阳光和治疗之风的动画在模拟器里都能正常结束，没有越界写入；施法流程的代码里没有找到原因 |
| GC-015 | 有玩家报告太阳神殿一战，半藏撤退、雾散之后花屏，无法继续 | open | high | original_game | 没有复现。场景是 6-7B；切换天气和调色板的代码里没有找到原因，需要出问题前的存档 |
| GC-016 | 片头的两段动画播放过快 | fix_pending_verification | medium | environment | 播放器的延时依赖 DOSBox 没有准确模拟的硬件信号，已改用定时器；DOSBox 里单独测试延时准确 |
| GC-017 | 空存档位的“没有存档”偏到右边 | fix_pending_verification | cosmetic | localization | 坐标写成了有符号字节放不下的 128，变成负数；改为 127 |
| GC-018 | 战斗剧情字幕没有居中 | fix_pending_verification | cosmetic | localization | 照搬了韩文的行首空格，现在按译文宽度重新计算 |
| GC-019 | 大地图事件的对话框文字偏下 | fix_pending_verification | cosmetic | original_game | 没有说话人时第一行空着，正文上移 8 像素 |
| GC-020 | 人物移动过快 | fix_pending_verification | medium | environment | 战斗走路和大地图移动降到约一半，战斗地图滚动加了帧率上限；城镇事件里的走动没有改 |
| GC-021 | 商店的“卖出”和“丢弃”按钮显示为乱码 | fix_pending_verification | medium | localization | 提取文字时漏掉了这两条，已补上，并让文字在按钮里居中 |
| GC-022 | 三把剑的名字带英文 Chry | fix_pending_verification | low | localization | 改为“克律·艾琳娜”等，“克律”是克律萨俄耳的简称 |
| GC-023 | 战斗中习得魔法系等级或武器纹章时，系名和武器名是乱码 | fix_pending_verification | medium | localization | 11 个词存在程序代码段里，原来没有扫描这一段 |
| GC-024 | 更换译名后，个别名字因长度限制没有写全 | open | cosmetic | localization | 人物名和地图地名最多 5 个字：依露伽米尼斯、阿尔希奥尼亚、龙之气息山脉各少一个字；半兽人、哥布林、食人魔的统治者在名字栏里仍写作“领主” |

新问题按这些字段补充：章节和场景、复现步骤、预期和实际结果、提交号、原版是否相同。
