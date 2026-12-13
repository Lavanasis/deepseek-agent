# 算法服务依赖安装脚本
#
# 作用：把 pip 的临时目录与缓存固定在本目录的 .tmp 下，安装结束后清理
#      pip-* 临时目录，避免在项目根目录散落 tmp* / pip-* 等冗余文件。
#
# 使用：
#   powershell -ExecutionPolicy Bypass -File .\install.ps1

$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$tmp = Join-Path $root ".tmp"
$cache = Join-Path $tmp "pip-cache"
$python = Join-Path $root ".venv\Scripts\python.exe"
$requirements = Join-Path $root "service\requirements.txt"

if (-not (Test-Path $python)) {
    throw "未找到 .venv，请先执行: py -3.12 -m venv .venv"
}

New-Item -ItemType Directory -Force -Path $cache | Out-Null
$env:TMP = $tmp
$env:TEMP = $tmp

& $python -m pip install -r $requirements --cache-dir $cache @args
$code = $LASTEXITCODE

# 只清理 pip 临时目录，保留 pip-cache 以便下次复用
Get-ChildItem $tmp -Directory -Filter "pip-*" -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -ne $cache } |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

exit $code
