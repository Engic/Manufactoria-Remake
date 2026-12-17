# 一键打包：impl\python\main.py -> dist\Manufactoria.exe（单文件、无控制台）
# 用法： powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "找不到 .venv\Scripts\python.exe，先按 README 建虚拟环境并装 pygame。" -ForegroundColor Red
    exit 1
}

& $py -m pip install --quiet pyinstaller pillow   # 已装就跳过，不联网升级

# 本机 Python 的安装根（Anaconda 的 ctypes 依赖 Library\bin 里的 libffi/zlib，
# PyInstaller 自己找不到，必须手动塞进去，否则 exe 会 import ctypes 失败）
$base = (& $py -c "import sys; print(sys.base_prefix)").Trim()
$args = @(
    "--noconfirm", "--onefile", "--windowed",
    "--name", "Manufactoria",
    "--icon", "packaging\manufactoria.ico",
    "--paths", "impl\python",
    "--add-data", "core\assets;core\assets",
    "--add-data", "core\pack;core\pack",
    "--add-data", "core\data;core\data",
    "--exclude-module", "tkinter", "--exclude-module", "unittest",
    "--exclude-module", "pdb", "--exclude-module", "PIL", "--exclude-module", "numpy"
)
foreach ($dll in @("Library\bin\ffi.dll", "Library\bin\ffi-8.dll", "zlib.dll")) {
    $p = Join-Path $base $dll
    if (Test-Path $p) {
        $args += @("--add-binary", "$p;.")
    } else {
        Write-Host "提示：没找到 $p（不在 Anaconda 上的 Python 通常不需要它）"
    }
}

if (-not (Test-Path "packaging\manufactoria.ico")) {
    & $py "packaging\make_icon.py"
}

& $py -m PyInstaller @args impl\python\main.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$exe = Join-Path $root "dist\Manufactoria.exe"
# 分发 exe 时附带原作者的 MIT 许可声明
Copy-Item (Join-Path $root "LICENSE") (Join-Path $root "dist\LICENSE") -Force
$mb = [math]::Round((Get-Item $exe).Length / 1MB, 2)
Write-Host ""
Write-Host "打包完成：$exe（$mb MB）" -ForegroundColor Green
