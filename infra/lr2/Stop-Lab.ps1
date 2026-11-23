param([ValidateSet('test','stage','prod','all')][string]$Stand='all')
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$vmRunTool='C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
$running=& $vmRunTool list
$standNames=if ($Stand -eq 'all') { @('test','stage','prod') } else { @($Stand) }
foreach ($standName in $standNames) {
 $vmConfig=(Resolve-Path -LiteralPath (Join-Path $projectRoot ".local\vms\$standName\vershina-$standName.vmx")).Path
 if ($running -notcontains $vmConfig) { Write-Output "$standName уже выключен"; continue }
 & $vmRunTool -T ws stop $vmConfig soft
 if ($LASTEXITCODE -ne 0) { throw "Штатное завершение $standName не удалось; принудительное выключение не выполнялось." }
 Write-Output "Штатно остановлен $standName"
}
