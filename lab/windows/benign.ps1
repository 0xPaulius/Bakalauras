<#
.SYNOPSIS
  Įprasta darbo vietos veikla be atakų klaidingai teigiamų atvejų daliai (FPR) matuoti.

.DESCRIPTION
  Generuoja normalius procesus (Sysmon 1), failų operacijas bei teisėtus
  PowerShell scenarijus (4104). Jokių žvalgybos komandų, LOLBin tinklo jungčių
  ar įtartinų scenarijų. Paleidžiama darbo vietoje 24–48 val. trukmės stebėjimui be atakų.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File benign.ps1 -DurationSeconds 3600
#>
[CmdletBinding()]
param(
    [int]$DurationSeconds = 3600,
    [int]$MinGapSeconds = 5,
    [int]$MaxGapSeconds = 20
)
$ErrorActionPreference = "Continue"
$work = Join-Path $env:TEMP "bakalauras-benign"
New-Item -ItemType Directory -Force -Path $work | Out-Null
$deadline = (Get-Date).AddSeconds($DurationSeconds)
Write-Host "[*] Įprasta veikla iki $deadline" -ForegroundColor Cyan

# Kasdienės veiklos veiksmai, ne žvalgyba; naują procesą (Sysmon 1) sukuria tik Notepad
$benignProcs = @(
    { Get-Date | Out-Null },
    { Get-ChildItem $env:USERPROFILE\Documents -ErrorAction SilentlyContinue | Out-Null },
    { Get-Content $env:SystemRoot\System32\drivers\etc\hosts | Out-Null },
    { Start-Process notepad -ArgumentList "/A" -WindowStyle Minimized; Start-Sleep 2;
      Get-Process notepad -ErrorAction SilentlyContinue | Stop-Process -ErrorAction SilentlyContinue }
)

while ((Get-Date) -lt $deadline) {
    (Get-Random -InputObject $benignProcs).Invoke()

    # Failas kuriamas ne Startup aplanke, todėl taisyklė win_startup_persistence jam netaikoma
    $f = Join-Path $work ("doc-{0}.txt" -f (Get-Random))
    "benign content $(Get-Date -Format o)" | Set-Content -Path $f
    Remove-Item $f -ErrorAction SilentlyContinue

    # Teisėtas PowerShell scenarijus be atsisiuntimų ir užkoduotų komandų. Įvykis 4104 įrašo visą šį failą
    # su komentarais, todėl jame negali būti žodžių, kurių ieško windows_rules._SUSPICIOUS_PS ir _PS_DOWNLOAD
    # (tikrina anomaly-detector/tests/test_lab_benign.py).
    & { $sum = 1..100 | Measure-Object -Sum; "Labas iš darbo vietos: $($sum.Sum)" } | Out-Null

    Start-Sleep -Seconds (Get-Random -Minimum $MinGapSeconds -Maximum $MaxGapSeconds)
}
Write-Host "[OK] Įprastos veiklos langas baigtas." -ForegroundColor Green
