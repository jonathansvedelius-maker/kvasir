# Opens .env files in Kvasir on double-click and adds "Open with Kvasir" to the menu for all files.
# Current user only, no administrator rights.
#   powershell -ExecutionPolicy Bypass -File associate.ps1           turn on
#   powershell -ExecutionPolicy Bypass -File associate.ps1 -Remove   turn off, and restore the earlier choice
param([switch]$Remove, [string]$Base = 'Software\Classes')
$ErrorActionPreference = 'Stop'

$exe = Join-Path $PSScriptRoot 'kvasir.exe'
# The .NET registry API is used because PowerShell reads the * in the menu key as a wildcard.
$root = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($Base)
$menu = '*\shell\Kvasir'

function Set-Value([string]$Path, [string]$Name, [string]$Value) {
    $key = $root.CreateSubKey($Path)
    $key.SetValue($Name, $Value)
    $key.Close()
}
function Get-Value([string]$Path, [string]$Name) {
    $key = $root.OpenSubKey($Path)
    if ($null -eq $key) { return $null }
    $value = $key.GetValue($Name)
    $key.Close()
    return $value
}

if ($Remove) {
    if ((Get-Value '.env' '') -eq 'Kvasir.env') {
        $before = Get-Value 'Kvasir.env' 'Before'
        $key = $root.OpenSubKey('.env', $true)
        if ($before) { $key.SetValue('', $before) } else { $key.DeleteValue('', $false) }
        $key.Close()
    }
    $root.DeleteSubKeyTree('Kvasir.env', $false)
    $root.DeleteSubKeyTree($menu, $false)
    Write-Host 'Kvasir is no longer linked to .env files.'
} else {
    if (-not (Test-Path -LiteralPath $exe)) { throw "kvasir.exe is missing next to this script: $exe" }
    $before = Get-Value '.env' ''
    $run = '"' + $exe + '" "%1"'
    Set-Value 'Kvasir.env' '' 'Environment file'
    if ($before -and $before -ne 'Kvasir.env') { Set-Value 'Kvasir.env' 'Before' $before }
    Set-Value 'Kvasir.env\shell\open\command' '' $run
    Set-Value '.env' '' 'Kvasir.env'
    Set-Value $menu '' 'Open with Kvasir'
    Set-Value "$menu\command" '' $run
    Write-Host 'Done. If you have picked another program for .env before, Windows keeps that choice:'
    Write-Host 'right-click a .env file, choose Open with, and pick Kvasir once.'
}
$root.Close()
