param([string]$Version = "")
# Az indito exe forditasa a keret gyokerebe: ..\..\ParaFactor Board.exe
# Ikon: core\assets\icon.ico (core\indito\make_icon.py rajzolja), ha megvan.
# Verzio (az exe fajladataiban): -Version, kulonben a gyoker VERSION fajlja (EE.HH.NNBBB), kulonben 0.0.0.
$ErrorActionPreference = 'Stop'
$csc = "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
$out = Join-Path $PSScriptRoot "..\..\ParaFactor Board.exe"
$icon = Join-Path $PSScriptRoot "..\assets\icon.ico"
$versionFile = Join-Path $PSScriptRoot "..\..\VERSION"

if (-not $Version -and (Test-Path $versionFile)) { $Version = (Get-Content $versionFile -Raw).Trim() }
if ($Version -notmatch '^\d{1,5}\.\d{1,5}\.\d{1,5}$') { $Version = "0.0.0" }
$info = Join-Path $env:TEMP "Indito.Version.cs"
Set-Content $info -Encoding ASCII -Value @(
    "[assembly: System.Reflection.AssemblyVersion(`"$Version.0`")]",
    "[assembly: System.Reflection.AssemblyFileVersion(`"$Version.0`")]",
    "[assembly: System.Reflection.AssemblyInformationalVersion(`"$Version`")]")

Push-Location $PSScriptRoot
try {
    $cscArgs = @("/nologo", "/target:winexe", "/optimize", "/out:$out", "/r:System.Windows.Forms.dll")
    if (Test-Path $icon) { $cscArgs += "/win32icon:$icon" }
    & $csc @cscArgs Indito.cs $info
    if ($LASTEXITCODE -ne 0) { throw "Forditasi hiba" }
    Write-Host "Leforditva ($Version): $((Resolve-Path $out).Path)"
}
finally {
    Pop-Location
    Remove-Item $info -ErrorAction SilentlyContinue
}
