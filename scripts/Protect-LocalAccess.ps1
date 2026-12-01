$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$userSid=[Security.Principal.WindowsIdentity]::GetCurrent().User
$paths=@()
$sshDir=Join-Path $projectRoot '.local\ssh'
if(Test-Path -LiteralPath $sshDir){$paths+=@(Get-ChildItem -LiteralPath $sshDir -File | Select-Object -ExpandProperty FullName)}
foreach($name in @('.env','.local\access.txt','.local\stands-access.json','.local\teamcity-personal.json','.local\postgres.env')){
 $path=Join-Path $projectRoot $name
 if(Test-Path -LiteralPath $path -PathType Leaf){$paths+=$path}
}
foreach($path in $paths){
 $acl=New-Object Security.AccessControl.FileSecurity
 $acl.SetOwner($userSid)
 $acl.SetAccessRuleProtection($true,$false)
 $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($userSid,'FullControl','Allow')))
 Set-Acl -LiteralPath $path -AclObject $acl
}
Write-Output "Локальные файлы доступа защищены для текущего пользователя: $($paths.Count)."
