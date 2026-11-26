param([Parameter(Mandatory)][string]$Image)

$ErrorActionPreference = 'Stop'

function Read-At($Disc, [long]$Position, [int]$Size) {
    $Data = [byte[]]::new($Size)
    $Disc.Position = $Position
    $Disc.ReadExactly($Data, 0, $Size)
    return ,$Data
}

function Read-BigWord($Data, [int]$Offset) {
    return [long]$Data[$Offset] * 0x1000000 + [long]$Data[$Offset + 1] * 0x10000 +
        [long]$Data[$Offset + 2] * 0x100 + [long]$Data[$Offset + 3]
}

$Disc = [System.IO.File]::Open((Resolve-Path -LiteralPath $Image).Path, 'Open', 'ReadWrite')
$Aes = [System.Security.Cryptography.Aes]::Create()
$NoPadding = [System.Security.Cryptography.PaddingMode]::None
try {
    $Header = Read-At $Disc 0 0x62
    if ([Text.Encoding]::ASCII.GetString($Header, 0, 6) -ne 'RPPE41' -or
        $Header[0x60] -ne 0 -or $Header[0x61] -ne 0) {
        throw 'Expected an encrypted RPPE41 Wii image'
    }
    $Partitions = Read-At $Disc 0x40000 8
    if ((Read-BigWord $Partitions 0) -ne 1) {
        throw 'Expected a single game partition'
    }
    $PartitionEntry = Read-At $Disc (4 * (Read-BigWord $Partitions 4)) 8
    if ((Read-BigWord $PartitionEntry 4) -ne 0) {
        throw 'Expected a game partition'
    }
    $Partition = 4 * (Read-BigWord $PartitionEntry 0)
    $Info = Read-At $Disc $Partition 0x2c0
    $TmdSize = Read-BigWord $Info 0x2a4
    $TmdAt = $Partition + 4 * (Read-BigWord $Info 0x2a8)
    $H3At = $Partition + 4 * (Read-BigWord $Info 0x2b4)
    $DataAt = $Partition + 4 * (Read-BigWord $Info 0x2b8)
    $DataSize = 4 * (Read-BigWord $Info 0x2bc)
    $WiiGroup = 0x200000
    $Groups = [int][Math]::Ceiling($DataSize / $WiiGroup)
    $H3 = [byte[]]::new(0x18000)
    if ($DataAt + $DataSize -gt $Disc.Length -or $Groups * 20 -gt $H3.Length -or
        $Info[0x1f1] -ne 0 -or $TmdSize -ne 0x208 -or $H3At + $H3.Length -gt $DataAt) {
        throw 'Unexpected Wii partition metadata'
    }
    $Tmd = Read-At $Disc $TmdAt $TmdSize
    if ((Read-BigWord $Tmd 0) -ne 0x00010001 -or $Tmd[0x1de] -ne 0 -or $Tmd[0x1df] -ne 1) {
        throw 'Expected a Wii TMD with one content record'
    }

    # Use the retail Wii disc format key defined by Dolphin's IOSC.
    $Aes.Key = [Convert]::FromHexString('ebe42a225e8593e448d9c5457381aaf7')
    $TitleIv = [byte[]]::new(16)
    [Array]::Copy($Info, 0x1dc, $TitleIv, 0, 8)
    $Aes.Key = $Aes.DecryptCbc([byte[]]$Info[0x1bf..0x1ce], $TitleIv, $NoPadding)
    $ZeroIv = [byte[]]::new(16)
    $InitialBlock = Read-At $Disc $DataAt 0x8000
    $Check = $Aes.DecryptCbc([byte[]]$InitialBlock[0x400..0x7fff],
        [byte[]]$InitialBlock[0x3d0..0x3df], $NoPadding)
    if ((Read-BigWord $Check 0x18) -ne 0x5d1c9ea3) {
        throw 'Could not verify the Wii partition decryption'
    }

    for ($Group = 0; $Group -lt $Groups; $Group++) {
        $HashBlock = $Aes.DecryptCbc((Read-At $Disc ($DataAt + [long]$Group * $WiiGroup) 0x400),
            $ZeroIv, $NoPadding)
        $H2 = [byte[]]$HashBlock[0x340..0x3df]
        $Hash = [System.Security.Cryptography.SHA1]::HashData($H2)
        [Array]::Copy($Hash, 0, $H3, 20 * $Group, 20)
    }
    $Disc.Position = $H3At
    $Disc.Write($H3)
    $Disc.Position = $TmdAt + 0x1f4
    $Disc.Write([System.Security.Cryptography.SHA1]::HashData($H3))
    Write-Output "Refreshed Wii partition hashes for $Groups groups"
}
finally {
    $Aes.Dispose()
    $Disc.Dispose()
}
