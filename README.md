# StoryForge

**Developer preview · 開發預覽** | Vue 3 · Flask · SQLite · Tauri 2

StoryForge is a local writing workspace for exploring the characters, relationships and events in a manuscript. Its main interface is in Traditional Chinese. The source preview is intended for contributors. There is no supported installer yet.

StoryForge 讓作者從文稿建立世界觀類型、逐章提取人物與關係，並在本機保存故事資料。先用虛構短文試跑。部分工作台仍在開發，請勿把此預覽版作為唯一的文稿備份。

## 開始試用

使用 Python 3.12、uv 和 Node.js 24。在倉庫根目錄開啟兩個終端。第一個終端負責後端。

~~~powershell
cd backend
uv sync --locked --python 3.12
uv run --locked python test_workflow.py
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

- Offline tests cover health, origin filtering, missing input, text windows and a project-to-graph workflow with model responses replaced by fixtures. File I/O, HTTP handlers, background chapter work and SQLite are real.
- The browser workspace and API use separate ports. Desktop Vault and local Git commands require Tauri. Do not expose the development server to the network.
- Some UI actions for causal traversal, scene history, consciousness sessions, foreshadowing, graph events, style editing and Vault synchronization still have no matching HTTP handler. See [the route inventory](docs/routes.csv). A static match does not verify the payload or behavior.
- Project files and SQLite use separate storage. Deleting a project may leave database records. Back up both before testing. Long runs, live providers, installation, updates and crash recovery still need validation.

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
~~~

The Windows sidecar and Rust compile check are separate from a complete desktop installation. For desktop model calls, provide configuration through the launch environment. Never embed keys in a binary.

## Source and contributions

This source tree was reconstructed from desktop sources and two local Windows build snapshots. Its history starts at recovery. The former social simulation stack is not required. Existing copyright notices and AGPL terms remain in force. See [NOTICE](NOTICE) and [LICENSE](LICENSE).

For contributions, include a minimal synthetic example, the expected result and test output. Do not post real manuscripts, access tokens, local paths or personal data. Report security concerns privately to the maintainer.
