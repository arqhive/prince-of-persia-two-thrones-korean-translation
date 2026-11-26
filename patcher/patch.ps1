#Requires -Version 7.3
param(
    [Parameter(Position = 0)][string]$Source,
    [Parameter(Position = 1)][string]$Output,
    [string]$DolphinTool,
    [string]$Xdelta
)

$ErrorActionPreference = 'Stop'

function Find-Tool([string]$Requested, [string]$Name) {
    if ($Requested) { return (Get-Item -LiteralPath $Requested).FullName }
    $Bundled = Join-Path $PSScriptRoot "bin/$Name.exe"
    if (Test-Path -LiteralPath $Bundled -PathType Leaf) { return $Bundled }
    $Installed = Get-Command "$Name.exe" -CommandType Application -ErrorAction SilentlyContinue
    if ($Installed) { return ($Installed | Select-Object -First 1).Source }
    throw "$Name.exe 파일을 bin 폴더에 넣거나 README.txt의 경로 지정 방법을 참고해 주세요."
}

function Invoke-Tool([string]$Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$(Split-Path -Leaf $Tool) 종료 코드 $LASTEXITCODE" }
}

function Assert-Sha256([string]$Path, [string]$Expected) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash -ne $Expected) {
        throw "SHA-256 불일치 ($Path). 지원하는 북미판 원본과 패치 파일을 확인해 주세요."
    }
}

function Assert-DiscId([string]$Path, [string]$Expected) {
    $Stream = [IO.File]::OpenRead($Path)
    try {
        $Header = [byte[]]::new(6)
        $Stream.ReadExactly($Header, 0, $Header.Length)
        $Id = [Text.Encoding]::ASCII.GetString($Header)
        if ($Id -cne $Expected) { throw "디스크 ID 불일치 (필요 $Expected, 실제 $Id)" }
    }
    finally { $Stream.Dispose() }
}

function Apply-Delta($Entry, [string]$Original, [string]$Result) {
    if ($Entry.delta -cnotmatch '^data/[0-9]{3}\.xdelta$') { throw '패치 목록의 파일 경로가 잘못되었습니다.' }
    $Delta = Join-Path $PSScriptRoot $Entry.delta
    Assert-Sha256 $Original $Entry.source_sha256
    Assert-Sha256 $Delta $Entry.delta_sha256
    Invoke-Tool $XdeltaExe @('-d', '-D', '-R', '-s', $Original, $Delta, $Result)
    Assert-Sha256 $Result $Entry.target_sha256
}

$Manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'patch.json') | ConvertFrom-Json
if ($Manifest.format -ne 1 -or $Manifest.platform -cnotin @('gc', 'wii')) {
    throw '지원하는 패치 형식이 아닙니다.'
}
if ([IO.Path]::GetFileName($Manifest.output) -cne $Manifest.output -or
    [IO.Path]::GetExtension($Manifest.output) -cne '.iso') { throw '패치 목록의 결과 이름이 잘못되었습니다.' }

if (-not $Source) {
    $Images = @(Get-ChildItem -LiteralPath $PSScriptRoot -File |
        Where-Object { $_.Extension -in @('.iso', '.gcm', '.rvz') })
    if ($Images.Count -ne 1) { throw '북미판 원본 이미지 하나를 패치하기.bat 위로 끌어 놓으세요.' }
    $Source = $Images[0].FullName
}
$InputFile = Get-Item -LiteralPath $Source
if ($InputFile.PSIsContainer -or $InputFile.Extension -notin @('.iso', '.gcm', '.rvz')) {
    throw 'ISO, GCM 또는 RVZ 원본을 지정해 주세요.'
}
if (-not $Output) { $Output = Join-Path $InputFile.DirectoryName $Manifest.output }
$Output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
$OutputDirectory = Split-Path -Parent $Output
if ((Test-Path -LiteralPath $Output) -or -not (Test-Path -LiteralPath $OutputDirectory -PathType Container)) {
    throw "결과 파일이 이미 있거나 결과 폴더가 없습니다. ($Output)"
}
if ([IO.Path]::GetExtension($Output) -ne '.iso') { throw '결과 파일 확장자는 .iso여야 합니다.' }
$XdeltaExe = Find-Tool $Xdelta 'xdelta3'
if ($Manifest.platform -eq 'wii' -or $InputFile.Extension -eq '.rvz') {
    $DolphinExe = Find-Tool $DolphinTool 'DolphinTool'
}
$Token = [guid]::NewGuid().ToString('N')
$Scratch = Join-Path $PSScriptRoot ".patch-$Token"
$Candidate = Join-Path $OutputDirectory ".poptt-$Token.iso"
$PreviousEnvironment = @{}
foreach ($Name in @('TEMP', 'TMP', 'TMPDIR', 'XDELTA')) {
    $PreviousEnvironment[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
}
$null = New-Item -ItemType Directory -Path $Scratch
try {
    foreach ($Name in @('TEMP', 'TMP', 'TMPDIR')) {
        [Environment]::SetEnvironmentVariable($Name, $Scratch, 'Process')
    }
    [Environment]::SetEnvironmentVariable('XDELTA', $null, 'Process')
    $DolphinUser = Join-Path $Scratch 'dolphin'
    if ($Manifest.platform -eq 'gc') {
        $Original = $InputFile.FullName
        if ($InputFile.Extension -eq '.rvz') {
            $Original = Join-Path $Scratch 'original.iso'
            Invoke-Tool $DolphinExe @('convert', '-u', $DolphinUser, '-i', $InputFile.FullName,
                '-o', $Original, '-f', 'iso')
        }
        Assert-DiscId $Original 'GKME41'
        Apply-Delta $Manifest.entries[0] $Original $Candidate
    }
    else {
        $Extracted = Join-Path $Scratch 'extract'
        Invoke-Tool $DolphinExe @('extract', '-q', '-g', '-i', $InputFile.FullName, '-o', $Extracted)
        $Data = Join-Path $Extracted 'DATA'
        $Boot = Join-Path $Data 'sys/boot.bin'
        Assert-DiscId $Boot 'RPPE41'
        Assert-Sha256 $Boot $Manifest.boot_sha256
        foreach ($Entry in $Manifest.entries) {
            if ($Entry.path -cne 'sys/main.dol' -and $Entry.path -cnotmatch '^files/[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$') {
                throw '패치 목록의 게임 파일 경로가 잘못되었습니다.'
            }
            if (($Entry.path -split '/') -contains '..') { throw '패치 목록에 상위 폴더가 들어 있습니다.' }
            $Original = Join-Path $Data $Entry.path
            $Updated = Join-Path $Scratch 'delta-output.bin'
            Apply-Delta $Entry $Original $Updated
            [IO.File]::Move($Updated, $Original, $true)
        }
        $Dol = Join-Path $Data 'sys/main.dol'
        Invoke-Tool $DolphinExe @('convert', '-u', $DolphinUser, '-i', $Dol, '-o', $Candidate, '-f', 'iso')
        & (Join-Path $PSScriptRoot 'refresh_wii_hashes.ps1') $Candidate
    }
    Assert-Sha256 $Candidate $Manifest.target_sha256
    [IO.File]::Move($Candidate, $Output)
    Write-Host "패치 완료 (SHA-256 일치) $Output"
}
finally {
    foreach ($Name in $PreviousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($Name, $PreviousEnvironment[$Name], 'Process')
    }
    if (Test-Path -LiteralPath $Candidate -PathType Leaf) { Remove-Item -LiteralPath $Candidate }
    $ScratchPath = (Resolve-Path -LiteralPath $Scratch).ProviderPath
    if ($ScratchPath -eq (Join-Path $PSScriptRoot ".patch-$Token")) {
        Remove-Item -LiteralPath $ScratchPath -Recurse
    }
}
