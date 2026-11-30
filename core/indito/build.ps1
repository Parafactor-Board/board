# Az indito exe forditasa a keret gyokerebe: ..\..\ParaFactor Board.exe
# Ikon: core\assets\icon.ico (core\indito\make_icon.py rajzolja), ha megvan.
$ErrorActionPreference = 'Stop'
$csc = "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
$out = Join-Path $PSScriptRoot "..\..\ParaFactor Board.exe"
$icon = Join-Path $PSScriptRoot "..\assets\icon.ico"

Push-Location $PSScriptRoot
try {
    $cscArgs = @("/nologo", "/target:winexe", "/optimize", "/out:$out", "/r:System.Windows.Forms.dll")
    if (Test-Path $icon) { $cscArgs += "/win32icon:$icon" }
    & $csc @cscArgs Indito.cs
    if ($LASTEXITCODE -ne 0) { throw "Forditasi hiba" }
    Write-Host "Leforditva: $((Resolve-Path $out).Path)"
}
finally { Pop-Location }
