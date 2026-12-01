$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    $pythonPath=Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath)) {
        if (Get-Command py.exe -ErrorAction SilentlyContinue) { & py.exe -3.12 -m venv .venv }
        else { & python.exe -m venv .venv }
        if ($LASTEXITCODE -ne 0) { throw 'Для подготовки требуется установленный Python 3.12.' }
    }
    & $pythonPath -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось установить зависимости. Проверьте подключение к интернету.' }
    & $pythonPath scripts/bootstrap_local.py
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось подготовить локальный кабинет. Существующая конфигурация сохранена.' }
    & $pythonPath manage.py check
    if ($LASTEXITCODE -ne 0) { throw 'Проверка Django не пройдена.' }
    & (Join-Path $PSScriptRoot 'Protect-LocalAccess.ps1')
    Write-Output 'Подготовка завершена. Откройте Запустить Вершину.bat. Данные входа находятся в .local/access.txt.'
} finally { Pop-Location }
