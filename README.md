# Claude Code StatusLine 設定備份

Claude Code 狀態列的個人設定備份與新電腦安裝步驟。

> **目前使用版本：[cship](https://github.com/stephenleo/cship)**（Rust 編譯、相容 Starship 設定格式）。
> 本 repo 早期的 Python 版工具（`context-bar.py`）已於 2026-06-15 停用，檔案保留在原處僅供參考，見文末「舊版（已停用）」。
> 從舊版到 cship 的完整變更與排查過程見 [CHANGELOG.md](./CHANGELOG.md)。

## 預覽

第一行由 Starship 渲染（目錄、Git 分支、Node 版本），第二行是 cship 原生模組（模型、費用、Context 用量進度條、5h/7d API 用量），進度條後面另外接一個自訂模組顯示實際使用的 token 數（如 `109k/1M`）。

## 架構

```
Claude Code
  └─ settings.json: statusLine.command → cship.exe
       ├─ 第 1 行: $starship_prompt（呼叫外部 starship binary，顯示目錄 / git 分支等）
       └─ 第 2 行: cship 原生模組
            ├─ $cship.model         模型名稱（🤖 Sonnet 5）
            ├─ $cship.cost          本次 session 花費（💰 $0.00）
            ├─ $cship.context_bar   context 使用率條（CTX ░░░░░░░░░░ 0%）
            ├─ $custom.ctx_tokens   Starship 自訂模組 → ctx-tokens.py，顯示已用 token 數（109k/1M）
            └─ $cship.usage_limits  5h / 7d 額度用量（⏰ 5h 17% (2h11m) 📅 7d 4% (2d5h)）
```

## 檔案

| 檔案 | 對應實際路徑 | 說明 |
|---|---|---|
| `cship.toml` | `C:\Users\<user>\.config\cship.toml` | cship 主設定：模組樣式、警戒閾值、格式字串 |
| `starship.toml` | `C:\Users\<user>\.config\starship.toml` | Starship 設定：定義 `custom.ctx_tokens` 模組（放在 `right_format`，第 1 行才不會重複出現） |
| `ctx-tokens.py` | `C:\Users\<user>\.claude\scripts\ctx-tokens.py` | 從 session 紀錄檔讀出精確的 context token 數，供 `custom.ctx_tokens` 呼叫 |
| `settings.snippet.json` | `~/.claude/settings.json` 的 `statusLine` 區塊 | 指定 Claude Code 呼叫 cship.exe |
| `CHANGELOG.md` | — | 從舊版 context-bar.py 到 cship 的完整變更與排查紀錄 |
| `POWERSHELL_SANDBOX_DIAGNOSTIC.md` | — | Codex 沙箱無法啟動商店版 PowerShell 7 的排查與修復 |

## Herdr 自訂設定與 /codex skill（已搬移）

Herdr 的自訂版面與 mod（Git 面板、圖表、diff、Files 插入到對話與檔案圖示、新增 space 選資料夾等）、`/codex` skill、一鍵安裝與檢查腳本，已搬到獨立的私人 repo **[herdr-config](https://github.com/charles0103/herdr-config)**，請以該 repo 為準。本 repo 只保留 Claude Code 狀態列設定；搬移前的歷史仍可在 git 紀錄中找到。

## 新電腦安裝步驟（Windows）

> 先在 PowerShell 執行 `winget --version` 確認有沒有 winget；沒有的話，步驟 1、2 改用各自的「沒有 winget 時」做法（步驟 3 的 cship 本來就是手動下載）。

### 1. 安裝 Nerd Font 字型（狀態列圖示需要）

```powershell
winget install DEVCOM.JetBrainsMonoNerdFont
```

**沒有 winget 時**（例如 Windows LTSC / IoT 版本沒有 Microsoft Store，也就沒有 winget），在 PowerShell 中從 GitHub 下載並安裝給目前使用者（不需系統管理員權限）：

```powershell
$d = "$env:TEMP\JetBrainsMono"
Invoke-WebRequest "https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.zip" -OutFile "$d.zip"
Expand-Archive "$d.zip" $d -Force
$fontDir = "$env:LOCALAPPDATA\Microsoft\Windows\Fonts"
New-Item -ItemType Directory -Force $fontDir | Out-Null
$reg = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
Get-ChildItem $d -Filter 'JetBrainsMonoNerdFont-*.ttf' | ForEach-Object {
  Copy-Item $_.FullName $fontDir -Force
  New-ItemProperty -Path $reg -Name "$($_.BaseName) (TrueType)" -Value (Join-Path $fontDir $_.Name) -PropertyType String -Force | Out-Null
}
```

安裝後在 Windows Terminal 設定中選用該字型（「JetBrainsMono Nerd Font」）。

### 2. 安裝 Starship（渲染第一行）

```powershell
winget install Starship.Starship
```

**沒有 winget 時**，在 Git Bash 中從 GitHub releases 下載，放到和 cship 相同的 `~/.local/bin`（PATH 設定見步驟 3）：

```bash
mkdir -p ~/.local/bin
curl -fsSL "https://github.com/starship/starship/releases/latest/download/starship-x86_64-pc-windows-msvc.zip" -o /tmp/starship.zip
unzip -o /tmp/starship.zip starship.exe -d ~/.local/bin
~/.local/bin/starship.exe --version   # 確認可執行
```

Starship 的設定檔 `starship.toml` 在步驟 4 一起套用（只多了顯示 token 數的自訂模組，其餘維持預設）。

### 3. 安裝 cship

官方 install script 目前**不支援 Windows**（`uname -s` 偵測到 `MINGW64_NT-*` 會直接印出 `Unsupported OS` 並中止，沒有 Windows 分支）。在 macOS / Linux 上可直接：

```bash
curl -fsSL https://cship.dev/install.sh | bash
```

**Windows 需手動安裝**（在 Git Bash 中執行）：

```bash
# 1. 確認 CPU 架構（一般桌機/筆電是 x86_64 → x86_64-pc-windows-msvc；ARM 裝置用 aarch64-pc-windows-msvc）
mkdir -p ~/.local/bin
curl -fsSL "https://github.com/stephenleo/cship/releases/latest/download/cship-x86_64-pc-windows-msvc.exe" -o ~/.local/bin/cship.exe
~/.local/bin/cship.exe --version   # 確認可執行
```

確認 `%USERPROFILE%\.local\bin` 已加入 PATH（新裝的 Windows 通常需要手動加，Windows 上的 PATH 不會被安裝流程自動寫入）。

安裝腳本（含手動安裝）都不會建立設定檔或改 `settings.json`（若 `statusLine` 已存在會直接跳過，不會覆蓋），這兩步在 Windows 上一律要手動做，見步驟 4、5。

### 4. 套用本 repo 的自訂設定檔

把本 repo 的 [`cship.toml`](./cship.toml) 複製到 `C:\Users\<使用者>\.config\cship.toml`（覆蓋安裝腳本產生的起始設定）。

此設定包含：
- 第一行：`$starship_prompt` 完整 Starship passthrough
- 第二行：模型（🤖）、費用（💰，$2 黃色警戒／$5 紅色）、CTX 進度條（40% 黃色／70% 紅色）與已用 token 數、5h／7d API 用量（60% 黃色／80% 紅色）

另外兩個檔案用來在 CTX 後面顯示 token 數（如 `CTX ██░░░░░░░░ 11% 109k/1M`）：

- [`starship.toml`](./starship.toml) 複製到 `C:\Users\<使用者>\.config\starship.toml`，並把裡面的 `<YOUR_USERNAME>` 換成實際帳號。
- [`ctx-tokens.py`](./ctx-tokens.py) 複製到 `C:\Users\<使用者>\.claude\scripts\ctx-tokens.py`（需要 Python 3.10+ 在 PATH 中）。

> 為什麼要另外寫腳本：cship 的 `context_bar` 只有 `$value`（進度條 + 百分比），`context_window.used_tokens` 固定是 `28%(280k/1000k)`，接在一起百分比會重複；cship 傳給 Starship 的環境變數也只有百分比（`CSHIP_CONTEXT_PCT`），沒有 token 數。所以 `ctx-tokens.py` 用 `CSHIP_SESSION_ID` 找到 `~/.claude/projects/*/<session>.jsonl`，讀最後一則主對話回應的 `input + cache_creation + cache_read` tokens。只讀本機檔案，不呼叫 API，不耗用 token。

### 5. 寫入 `~/.claude/settings.json`

在 `settings.json` 加入（或更新既有的）`statusLine` 欄位，可直接參考 [`settings.snippet.json`](./settings.snippet.json)（將路徑中的 `<YOUR_USERNAME>` 換成實際帳號）：

```json
"statusLine": {
  "type": "command",
  "command": "cship.exe"
}
```

前提是 `~/.local/bin` 已在 PATH 中（見步驟 3）；若不確定，可改用絕對路徑 `C:/Users/<使用者>/.local/bin/cship.exe`。

### 6. 重新開啟 Claude Code / 終端機

**必須整個重開終端機（不是只重開 Claude Code）**，新的程序才會繼承到含 `~/.local/bin` 的 PATH。只重開 Claude Code、沒關終端機的話，狀態列仍會沿用舊設定或找不到指令。

## 常用指令

```powershell
cship --version    # 版本
cship explain      # 顯示每個模組目前的渲染值與設定來源（調整樣式時好用）
cship uninstall    # 移除執行檔並清掉 settings.json 設定
```

## 已知坑（詳見 CHANGELOG）

- `[cship.context_bar]` 只設 `symbol` 不會顯示，必須同時設 `format = "[$symbol$value]($style)"`。
- Starship 自訂模組在 Windows 用 `shell = ["cmd", "/C"]` 搭配含引號的路徑會沒有輸出；改成 `shell = ["python", "<腳本路徑>"]`（`command` 只會被送進 stdin，腳本會忽略它）。
- 自訂模組如果放進 Starship 的 `format`（預設的 `$all` 會包含所有 custom 模組），會在第 1 行重複出現；放在 `right_format` 可以把它排除在 `$all` 之外，cship 第 2 行用 `$custom.ctx_tokens` 照樣能呼叫。
- 手動用 stdin 測試 cship 輸出時，**不能用 PowerShell pipeline**（UTF-16 編碼會讓 cship 的 Rust JSON parser 直接失敗），要用 Git Bash 送純 UTF-8。
- 若 starship 是後裝的，Claude Code 進程需要重新繼承含 starship 的 PATH，否則第 1 行會空白消失（見 CHANGELOG「starship passthrough 失效」條目）。
- Windows 請使用 MSI 版 PowerShell 7，不要用商店版（MSIX），否則 Codex 沙箱會出現 `CreateProcessAsUserW failed: 5`（見 `POWERSHELL_SANDBOX_DIAGNOSTIC.md`）。

## 舊版（已停用）

`context-bar.py`、`update-usage-cache.py`、`install.ps1` 為早期針對 Windows 修正編碼與錯誤處理的 Python 版狀態列工具（v1.0.1），已由 cship 取代，保留僅供參考。

2026-12-03 另外更新了 `context-bar.py`，供仍在使用 Python 版的電腦使用：可解析任何模型 ID（如 Opus5.5、Sonnet4.5、Fable5.2，1M context 標示 `[1m]`）、改用 `used_percentage` / `current_usage` 計算 context（支援 1M）、優先使用 Claude Code 傳入的 `rate_limits`，並改為兩行顯示，第二行加上花費、經過時間與增刪行數。

## License

本專案採用 [MIT License](LICENSE) 授權，歡迎自由使用、修改與散布。
