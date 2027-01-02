**推演室** · [下载三场戏示例](docs/assets/last-bus.storyforge.json)，从全书编辑室打开。试着加入折凳，观察可选行动，再追查受影响的章节。本地排序可离线使用，选用 Jev 会在确认后发送界面列出的决策字段，可能产生费用。

**长篇工坊** · [下载三场戏示例](docs/assets/last-bus-p7.storyforge.json)，进入全书编辑室 → 长篇工坊。用引文校准人物，选用 Jev 多轮决策，拼接骨架并收集离线试读回执。批量写章及审读指定 GPT 6 Luna，网络服务可能收费。

![StoryForge — Map a story. Write another world.](docs/assets/social.jpg)

[English](README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md)

# StoryForge

开源的长篇小说桌面工作台。沿着时间线追踪伏笔、检查角色选择，或把写好的故事拆成匿名骨架，试写另一个世界。支持 EPUB 3 和 DOCX 导出。

**[体验互动故事地图](https://c-excite-studio.github.io/storyforge-public/)** · **[Windows x64 · v0.8.0](https://github.com/C-EXCITE-STUDIO/storyforge-public/releases/tag/v0.8.0)**　 ·　[AGPL-3.0](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/LICENSE)

## 不用模型，先试一张故事地图

1. 从发布页选择 EXE 或 MSI，核对 SHA-256。安装文件未签名，需要 WebView2 和可用的 5001 端口。
2. 打开 [78 章匿名骨架](docs/assets/frame.json)，点击 Download raw file。
3. 界面为繁体中文。在「全書編輯室 → 開啟書稿」载入 JSON，进入「故事地圖」。找到第 34 和 36 章，看看这一轮的两条线如何交换顺序。

**推演室** · [下载三场戏示例](docs/assets/last-bus.storyforge.json)，从全书编辑室打开。试着加入折凳，观察可选行动，再追查受影响的章节。本地排序可离线使用，选用 Jev 会在确认后发送界面列出的决策字段，可能产生费用。

**长篇工坊** · [下载三场戏示例](docs/assets/last-bus-p7.storyforge.json)，进入全书编辑室 → 长篇工坊。用引文校准人物，选用 Jev 多轮决策，拼接骨架并收集离线试读回执。批量写章及审读指定 GPT 6 Luna，网络服务可能收费。

![StoryForge 0.6.0 · Editor](docs/assets/editor.png)

## 同一个骨架，两个世界。

![Story DNA · A ferry and an esports arena](docs/assets/worlds.png)

《潮汐欠条》是一部 131,094 字的历史悬疑小说。《替补的耳朵》是 20,929 字的电竞试作。两书共用 78 个章位、三条线、六个转折位置和 28 组伏笔安排，人物、场景和冲突各自重建。

第一稿在第 6 章就公布了亚军。第二稿加入每批事件目标后，结果留到了第 72 章。这项测试观察了揭露时机，未验证所有伏笔是否成立或读者是否喜爱。

匿名骨架只含数字与布尔字段。完整小说未随仓库发布。

## 使用自己的稿件

请另存工程。模型审读和生成会把相关内容发送至配置的服务，可能收费。可选的浏览器缓存只保存一份未加密快照。

[Development](DEVELOPMENT.md) · [Test report](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/docs/p7-validation.md) · [Issues](https://github.com/C-EXCITE-STUDIO/storyforge-public/issues) · [NOTICE](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/NOTICE)
