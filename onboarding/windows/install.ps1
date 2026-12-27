<#
.SYNOPSIS
  Prijungia Windows kompiuterį prie kolektoriaus: Sysmon, audito politika ir Grafana Alloy agentas.

.DESCRIPTION
  Paleidžiama kaip administratorius išarchyvuoto paketo (tools/gen-certs.sh bundle) aplanke:
    powershell -ExecutionPolicy Bypass -File install.ps1             # diegimas arba atnaujinimas
    powershell -ExecutionPolicy Bypass -File install.ps1 -NoSysmon   # be Sysmon
    powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall [-KeepSysmon]

  Kartoti saugu: tas pats paleidimas atnaujina agentą, konfigūraciją ir sertifikatus.
  Jei kolektorius nepasiekiamas, rodomas įspėjimas ir grąžinamas 0 (agentas jungsis vėliau pats).
  Žurnalas GPO / Intune paleidimams: C:\Windows\Temp\bakalauras-install.log
#>
[CmdletBinding()]
param(
    [switch]$NoSysmon,
    [switch]$Uninstall,
    [switch]$KeepSysmon
)
$ErrorActionPreference = "Stop"

# Intune paleidžia 32 bitų PowerShell, kuriame $env:ProgramFiles rodo į „Program Files (x86)“.
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $pass = foreach ($p in $PSBoundParameters.GetEnumerator()) {
        if ($p.Value -is [switch]) { if ($p.Value) { "-$($p.Key)" } } else { "-$($p.Key)"; $p.Value }
    }
    & "$env:WINDIR\SysNative\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath @pass
    exit $LASTEXITCODE
}

if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
        ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Paleiskite kaip administratorius."
}
Start-Transcript -Path "$env:WINDIR\Temp\bakalauras-install.log" -Append | Out-Null

$dest = Join-Path $env:ProgramData "Bakalauras"
$alloyDir = Join-Path $env:ProgramFiles "GrafanaLabs\Alloy"
$sysmonExe = Join-Path $env:WINDIR "Sysmon64.exe"

if ($Uninstall) {
    $uninstaller = Join-Path $alloyDir "uninstall.exe"
    if (Test-Path $uninstaller) {
        # _?= vykdo NSIS šalinimą vietoje ir jo sulaukia (kitaip uninstall.exe grįžta iškart).
        Start-Process -FilePath $uninstaller -ArgumentList "/S _?=$alloyDir" -Wait
        Remove-Item $alloyDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    if (-not $KeepSysmon) {
        if (Test-Path $sysmonExe) { & $sysmonExe -accepteula -u force }
        $services = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("SYSTEM\CurrentControlSet\Services", $true)
        if (Get-Service Sysmon64 -ErrorAction SilentlyContinue) {
            # Šalinimui nutrūkus lieka apsaugota Sysmon tarnyba, kurios Windows ištrinti neleidžia. Ištrynus jos įrašus
            # iš registro, iš naujo paleista Windows šios tarnybos neberanda.
            "Sysmon64", "SysmonDrv" | ForEach-Object { $services.DeleteSubKeyTree($_, $false) }
            Write-Warning "Paleiskite Windows iš naujo. Tik tada bus pašalinta Sysmon tarnyba."
        }
        # Sysmon tvarkyklė įkeliama kartu su Windows, todėl tarnybų pašalinimas iškart įrašomas į diską (Flush). Kitaip,
        # netrukus dingus elektrai, registre liktų tvarkyklės įrašas, o diske – iš dalies ištrintas jos failas, ir
        # Windows nepasileistų. Flush veikia tik po SetValue.
        $services.SetValue("Bakalauras", 0); $services.DeleteValue("Bakalauras"); $services.Flush(); $services.Close()
    }
    Remove-Item $dest -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "Pašalinta." -ForegroundColor Green
    exit 0
}

Write-Host "[1/5] Paketo vientisumas (SHA256SUMS)..." -ForegroundColor Cyan
foreach ($line in Get-Content "$PSScriptRoot\SHA256SUMS") {
    $hash, $file = $line -split "\s+\*?", 2
    if ((Get-FileHash "$PSScriptRoot\$file" -Algorithm SHA256).Hash -ne $hash) {
        throw "Sugadintas paketo failas: $file (perkopijuokite paketą)"
    }
}

Write-Host "[2/5] Sertifikatai -> $dest..." -ForegroundColor Cyan
# Čia laikomas kliento raktas ir SYSTEM teisėmis veikiančio agento konfigūracija, todėl aplanką gali naudoti tik SYSTEM
# ir administratoriai. Kito naudotojo iš anksto paruoštas aplankas ar nuoroda netinka.
$foreign = "Aplanką $dest sukūrė ne šis scenarijus arba buvo pakeistos jo teisės. Ištrinkite šį aplanką ir paleiskite scenarijų iš naujo."
if (-not (Test-Path $dest)) {
    New-Item -ItemType Directory -Path $dest | Out-Null
    icacls $dest /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "icacls $dest" }
    # Kol teisės nebuvo apribotos, failą čia galėjo įrašyti bet kas.
    if (Get-ChildItem $dest -Force) { Remove-Item $dest -Recurse -Force; throw $foreign }
}
$acl, $sid = (Get-Acl $dest), [Security.Principal.SecurityIdentifier]
$users = @($acl.GetOwner($sid).Value) + @($acl.GetAccessRules($true, $true, $sid).IdentityReference.Value)
if ((Get-Item $dest).LinkType -or ($users | Where-Object { $_ -notin "S-1-5-18", "S-1-5-32-544" })) { throw $foreign }
New-Item -ItemType Directory -Force -Path "$dest\certs" | Out-Null
Copy-Item "$PSScriptRoot\ca.crt", "$PSScriptRoot\client.crt", "$PSScriptRoot\client.key" "$dest\certs" -Force

Write-Host "[3/5] Audito politika ir PowerShell Script Block Logging (4104)..." -ForegroundColor Cyan
# ATT&CK ryšys: 4625 (T1110), 4720/4740 (T1136/T1110), 4732/4781 (T1098), 1102 (T1070.001).
# Subkategorijos nurodytos GUID, nes jų pavadinimai lokalizuoti (lietuviškoje Windows kitokie).
$subcategories = @(
    "{0CCE9215-69AE-11D9-BED3-505054503030}"   # Logon
    "{0CCE9235-69AE-11D9-BED3-505054503030}"   # User Account Management
    "{0CCE9237-69AE-11D9-BED3-505054503030}"   # Security Group Management
    "{0CCE922F-69AE-11D9-BED3-505054503030}"   # Audit Policy Change
)
foreach ($sub in $subcategories) {
    auditpol /set /subcategory:$sub /success:enable /failure:enable | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "auditpol $sub" }
}
$sbl = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging"
if (-not (Test-Path $sbl)) { New-Item -Path $sbl -Force | Out-Null }
Set-ItemProperty -Path $sbl -Name EnableScriptBlockLogging -Value 1 -Type DWord

function Test-SysmonLog {
    [bool](Get-WinEvent -ListLog "Microsoft-Windows-Sysmon/Operational" -ErrorAction SilentlyContinue)
}
if ($NoSysmon) {
    Write-Host "[4/5] Sysmon praleistas (-NoSysmon)" -ForegroundColor Yellow
} else {
    Write-Host "[4/5] Sysmon..." -ForegroundColor Cyan
    $SysmonConfig = "$PSScriptRoot\sysmonconfig.xml"
    # Ne $env:TEMP: SYSTEM teisėmis tai C:\Windows\Temp, kur failą prieš paleidimą galėtų pakeisti bet kuris naudotojas.
    $sysmonDir = Join-Path $dest "sysmon"
    Expand-Archive "$PSScriptRoot\Sysmon.zip" -DestinationPath $sysmonDir -Force
    if ((Test-Path $sysmonExe) -and (Get-Service Sysmon64 -ErrorAction SilentlyContinue)) {
        & $sysmonExe -accepteula -c $SysmonConfig
    } else {
        & "$sysmonDir\Sysmon64.exe" -accepteula -i $SysmonConfig
        # Tvarkyklės failas iškart įrašomas į diską. Kitaip, netrukus dingus elektrai, registre jau būtų tvarkyklės
        # įrašas, o diske dar nebūtų viso jos failo, ir Windows nepasileistų.
        Write-VolumeCache -DriveLetter $env:SystemDrive[0]
    }
    $running = (Get-Service Sysmon64 -ErrorAction SilentlyContinue).Status -eq "Running"
    if ($LASTEXITCODE -ne 0 -or -not $running -or -not (Test-SysmonLog)) {
        throw ("Sysmon klaida, kodas $LASTEXITCODE. Paleiskite install.ps1 -Uninstall, tada iš naujo paleiskite Windows " +
            "ir vėl install.ps1. Jei klaida kartojasi, naudokite -NoSysmon.")
    }
    Remove-Item $sysmonDir -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "[5/5] Grafana Alloy..." -ForegroundColor Cyan
# Konfigūracija keičiama tik dabar, kad nepavykus ankstesniam žingsniui liktų galioti ankstesnioji.
$config = Get-Content "$PSScriptRoot\config.alloy" -Raw -Encoding UTF8
# Neradęs Sysmon įvykių kanalo, Alloy visai nepasileidžia, todėl be Sysmon ši konfigūracijos dalis pašalinama.
if (-not (Test-SysmonLog)) { $config = $config -replace '(?s)loki\.source\.windowsevent "sysmon" \{.*?\n\}', '' }
[IO.File]::WriteAllText("$dest\config.alloy", $config)
# /FORCEREGISTRY: kitaip diegimo programa registre palieka ankstesnį konfigūracijos kelią.
# -NoNewWindow: kitaip Windows gali paklausti, ar leisti iš tinklo ar interneto gautą programą, o SYSTEM
# teisėmis vykdomo scenarijaus klausimo niekas nemato ir diegimas niekada nesibaigia.
$setup = Start-Process -FilePath "$PSScriptRoot\alloy-installer-windows-amd64.exe" -Wait -PassThru -NoNewWindow `
    -ArgumentList "/S /CONFIG=$dest\config.alloy /DISABLEREPORTING=yes /FORCEREGISTRY=yes"
if ($setup.ExitCode -ne 0) { throw "Alloy įdiegti nepavyko, kodas $($setup.ExitCode)" }
Restart-Service -Name Alloy -ErrorAction Continue
# Ar tarnyba veikia, tikrinama vėliau, nes su netinkama konfigūracija Alloy kartais sustoja tik po kelių sekundžių.
Start-Sleep -Seconds 10
if ((Get-Service Alloy).Status -ne "Running") { throw "Alloy tarnyba neveikia. Klaida įrašyta Windows įvykių žurnale Application." }
Copy-Item "$PSScriptRoot\bundle-id" $dest -Force

$url = [regex]::Match((Get-Content "$dest\config.alloy" -Raw), 'https://([^:/"]+):(\d+)')
$collector, $port = $url.Groups[1].Value, [int]$url.Groups[2].Value
$tcp = New-Object Net.Sockets.TcpClient
try { $reachable = $tcp.ConnectAsync($collector, $port).Wait(3000) } catch { $reachable = $false }
$tcp.Close()
if ($reachable) {
    Write-Host "Paruošta: agentas siunčia į ${collector}:$port (bundle-id $(Get-Content "$dest\bundle-id"))." -ForegroundColor Green
} else {
    Write-Warning "Kolektorius ${collector}:$port nepasiekiamas. Agentas įdiegtas ir prisijungs, kai kolektorius bus pasiekiamas."
}
exit 0
