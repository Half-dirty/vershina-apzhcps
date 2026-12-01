param([ValidateSet('test','stage','prod','all')][string]$Stand='all')
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$vmRoot=Join-Path (Split-Path -Parent $projectRoot) 'Виртуальные машины'
if (-not (Test-Path -LiteralPath $vmRoot -PathType Container)) { $vmRoot=Join-Path $projectRoot '.local\vms' }
$vmRunTool='C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
if (-not (Test-Path -LiteralPath $vmRunTool)) { throw 'VMware Workstation не найден.' }
$running=& $vmRunTool list
if ($LASTEXITCODE -ne 0) { throw 'Не удалось получить состояние VMware.' }
$standNames=if ($Stand -eq 'all') { @('test','stage','prod') } else { @($Stand) }
foreach ($standName in $standNames) {
 $vmConfig=(Resolve-Path -LiteralPath (Join-Path $vmRoot "$standName\vershina-$standName.vmx")).Path
 if ($running -contains $vmConfig) { Write-Output "$standName уже запущен"; continue }
 & $vmRunTool -T ws start $vmConfig nogui
 if ($LASTEXITCODE -ne 0) { throw "Не удалось запустить $standName" }
 Write-Output "Запущен $standName"
}
Write-Output 'TEST: http://192.168.26.51:8080; STAGE: http://192.168.26.52:8080; PROD: http://192.168.26.53:8080'
Write-Output 'TeamCity: http://192.168.26.51:8111'
