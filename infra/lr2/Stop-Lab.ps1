param([ValidateSet('test','stage','prod','all')][string]$Stand='all')
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$vmRoot=Join-Path (Split-Path -Parent $projectRoot) 'Виртуальные машины'
if (-not (Test-Path -LiteralPath $vmRoot -PathType Container)) { $vmRoot=Join-Path $projectRoot '.local\vms' }
$vmRunTool='C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
$running=& $vmRunTool list
if ($LASTEXITCODE -ne 0) { throw 'Не удалось получить состояние VMware.' }
$standNames=if ($Stand -eq 'all') { @('test','stage','prod') } else { @($Stand) }
foreach ($standName in $standNames) {
 $vmConfig=(Resolve-Path -LiteralPath (Join-Path $vmRoot "$standName\vershina-$standName.vmx")).Path
 if ($running -notcontains $vmConfig) { Write-Output "$standName уже выключен"; continue }
 & $vmRunTool -T ws stop $vmConfig soft
 if ($LASTEXITCODE -ne 0) { throw "Штатное завершение $standName не удалось; принудительное выключение не выполнялось." }
 Write-Output "Штатно остановлен $standName"
}
