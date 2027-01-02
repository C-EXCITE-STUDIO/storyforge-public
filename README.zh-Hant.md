**推演室** · [下載三場戲範例](docs/assets/last-bus.storyforge.json)，從全書編輯室開啟。試著加入折凳，觀察可行行動，再追查受影響的章節。本機排序可離線使用，選用 Jev 會在確認後送出畫面列出的決策欄位，可能產生費用。

**長篇工坊** · [下載三場戲示例](docs/assets/last-bus-p7.storyforge.json)，進入全書編輯室 → 長篇工坊。用引文校準人物，選用 Jev 多輪決策，拼接骨架並收集離線試讀回執。批量寫章及審讀指定 GPT 6 Luna，網路服務可能收費。

![StoryForge — Map a story. Write another world.](docs/assets/social.jpg)

[English](README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md)

# StoryForge

開源的長篇小說桌面工作台。沿著時間線追蹤伏筆、檢查角色選擇，或把寫好的故事拆成匿名骨架，試寫另一個世界。支援 EPUB 3 與 DOCX 匯出。

**[體驗互動故事地圖](https://c-excite-studio.github.io/storyforge-public/)** · **[Windows x64 · v0.8.0](https://github.com/C-EXCITE-STUDIO/storyforge-public/releases/tag/v0.8.0)**　 ·　[AGPL-3.0](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/LICENSE)

## 不用模型，先試一張故事地圖

1. 從發行頁選擇 EXE 或 MSI，核對 SHA-256。安裝檔未簽署，需要 WebView2 與可用的 5001 埠。
2. 開啟 [78 章匿名骨架](docs/assets/frame.json)，按 Download raw file。
3. 在「全書編輯室 → 開啟書稿」載入 JSON，進入「故事地圖」。試著找到第 34 和 36 章，看看這一輪的兩條線如何交換順序。

**推演室** · [下載三場戲範例](docs/assets/last-bus.storyforge.json)，從全書編輯室開啟。試著加入折凳，觀察可行行動，再追查受影響的章節。本機排序可離線使用，選用 Jev 會在確認後送出畫面列出的決策欄位，可能產生費用。

**長篇工坊** · [下載三場戲示例](docs/assets/last-bus-p7.storyforge.json)，進入全書編輯室 → 長篇工坊。用引文校準人物，選用 Jev 多輪決策，拼接骨架並收集離線試讀回執。批量寫章及審讀指定 GPT 6 Luna，網路服務可能收費。

![StoryForge 0.6.0 · Editor](docs/assets/editor.png)

## 同一副骨架，兩個世界。

![Story DNA · A ferry and an esports arena](docs/assets/worlds.png)

《潮汐欠條》是一部 131,094 字的歷史懸疑小說。《替補的耳朵》是 20,929 字的電競試作。兩書共用 78 個章位、三條線、六個轉折位置與 28 組伏筆安排，但人物、場景與衝突各自重建。

第一稿在第 6 章就公布了亞軍。第二稿加入每批事件目標後，結果留到了第 72 章。這項測試觀察了揭露時機，未驗證所有伏筆是否成立或讀者是否喜愛。

匿名骨架只含數字與布林欄位。完整小說未隨倉庫發布。

## 使用自己的稿件

請另存工程。模型審讀和生成會把相關內容傳送至設定的服務，可能收費。選用的瀏覽器暫存只保存一份未加密快照。

[Development](DEVELOPMENT.md) · [Test report](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/docs/p7-validation.md) · [Issues](https://github.com/C-EXCITE-STUDIO/storyforge-public/issues) · [NOTICE](https://github.com/C-EXCITE-STUDIO/storyforge-public/blob/v0.8.0/NOTICE)
