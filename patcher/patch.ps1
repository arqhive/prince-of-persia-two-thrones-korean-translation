#Requires -Version 5.1
param(
    [Parameter(Position = 0)][string]$Source,
    [Parameter(Position = 1)][string]$OutputDirectory,
    [string]$DolphinTool
)

$ErrorActionPreference = 'Stop'
$SystemFiles = @('sys/apploader.img', 'sys/bi2.bin', 'sys/main.dol')

function Invoke-Tool([string]$Executable, [string[]]$Arguments, [string]$Failure) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Failure (종료 코드 $LASTEXITCODE)" }
}

function Get-DolphinTool {
    if ($DolphinTool) { return (Get-Item -LiteralPath $DolphinTool).FullName }
    $Bundled = Join-Path $PSScriptRoot 'bin/DolphinTool.exe'
    if (Test-Path -LiteralPath $Bundled -PathType Leaf) { return $Bundled }
    $Installed = Get-Command DolphinTool.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($Installed) { return ($Installed | Select-Object -First 1).Source }
    throw 'RVZ를 처리하려면 DolphinTool.exe가 필요합니다. README.txt의 [원본 이미지]를 참고하세요.'
}

function Assert-FileHash([string]$Path, [string]$Expected, [string]$Failure) {
    $Stream = [IO.File]::OpenRead($Path)
    $Hasher = [Security.Cryptography.SHA256]::Create()
    try {
        $Actual = [BitConverter]::ToString($Hasher.ComputeHash($Stream)).Replace('-', '')
        if ($Actual -ne $Expected) { throw $Failure }
    }
    finally {
        $Hasher.Dispose()
        $Stream.Dispose()
    }
}

function Get-Partition([string]$Extracted) {
    if (Test-Path -LiteralPath (Join-Path $Extracted 'sys/boot.bin') -PathType Leaf) { return $Extracted }
    $Partitions = @(Get-ChildItem -LiteralPath $Extracted -Directory |
        Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'sys/boot.bin') -PathType Leaf })
    if ($Partitions.Count -ne 1) { throw '게임 파티션을 찾을 수 없습니다.' }
    return $Partitions[0].FullName
}

function Assert-OriginalDisc([string]$Partition, $Manifest) {
    $Boot = Join-Path $Partition 'sys/boot.bin'
    $Header = [IO.File]::ReadAllBytes($Boot)
    if ($Header.Length -lt 8) { throw '디스크 헤더가 잘렸습니다.' }
    $Id = [Text.Encoding]::ASCII.GetString($Header, 0, 6)
    if ($Id -cne $Manifest.game_id) {
        throw "지원하는 북미판($($Manifest.game_id))이 아닙니다. 읽은 게임 ID $Id"
    }
    if ($Header[6] -ne $Manifest.disc_number -or $Header[7] -ne $Manifest.revision) {
        throw '지원하는 디스크 리비전이 아닙니다.'
    }
    $Files = @(Get-ChildItem -LiteralPath (Join-Path $Partition 'files') -File -Recurse | ForEach-Object {
        $_.FullName.Substring($Partition.Length + 1).Replace('\', '/')
    }) + $SystemFiles
    if (Compare-Object -ReferenceObject @($Manifest.files.path) -DifferenceObject $Files -CaseSensitive) {
        throw '원본의 게임 파일 목록이 다릅니다.'
    }
    foreach ($Entry in $Manifest.files) {
        if (($Entry.path -cnotin $SystemFiles -and $Entry.path -cnotmatch '^files/[A-Za-z0-9_. -]+(/[A-Za-z0-9_. -]+)*$') -or
            ($Entry.path -split '/') -contains '..') {
            throw '패치 목록의 게임 파일 경로가 잘못되었습니다.'
        }
        $Path = Join-Path $Partition $Entry.path
        Assert-FileHash $Path $Entry.source_sha256 "원본 게임 파일이 다릅니다. ($($Entry.path))"
    }
}

function Apply-Deltas([string]$Partition, $Manifest) {
    foreach ($Entry in $Manifest.files | Where-Object { $_.delta }) {
        if ($Entry.delta -cnotmatch '^[0-9]{3}\.xdelta$') { throw '패치 파일 이름이 잘못되었습니다.' }
        $DeltaFile = Join-Path $PSScriptRoot ('data/' + $Entry.delta)
        $OriginalFile = Join-Path $Partition $Entry.path
        $PatchedFile = Join-Path $Scratch 'delta-output.bin'
        Assert-FileHash $DeltaFile $Entry.delta_sha256 "패치 파일이 손상됐습니다. ($($Entry.delta))"
        Invoke-Tool $Xdelta @('-d', '-D', '-R', '-s', $OriginalFile, $DeltaFile, $PatchedFile) "파일에 패치를 적용하지 못했습니다. ($($Entry.path))"
        Assert-FileHash $PatchedFile $Entry.target_sha256 "패치한 게임 파일이 다릅니다. ($($Entry.path))"
        [IO.File]::Replace($PatchedFile, $OriginalFile, (Join-Path $Scratch 'delta-backup.bin'))
        Remove-Item -LiteralPath (Join-Path $Scratch 'delta-backup.bin')
    }
}

function Read-GCWord([byte[]]$Bytes, [int]$Offset) {
    return [long]$Bytes[$Offset] * 0x1000000 + [long]$Bytes[$Offset + 1] * 0x10000 +
        [long]$Bytes[$Offset + 2] * 0x100 + $Bytes[$Offset + 3]
}

function Set-GCWord([byte[]]$Bytes, [int]$Offset, [long]$Value) {
    for ($i = 0; $i -lt 4; $i++) {
        $Bytes[$Offset + $i] = [byte](($Value -shr (24 - 8 * $i)) -band 0xff)
    }
}

function Copy-GCSection([IO.Stream]$Disc, [string]$Path, [long]$Offset) {
    $Disc.Position = $Offset
    $File = [IO.File]::OpenRead($Path)
    try { $File.CopyTo($Disc) }
    finally { $File.Dispose() }
}

function New-GameCubeImage([string]$Partition, [string]$OutputPath) {
    $Boot = [IO.File]::ReadAllBytes((Join-Path $Partition 'sys/boot.bin'))
    $Fst = [IO.File]::ReadAllBytes((Join-Path $Partition 'sys/fst.bin'))
    $Dol = Join-Path $Partition 'sys/main.dol'
    $Apploader = Get-Item -LiteralPath (Join-Path $Partition 'sys/apploader.img')
    $Count = Read-GCWord $Fst 8
    if ($Boot.Length -ne 0x440 -or (Read-GCWord $Boot 0x1c) -ne 0xc2339f3dL -or
        $Count -lt 1 -or 12 * $Count -gt $Fst.Length) { throw 'GameCube 디스크 구조가 잘못되었습니다.' }

    # GameCube uses its own unencrypted disc header and FST with byte offsets.
    $DolOffset = (0x2440 + $Apploader.Length + 0x1f) -band -32
    $FstOffset = ($DolOffset + (Get-Item -LiteralPath $Dol).Length + 0x1f) -band -32
    Set-GCWord $Boot 0x420 $DolOffset
    Set-GCWord $Boot 0x424 $FstOffset
    Set-GCWord $Boot 0x428 $Fst.Length
    Set-GCWord $Boot 0x42c $Fst.Length
    $DiscSize = 1459978240L
    $Cursor = $FstOffset + $Fst.Length
    $Folders = [Collections.Stack]::new()
    $Folders.Push(@{ End = $Count; Prefix = 'files/' })

    $Disc = [IO.File]::Open($OutputPath, 'CreateNew', 'Write')
    try {
        $Disc.Write($Boot, 0, $Boot.Length)
        Copy-GCSection $Disc (Join-Path $Partition 'sys/bi2.bin') 0x440
        Copy-GCSection $Disc $Apploader.FullName 0x2440
        Copy-GCSection $Disc $Dol $DolOffset
        for ($i = 1; $i -lt $Count; $i++) {
            while ($i -ge $Folders.Peek().End) { $null = $Folders.Pop() }
            $Entry = 12 * $i
            $NameAt = [int](12 * $Count + ((Read-GCWord $Fst $Entry) -band 0xffffff))
            if ($NameAt -ge $Fst.Length) { throw 'GameCube 파일 이름표가 잘못되었습니다.' }
            $NameEnd = [Array]::IndexOf($Fst, [byte]0, $NameAt)
            if ($NameEnd -lt 0) { throw 'GameCube 파일 이름이 끝나지 않았습니다.' }
            $Name = [Text.Encoding]::ASCII.GetString($Fst, $NameAt, $NameEnd - $NameAt)
            if ($Name -cnotmatch '^[A-Za-z0-9_. -]+$' -or $Name -in @('.', '..')) {
                throw 'GameCube 파일 이름이 잘못되었습니다.'
            }
            $Relative = $Folders.Peek().Prefix + $Name
            if ($Fst[$Entry] -eq 1) {
                $End = Read-GCWord $Fst ($Entry + 8)
                if ($End -le $i -or $End -gt $Folders.Peek().End) { throw 'GameCube 디렉터리 범위가 잘못되었습니다.' }
                $Folders.Push(@{ End = $End; Prefix = "$Relative/" })
            }
            else {
                $File = Get-Item -LiteralPath (Join-Path $Partition $Relative)
                $Cursor = ($Cursor + 0x7fff) -band -32768
                if ($Cursor + $File.Length -gt $DiscSize) { throw 'GameCube 디스크에 게임 파일을 담을 공간이 부족합니다.' }
                Set-GCWord $Fst ($Entry + 4) $Cursor
                Set-GCWord $Fst ($Entry + 8) $File.Length
                Copy-GCSection $Disc $File.FullName $Cursor
                $Cursor += $File.Length
            }
        }
        $Disc.Position = $FstOffset
        $Disc.Write($Fst, 0, $Fst.Length)
        $Disc.SetLength($DiscSize)
    }
    finally { $Disc.Dispose() }
}

$Manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'data/manifest.json') | ConvertFrom-Json
$Extensions = switch ($Manifest.game_id) {
    'GKME41' { '.iso', '.gcm', '.rvz' }
    'RPPE41' { '.iso', '.wbfs', '.rvz' }
    default { throw '패치 목록의 게임 ID가 잘못되었습니다.' }
}
if ($Manifest.format -ne 3 -or -not $Manifest.files) { throw '지원하는 패치 형식이 아닙니다.' }

if (-not $Source) {
    $Images = @(Get-ChildItem -LiteralPath $PSScriptRoot -File |
        Where-Object { $_.Extension -in $Extensions -and $_.BaseName -notlike '* (KOR)' })
    if ($Images.Count -ne 1) { throw '북미판 원본 이미지 하나를 패치하기.bat 위에 끌어다 놓으세요.' }
    $Source = $Images[0].FullName
}
$InputFile = Get-Item -LiteralPath $Source
if ($InputFile.PSIsContainer -or $InputFile.Extension -notin $Extensions) {
    throw "지원하는 원본 형식은 $($Extensions -join ', ')입니다."
}
if ($InputFile.BaseName -like '* (KOR)' -or $InputFile.Name -like '*.nkit.*') {
    throw '패치 전 원본 이미지를 지정해 주세요. NKit 이미지는 먼저 원래 형식으로 복원해 주세요.'
}
if (-not $OutputDirectory) { $OutputDirectory = $InputFile.DirectoryName }
if (-not (Test-Path -LiteralPath $OutputDirectory -PathType Container)) { throw "결과 폴더가 없습니다. ($OutputDirectory)" }
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).ProviderPath
$Output = Join-Path $OutputDirectory ($InputFile.BaseName + ' (KOR)' + $InputFile.Extension)
$IsRvz = $InputFile.Extension -eq '.rvz'
if ($IsRvz) { $Dolphin = Get-DolphinTool }
$Wit = Join-Path $PSScriptRoot 'bin/wit.exe'
$Xdelta = Join-Path $PSScriptRoot 'bin/xdelta3.exe'
$Token = [guid]::NewGuid().ToString('N')
$Scratch = Join-Path $PSScriptRoot ".patch-$Token"
$Candidate = Join-Path $OutputDirectory (".poptt-$Token" + $InputFile.Extension)
$PreviousEnvironment = @{}
foreach ($Name in @('TEMP', 'TMP', 'TMPDIR', 'XDELTA', 'WIT_OPT')) {
    $PreviousEnvironment[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
}
$null = New-Item -ItemType Directory -Path $Scratch
try {
    foreach ($Name in @('TEMP', 'TMP', 'TMPDIR')) {
        [Environment]::SetEnvironmentVariable($Name, $Scratch, 'Process')
    }
    foreach ($Name in @('XDELTA', 'WIT_OPT')) { [Environment]::SetEnvironmentVariable($Name, $null, 'Process') }
    $Image = Join-Path $Scratch ('original' + $InputFile.Extension)
    $Repacked = Join-Path $Scratch 'patched.iso'
    if ($IsRvz) {
        $UserDirectory = Join-Path $Scratch 'dolphin'
        $Image = Join-Path $Scratch 'original.iso'
        Invoke-Tool $Dolphin @('convert', '-u', $UserDirectory, '-i', $InputFile.FullName, '-o', $Image, '-f', 'iso') 'RVZ를 풀지 못했습니다.'
    }
    else { [IO.File]::Copy($InputFile.FullName, $Image) }
    Write-Host '원본 디스크에서 게임 파일을 확인합니다.'
    $Extracted = Join-Path $Scratch 'extracted'
    Push-Location -LiteralPath $Scratch
    try {
        Invoke-Tool $Wit @('EXTRACT', (Split-Path -Leaf $Image), 'extracted', '--psel', 'DATA') '이미지에서 게임 파일을 읽지 못했습니다.'
        $Partition = Get-Partition $Extracted
        Assert-OriginalDisc $Partition $Manifest
        Write-Host '게임 파일에 한글 패치를 적용합니다.'
        Apply-Deltas $Partition $Manifest
        Write-Host '한글판 이미지를 만듭니다.'
        if ($Manifest.game_id -eq 'GKME41') { New-GameCubeImage $Partition $Repacked }
        else {
            if ($InputFile.Extension -eq '.wbfs') { $Repacked = Join-Path $Scratch 'patched.wbfs' }
            $Format = if ($InputFile.Extension -eq '.wbfs') { '--wbfs' } else { '--iso' }
            Invoke-Tool $Wit @('COPY', $Partition.Substring($Scratch.Length + 1), (Split-Path -Leaf $Repacked), $Format) '이미지를 다시 묶지 못했습니다.'
        }
    }
    finally { Pop-Location }
    if ($IsRvz) {
        Invoke-Tool $Dolphin @('convert', '-u', $UserDirectory, '-i', $Repacked, '-o', $Candidate,
            '-f', 'rvz', '-b', '131072', '-c', 'zstd', '-l', '5') 'RVZ로 저장하지 못했습니다.'
    }
    else { [IO.File]::Move($Repacked, $Candidate) }
    if (Test-Path -LiteralPath $Output -PathType Leaf) {
        $Backup = Join-Path $OutputDirectory ".poptt-$Token.backup"
        [IO.File]::Replace($Candidate, $Output, $Backup)
        Remove-Item -LiteralPath $Backup
    }
    else { [IO.File]::Move($Candidate, $Output) }
    Write-Host "완료 $Output"
}
finally {
    foreach ($Name in $PreviousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($Name, $PreviousEnvironment[$Name], 'Process')
    }
    if (Test-Path -LiteralPath $Candidate -PathType Leaf) { Remove-Item -LiteralPath $Candidate }
    $ScratchPath = (Resolve-Path -LiteralPath $Scratch).ProviderPath
    if ($ScratchPath -eq (Join-Path $PSScriptRoot ".patch-$Token") -and
        -not ((Get-Item -LiteralPath $ScratchPath).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Remove-Item -LiteralPath $ScratchPath -Recurse
    }
}
