# Checks associate.ps1 under a key of its own, so the real file types of the user are not touched.
$ErrorActionPreference = 'Stop'
$root = "Software\KvasirTest$PID"
$dir = Join-Path ([IO.Path]::GetTempPath()) "kvasir-test-$PID"
$hive = [Microsoft.Win32.Registry]::CurrentUser
function Get-Default([string]$Path) { $k = $hive.OpenSubKey("$root\$Path"); if ($k) { $k.GetValue(''); $k.Close() } }
function Assert([bool]$Ok, [string]$What) { if (-not $Ok) { throw "FAIL: $What" }; Write-Host "ok   $What" }
try {
    New-Item -ItemType Directory $dir | Out-Null
    Copy-Item "$PSScriptRoot\..\associate.ps1", "$PSScriptRoot\..\extensions.txt" $dir
    Set-Content "$dir\kvasir.exe" ''
    foreach ($pair in @('.css', 'Other.css'), @('.bat', 'batfile')) {
        $k = $hive.CreateSubKey("$root\Classes\$($pair[0])"); $k.SetValue('', $pair[1]); $k.Close()
    }
    # Twice, because an update runs it again. The earlier choice must survive that.
    & "$dir\associate.ps1" -Root $root | Out-Null
    & "$dir\associate.ps1" -Root $root | Out-Null
    foreach ($ext in '.ts', '.css', '.json') { Assert ((Get-Default "Classes\$ext") -eq 'Kvasir.file') "$ext opens in Kvasir" }
    Assert ((Get-Default 'Classes\.env') -eq 'Kvasir.env') '.env opens in Kvasir'
    Assert ((Get-Default 'Classes\Kvasir.file\shell\open\command') -eq "`"$dir\kvasir.exe`" `"%1`"") 'the command is right'
    Assert ((Get-Default 'Classes\.js') -eq 'Kvasir.js' -and (Get-Default 'Classes\Kvasir.js\ScriptEngine') -eq 'JScript') '.js opens in Kvasir and keeps its script engine'
    Assert ((Get-Default 'Classes\.bat') -eq 'batfile') '.bat still runs'
    Assert ($null -eq (Get-Default 'Classes\.py')) '.py is not taken over'
    $k = $hive.OpenSubKey("$root\Kvasir\Capabilities\FileAssociations")
    Assert ($k.GetValue('.ts') -eq 'Kvasir.file' -and $k.GetValue('.bat') -eq 'Kvasir.file') 'Settings can offer both'
    $k.Close()
    & "$dir\associate.ps1" -Root $root -Remove | Out-Null
    Assert ((Get-Default 'Classes\.css') -eq 'Other.css') 'the earlier program is back after removal'
    foreach ($path in 'Classes\.ts', 'Classes\Kvasir.file', 'Classes\Kvasir.js', 'Kvasir', 'RegisteredApplications') {
        $k = $hive.OpenSubKey("$root\$path"); Assert ($null -eq $k) "$path is gone after removal"
    }
    Write-Host 'PASS'
} finally {
    $hive.DeleteSubKeyTree($root, $false)
    if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse }
}
