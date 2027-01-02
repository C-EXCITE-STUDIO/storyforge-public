# StoryForge · Developer reference

**StoryForge 0.8.0 · Windows x64** | Vue 3 · Flask · SQLite · Tauri 2

StoryForge is a local writing workspace for exploring the characters, relationships and events in a manuscript. Its main interface is in Traditional Chinese. Windows x64 builds and source code are available for testing.

StoryForge 讓作者從文稿建立世界觀類型、逐章提取人物與關係，並在本機保存故事資料。先用虛構短文試跑。部分工作台仍在開發，請勿把本程式作為唯一的文稿備份。

## 故事地圖與骨架再創作

從「全書編輯室」開啟稿件，按「故事地圖」查看分線章序、轉折、伏筆、人物卡及待查排序。可記錄本章目的、指定前因、調整待查權重。書籤和筆記隨工程保存，Ctrl+S 可下載。可選擇啟用一份未加密的本機暫存，請另外保留工程備份。

「骨架再創作」可下載移除故事文字的結構 JSON，也可透過「開啟書稿」重新載入。設定新題材、人物與分批事件，先試寫六章，核對後再續寫。生成會把骨架、新設定及新書標題與摘要傳送至設定的模型，可能按用量收費。請下載新書工程獨立編輯。

詳見 [0.6.0 操作、量化評測與跨題材測試](docs/p5-validation.md)。評測工具衡量引文、結構與版本差異，尚無讀者人氣預測。

## 全書編輯室

從首頁開啟 TXT、Markdown 或先前另存的 `.storyforge.json`，也可從時間線匯入主線快照。先審讀原稿，再從節奏、人物弧線、伏筆或結構建議跳到章節。選取試修段落，核對原文後再套用。工作稿可匯出 EPUB 3 和 DOCX。

請主動另存 JSON 保留原稿、工作稿與審讀結果。試修不會寫回推演資料。審讀和模型試修會把相關文字送到設定的模型服務，可能產生費用。詳見 [《潮汐欠條》78 章實測與限制](docs/p4-validation.md)。

## 推演室

在全書編輯室開啟 [末班車](docs/assets/last-bus.storyforge.json)，進入「推演室」。操作、資料邊界及評估方式見 [P6 測試紀錄](docs/p6-validation.md)。本機排序不需要金鑰。選用 Jev 時由啟動後端的環境提供 `TYPESAFE_API_KEY`，切勿把憑證填入人物或場景資料。測試可執行 `node storyforge-app/src/workspace/decisions.test.js`。

## 長篇工坊

[操作說明與實測](docs/p7-validation.md) · [長篇規則與讀者推理](docs/p7-reading.md)。批次流程在本機分階段存檔，決策需 TYPESAFE_API_KEY，寫作與審讀需配置 LLM_MODEL_NAME=gpt-6-luna 及相容端點。禁止將密鑰寫入工程。執行 node storyforge-app/src/workspace/production.test.js 和 node storyforge-app/src/workspace/knowledge.test.js 驗證離線流程。

## Windows 0.8.0

從 [GitHub Releases](https://github.com/C-EXCITE-STUDIO/storyforge-public/releases) 選擇 x64 的 EXE 或 MSI，擇一安裝。安裝檔未簽署，請先比對 SHA256SUMS-0.8.0.txt。需要 WebView2。啟動前請確認本機 5001 埠可用。

桌面資料預設存於 `%APPDATA%\com.storyforge.desktop`。可在該目錄另建 `.env`，設定 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL_NAME` 及模型分層。參考 [.env.example](.env.example)。環境變數優先，修改後重開程式。密鑰檔為明文，請勿分享資料目錄。

在「模擬」頁載入《潮汐欠條》範例，即可體驗三條時間線、逐線推進、分支改寫及中斷續寫。第十一章埋下三項伏筆，第十二章依 2008 → 1972 → 1936 的順序回收。自訂時間線可指定固定設定、禁用詞、埋設與回收原句、前因及回收前禁用語句。詳見 [操作、測試與限制](docs/p2-validation.md) 及 [上一版驗收](docs/p1-validation.md)。

### 語義審稿與人物追蹤

在模擬頁勾選「範例開啟語義審稿」，或在自訂時間線的「連貫性與伏筆」設定角色與審稿。可查看人物狀態、正文引文、待解線索與可能的回收來源。預設關閉。開啟後會將正文送交已配置的同一模型，每步含重寫和重審最多六次請求。請核對模型判斷及服務費用。

詳見 [0.4.0 長篇推演測試與已知限制](docs/p3-validation.md)。

## 從原始碼試用

使用 Python 3.12、uv 和 Node.js 24。在倉庫根目錄開啟兩個終端。第一個終端負責後端。

~~~powershell
cd backend
uv sync --locked --python 3.12
uv run --locked python -m unittest discover -v
uv run --locked python check_routes.py
uv run --locked python run.py
~~~

第二個終端啟動前端。

~~~powershell
cd storyforge-app
npm ci
npm run dev
~~~

開啟 http://127.0.0.1:3000/ 。後端健康檢查位於 http://127.0.0.1:5001/health 。請保持服務僅供本機使用。

**模型與資料**　首頁和離線測試不用金鑰。若要分析文稿，在倉庫根目錄複製 .env.example 為 .env，配置 LLM_API_KEY、LLM_BASE_URL 和所需模型，重啟後端。分層模型名稱見 backend/app/config.py。文稿和提示可能傳到你配置的服務並產生費用。不要提交 .env、資料庫、原始文稿或日誌。試用 Vault 請用空白副本。

**試跑路徑**　選擇 + New Project，輸入名稱，進入資料來源頁並展開「手動上傳」。用一份 UTF-8 純文字短文和一句分析要求生成本體。完成後重新整理確認專案名稱。測試使用固定模型回覆，不能代表真實生成品質。

## Verification and known gaps

- Run the two checks above from `backend`. The offline suite uses temporary files, SQLite and model fixtures. It covers upload rollback, chapter extraction and rebuild, scene draft and approval, interactive simulation, Markdown export, project reset and deletion, four projection steps, causal traversal, hints, style and Vault conflicts.
- The [route inventory](docs/routes.csv) matches 81 frontend method/path pairs to Flask. Run `python check_routes.py --write` to refresh it. This scan covers literal URLs in Vue and JavaScript. It cannot verify payloads or generated URLs.
- Vault sync manages descriptions of existing graph nodes under `StoryForge/<project_id>/`. Keep the first two lines intact. Changes on both sides are reported as conflicts. Ordinary Markdown notes supply backlinks. Simulation exports go to `90_模擬輸出/`. Use a disposable Vault for testing.
- Style checks run locally. Polishing cleans up spacing and repeated punctuation by default. Model-assisted edits require `WOSHI_ENABLE_LLM_POLISH=true` and a compatible style configuration.
- Project reset clears generated progress while keeping source files and author notes. Deleting removes the local project and its associated database rows. External notes remain. Back up both the project directory and SQLite before testing. They have separate storage and crash recovery is unverified.
- Desktop file selection and local Git commands require Tauri. Independent timelines use per-line checkpoints. See the [validation notes](docs/p1-validation.md) for recovery limits. Upgrades, uninstall behavior and compatibility across model providers still need wider testing.

## Windows desktop development

Run these commands from the repository root with a Windows x64 MSVC Rust toolchain, Windows build tools and WebView2. Stop the development server first so the desktop app can use both ports.

~~~powershell
cd backend
uv sync --locked --group build --python 3.12
cd ../storyforge-app
npm ci
npm run build
cd sidecar
../../backend/.venv/Scripts/python.exe -m PyInstaller --noconfirm storyforge-engine.spec
New-Item -ItemType Directory -Force ../src-tauri/binaries
Copy-Item dist/storyforge-engine.exe ../src-tauri/binaries/storyforge-engine-x86_64-pc-windows-msvc.exe
cd ../src-tauri
cargo check --locked
cd ..
npm run tauri -- build --bundles nsis,msi
~~~

Installers are written under the Cargo release bundle directory. Never embed a key in a binary or commit a local settings file.

## Source and contributions

This source tree was reconstructed from desktop sources and two local Windows build snapshots. Its history starts at recovery. The former social simulation stack is not required. Existing copyright notices and AGPL terms remain in force. See [NOTICE](NOTICE) and [LICENSE](LICENSE).

For contributions, include a minimal synthetic example, the expected result and test output. Do not post real manuscripts, access tokens, local paths or personal data. Report security concerns privately to the maintainer.
