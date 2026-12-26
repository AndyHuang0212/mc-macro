# Minecraft 掛機小工具 (mc-macro)

繁體中文 | [English](README.en.md)

Windows 上的 Minecraft 重複操作與錄製回放工具,附圖形介面。

## 功能

- **重複操作**:左鍵、右鍵、蹲下、跳躍、前進與自訂按鍵,可設定「連點」或「持續按住」、按住時間、間隔、隨機抖動、運行時長。
- **錄製 / 回放**:記錄一段時間內的鍵盤、滑鼠按鍵與滾輪操作,之後可重複回放,支援重複次數、每輪間隔、速度倍率,並可存成 / 載入 `.json`。
- **背景模式**:把操作直接送到指定的 Minecraft 視窗,遊戲不必在最前面,你可以同時做其他事。
- **全域熱鍵**:

| 熱鍵 | 功能 |
|---|---|
| F6 | 開始 / 停止 重複操作 |
| F8 | 開始 / 停止 錄製 |
| F9 | 開始 / 停止 回放 |
| F10 | 全部停止 |

## 安裝與執行

### 下載執行檔

到 [Releases](https://github.com/AndyHuang0212/mc-macro/releases/latest) 下載 `McMacro.exe`,點兩下即可使用,不需要安裝 Python。設定會存在 exe 旁邊的 `mc_macro_config.json`,請放在可以寫入的資料夾。

> 這個 exe 沒有程式碼簽章,又會模擬鍵盤和滑鼠,防毒軟體或 Windows SmartScreen 可能示警。SmartScreen 出現時按「其他資訊」→「仍要執行」;如果不放心,請改用下面的原始碼方式執行。

### 從原始碼執行

需求:Windows、Python 3.9 以上。

```bat
start.bat
```

或手動:

```bat
py -m pip install -r requirements.txt
py mc_macro.py
```

### 自行編譯執行檔

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

結果在 `dist\McMacro.exe`。

## 背景模式使用方式

1. 在遊戲內按 **F3 + P**,關閉「失去焦點時暫停」。
2. 讓遊戲停在正常畫面(不要開著背包或選單),不要最小化遊戲視窗。
3. 介面下方「輸出方式」選「背景」,並選擇 Minecraft 視窗。
4. 按開始或熱鍵,即可切去做其他事。

背景模式使用 `PostMessage` 把訊息送到視窗,是否生效取決於遊戲版本與啟動器,可能因環境而異。前景模式使用 `SendInput`。

## 限制

- 不會記錄滑鼠移動 / 視角轉動,錄製時視角請保持不動。
- 若 Minecraft 以系統管理員身分執行,本工具也要以系統管理員身分執行。
- 背景模式的點擊位置固定在視窗中央(準心)。

## 免責聲明

許多多人伺服器禁止巨集或掛機程式,使用可能導致封號。請只在單人模式,或伺服器規則允許的情況下使用。作者不對任何後果負責。

## 授權

[MIT](LICENSE)
