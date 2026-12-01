$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'Protect-LocalAccess.ps1')
$base=Split-Path -Parent $projectRoot
$repoName=Split-Path -Leaf $projectRoot
$ascii=New-Object System.Text.ASCIIEncoding
$vmware='C:\Program Files (x86)\VMware\VMware Workstation\vmware.exe'
$buttons=[ordered]@{
 '00 Проверить пути.bat'='Validate'
 '01 Запустить стенды.bat'='Start'
 '02 Открыть VMware.bat'='VMware'
 '07 Docker на стендах.bat'='Containers'
 '08 Открыть исходники.bat'='Source'
 'SSH TEST.bat'='SshTest'
 'SSH STAGE.bat'='SshStage'
 'SSH PROD.bat'='SshProd'
}
foreach($entry in $buttons.GetEnumerator()) {
 $path=Join-Path $base $entry.Key
 $content="@echo off`r`nchcp 65001 >nul`r`npowershell.exe -NoProfile -ExecutionPolicy Bypass -File `"%~dp0$repoName\scripts\Manage-Lab.ps1`" -Action $($entry.Value)`r`npause`r`n"
 if((Test-Path -LiteralPath $path) -and [IO.File]::ReadAllText($path) -ne $content) { throw "Файл уже существует с другим содержимым: $path" }
 [IO.File]::WriteAllText($path,$content,$ascii)
}
$links=[ordered]@{'03 TeamCity.url'='http://192.168.26.51:8111';'04 TEST.url'='http://192.168.26.51:8080';'05 STAGE.url'='http://192.168.26.52:8080';'06 PROD.url'='http://192.168.26.53:8080'}
foreach($entry in $links.GetEnumerator()) { [IO.File]::WriteAllText((Join-Path $base $entry.Key),"[InternetShortcut]`r`nURL=$($entry.Value)`r`n",$ascii) }
$shellTask=New-Object -ComObject WScript.Shell
foreach($name in @('test','stage','prod')) {
 $path=Join-Path $base "Виртуальные машины\$name\vershina-$name.vmx"
 if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw "Не найден $path"}
 $shortcut=$shellTask.CreateShortcut((Join-Path $base ($name.ToUpper()+' VMware.lnk')))
 $shortcut.TargetPath=$vmware;$shortcut.Arguments='"'+$path+'"';$shortcut.WorkingDirectory=Split-Path -Parent $path;$shortcut.Save()
}
Write-Output 'Кнопки запуска и ссылки созданы рядом с проектом и отчётами.'
