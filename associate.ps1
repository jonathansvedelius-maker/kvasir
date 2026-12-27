# Opens code files in Kvasir on double-click and adds "Open with Kvasir" to the menu for all files.
# The file types are in extensions.txt. Current user only, no administrator rights.
#   powershell -ExecutionPolicy Bypass -File associate.ps1           turn on
#   powershell -ExecutionPolicy Bypass -File associate.ps1 -Remove   turn off, and restore the earlier choices
param([switch]$Remove, [string]$Root = 'Software')
$ErrorActionPreference = 'Stop'

$exe = Join-Path $PSScriptRoot 'kvasir.exe'
# The .NET registry API is used because PowerShell reads the * in the menu key as a wildcard.
$hive = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($Root)
$menu = 'Classes\*\shell\Kvasir'
$types = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'extensions.txt') | Where-Object { $_ -notmatch '^#' } | ForEach-Object { $_ -split ' ' } | Where-Object { $_ }

function Set-Value([string]$Path, [string]$Name, [string]$Value) {
    $key = $hive.CreateSubKey($Path)
    $key.SetValue($Name, $Value)
    $key.Close()
}
function Get-Value([string]$Path, [string]$Name) {
    $key = $hive.OpenSubKey($Path)
    if ($null -eq $key) { return $null }
    $value = $key.GetValue($Name)
    $key.Close()
    return $value
}
function Remove-Value([string]$Path, [string]$Name) {
    $key = $hive.OpenSubKey($Path, $true)
    if ($null -eq $key) { return }
    $key.DeleteValue($Name, $false)
    $empty = $key.ValueCount -eq 0 -and $key.SubKeyCount -eq 0
    $key.Close()
    if ($empty) { $hive.DeleteSubKey($Path, $false) }
}
# .env files have a type of their own, with a name that says what they are.
# So do .js files, because cscript and wscript read the script engine from the type.
function Get-Type([string]$Extension) { switch ($Extension) { '.env' { 'Kvasir.env' } '.js' { 'Kvasir.js' } default { 'Kvasir.file' } } }

if ($Remove) {
    foreach ($type in $types) {
        $ext = '.' + $type.TrimStart('?')
        $own = Get-Type $ext
        Remove-Value "Classes\$ext\OpenWithProgids" $own
        if ((Get-Value "Classes\$ext" '') -eq $own) {
            $before = Get-Value 'Kvasir\Before' $ext
            # Version 0.2.0 and earlier kept it here.
            if (-not $before -and $ext -eq '.env') { $before = Get-Value 'Classes\Kvasir.env' 'Before' }
            if ($before) { Set-Value "Classes\$ext" '' $before } else { Remove-Value "Classes\$ext" '' }
        }
    }
    foreach ($path in 'Classes\Kvasir.env', 'Classes\Kvasir.js', 'Classes\Kvasir.file', $menu, 'Kvasir') { $hive.DeleteSubKeyTree($path, $false) }
    Remove-Value 'RegisteredApplications' 'Kvasir'
    Write-Host 'Kvasir is no longer linked to any files.'
} else {
    if (-not (Test-Path -LiteralPath $exe)) { throw "kvasir.exe is missing next to this script: $exe" }
    $run = '"' + $exe + '" "%1"'
    Set-Value 'Classes\Kvasir.env' '' 'Environment file'
    Set-Value 'Classes\Kvasir.env\shell\open\command' '' $run
    Set-Value 'Classes\Kvasir.file' '' 'Code file'
    Set-Value 'Classes\Kvasir.file\shell\open\command' '' $run
    Set-Value 'Classes\Kvasir.js' '' 'JavaScript file'
    Set-Value 'Classes\Kvasir.js\ScriptEngine' '' 'JScript'
    Set-Value 'Classes\Kvasir.js\shell\open\command' '' $run
    # Puts Kvasir in Settings > Apps > Default apps.
    Set-Value 'Kvasir\Capabilities' 'ApplicationName' 'Kvasir'
    Set-Value 'Kvasir\Capabilities' 'ApplicationDescription' 'Code editor'
    Set-Value 'RegisteredApplications' 'Kvasir' "$Root\Kvasir\Capabilities"
    foreach ($type in $types) {
        $ext = '.' + $type.TrimStart('?')
        $own = Get-Type $ext
        Set-Value 'Kvasir\Capabilities\FileAssociations' $ext $own
        Set-Value "Classes\$ext\OpenWithProgids" $own ''
        if ($type.StartsWith('?')) { continue }
        $before = Get-Value "Classes\$ext" ''
        if ($before -and $before -ne $own) { Set-Value 'Kvasir\Before' $ext $before }
        Set-Value "Classes\$ext" '' $own
    }
    Set-Value $menu '' 'Open with Kvasir'
    Set-Value "$menu\command" '' $run
    Write-Host 'Done. If you have picked another program for a file type before, Windows keeps that choice.'
    Write-Host 'Change it in Settings > Apps > Default apps > Kvasir.'
}
$hive.Close()
