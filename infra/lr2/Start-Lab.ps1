param([ValidateSet('test','stage','prod','all')][string]$Stand='all')
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$vmRunTool='C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
if (-not (Test-Path -LiteralPath $vmRunTool)) { throw 'VMware Workstation не найден.' }
$running=& $vmRunTool list
$standNames=if ($Stand -eq 'all') { @('test','stage','prod') } else { @($Stand) }
foreach ($standName in $standNames) {
 $vmConfig=(Resolve-Path -LiteralPath (Join-Path $projectRoot ".local\vms\$standName\vershina-$standName.vmx")).Path
 if ($running -contains $vmConfig) { Write-Output "$standName уже запущен"; continue }
 & $vmRunTool -T ws start $vmConfig nogui
 if ($LASTEXITCODE -ne 0) { throw "Не удалось запустить $standName" }
 Write-Output "Запущен $standName"
}
Write-Output 'TEST: http://192.168.26.51:8000; STAGE: http://192.168.26.52:8000; PROD: http://192.168.26.53:8000'
