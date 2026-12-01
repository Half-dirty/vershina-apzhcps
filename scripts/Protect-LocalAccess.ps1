$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if($env:VERSHINA_ACCESS_ROOT){$projectRoot=$env:VERSHINA_ACCESS_ROOT}
$userSid=[Security.Principal.WindowsIdentity]::GetCurrent().User
$paths=@()
$sshDir=Join-Path $projectRoot '.local\ssh'
if(Test-Path -LiteralPath $sshDir){$paths+=@(Get-ChildItem -LiteralPath $sshDir -File | Select-Object -ExpandProperty FullName)}
foreach($name in @('.env','.local\access.txt','.local\stands-access.json','.local\teamcity-personal.json','.local\postgres.env')){
 $path=Join-Path $projectRoot $name
 if(Test-Path -LiteralPath $path -PathType Leaf){$paths+=$path}
}
foreach($path in $paths){
 $acl=Get-Acl -LiteralPath $path
 $acl.SetAccessRuleProtection($true,$false)
 foreach($rule in @($acl.Access)){$acl.RemoveAccessRuleSpecific($rule)}
 $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($userSid,'FullControl','Allow')))
 [IO.File]::SetAccessControl($path,$acl)
}
Write-Output "Локальные файлы доступа защищены для текущего пользователя: $($paths.Count)."
