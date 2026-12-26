# 用 PyInstaller 打包成單一執行檔 dist\McMacro.exe
#   powershell -ExecutionPolicy Bypass -File build.ps1
Set-Location $PSScriptRoot

# 在獨立的虛擬環境編譯,避免把電腦上其他套件包進去
if (-not (Test-Path 'venv\Scripts\python.exe')) {
    $py = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
    & $py -m venv venv
}
& venv\Scripts\python.exe -m pip install -q -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { exit 1 }
& venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name McMacro mc_macro.py
exit $LASTEXITCODE
