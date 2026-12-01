param([ValidateSet('Validate','Start','VMware','Containers','Source','DockerDesktop','SshTest','SshStage','SshProd')][string]$Action='Validate')
$ErrorActionPreference='Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$projectRoot=Split-Path -Parent $PSScriptRoot
$vmRoot=Join-Path (Split-Path -Parent $projectRoot) 'Виртуальные машины'
if (-not (Test-Path -LiteralPath $vmRoot -PathType Container)) { $vmRoot=Join-Path $projectRoot '.local\vms' }
$vmRun='C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
$vmware='C:\Program Files (x86)\VMware\VMware Workstation\vmware.exe'
$dockerDesktop='C:\Program Files\Docker\Docker\Docker Desktop.exe'
$sshTool=Join-Path $env:WINDIR 'System32\OpenSSH\ssh.exe'
$sshKey=Join-Path $projectRoot '.local\ssh\vershina_lab'
$knownHosts=Join-Path $projectRoot '.local\ssh\known_hosts'
$stands=@(
    @{Name='TEST'; Key='test'; Address='192.168.26.51'},
    @{Name='STAGE'; Key='stage'; Address='192.168.26.52'},
    @{Name='PROD'; Key='prod'; Address='192.168.26.53'}
)
function Assert-File([string]$Path) { if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Не найден файл: $Path" } }
function Get-VmPath([string]$Name) { return Join-Path $vmRoot "$Name\vershina-$Name.vmx" }
function Run-Ssh([string]$Address,[switch]$Interactive) {
    Assert-File $sshTool; Assert-File $sshKey; Assert-File $knownHosts
    # A config file preserves quoted paths with spaces in Windows PowerShell 5.1.
    $clientConfig=Join-Path $projectRoot '.local\ssh\portable-client.conf'
    $configLines=@('Host *','    User lab','    IdentitiesOnly yes','    StrictHostKeyChecking yes','    BatchMode yes','    ConnectTimeout 5',('    IdentityFile "'+$sshKey.Replace('\','/')+'"'),('    UserKnownHostsFile "'+$knownHosts.Replace('\','/')+'"'))
    [IO.File]::WriteAllLines($clientConfig,$configLines,(New-Object System.Text.UTF8Encoding($false)))
    if ($Interactive) { & $sshTool -F $clientConfig $Address }
    else { & $sshTool -F $clientConfig $Address 'docker ps' }
    if ($LASTEXITCODE -ne 0) { throw "Не удалось подключиться к $Address. Запустите стенды кнопкой 01 и дождитесь загрузки. Проверка ключа сервера не отключается." }
}
switch ($Action) {
    'Validate' {
        foreach ($path in @($vmRun,$vmware,$dockerDesktop,$sshTool,$sshKey,$knownHosts,(Join-Path $projectRoot 'infra\lr2\Start-Lab.ps1'))) { Assert-File $path }
        foreach ($stand in $stands) { Assert-File (Get-VmPath $stand.Key); Write-Host "$($stand.Name): файл машины найден" }
        Write-Host 'Пути запуска проверены. Этот режим не запускает и не изменяет машины.'
    }
    'Start' {
        Assert-File $vmRun
        foreach ($stand in $stands) { Assert-File (Get-VmPath $stand.Key) }
        Write-Host 'Запускаются три существующие машины. Диски, исходники и базы не пересоздаются.'
        & (Join-Path $projectRoot 'infra\lr2\Start-Lab.ps1')
        $ready=@{}; $deadline=(Get-Date).AddMinutes(5)
        Write-Host 'Ожидание приложения и TeamCity. Первая загрузка TeamCity может занять несколько минут.'
        while ((Get-Date) -lt $deadline) {
            foreach ($stand in $stands) {
                if ($ready.ContainsKey($stand.Name)) { continue }
                try {
                    $health=Invoke-RestMethod -Uri "http://$($stand.Address):8080/health/" -TimeoutSec 2
                    if ($health.project -eq 'vershina' -and $health.status -eq 'ok' -and $health.environment -eq $stand.Name) {
                        $ready[$stand.Name]=$true
                        Write-Host "$($stand.Name): приложение отвечает, база $($health.database), версия $($health.version)" -ForegroundColor Green
                    }
                } catch { }
            }
            if (-not $ready.ContainsKey('TeamCity')) {
                try {
                    $response=Invoke-WebRequest -Uri 'http://192.168.26.51:8111/login.html' -TimeoutSec 2 -UseBasicParsing
                    if ($response.StatusCode -eq 200 -and $response.Content -match 'TeamCity') { $ready['TeamCity']=$true; Write-Host 'TeamCity: страница доступна' -ForegroundColor Green }
                } catch { }
            }
            if ($ready.Count -eq 4) { break }
            Start-Sleep -Seconds 3
        }
        if ($ready.Count -eq 4) { Write-Host 'Стенды готовы. Откройте ссылки TeamCity и TEST STAGE PROD из этой папки.' -ForegroundColor Green }
        else { Write-Warning 'Не все сервисы ответили за пять минут. Машины оставлены запущенными. Посмотрите их в VMware; настройки, контейнеры и базы автоматически не пересоздавались.' }
    }
    'VMware' { Assert-File $vmware; Start-Process -FilePath $vmware }
    'Containers' {
        Write-Host 'Docker на учебных Ubuntu-машинах. Команда docker ps только показывает состояние.'
        foreach ($stand in $stands) { Write-Host "`n$($stand.Name)  $($stand.Address)" -ForegroundColor Cyan; Run-Ssh $stand.Address }
    }
    'Source' { Start-Process -FilePath 'explorer.exe' -ArgumentList @($projectRoot) }
    'DockerDesktop' { Assert-File $dockerDesktop; Start-Process -FilePath $dockerDesktop }
    'SshTest' { Run-Ssh '192.168.26.51' -Interactive }
    'SshStage' { Run-Ssh '192.168.26.52' -Interactive }
    'SshProd' { Run-Ssh '192.168.26.53' -Interactive }
}
