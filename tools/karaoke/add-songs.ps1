<#
Copies songs you own (bought DRM-free, or ripped from your CDs) to the karaoke library.

  .\add-songs.ps1 "$HOME\Downloads\晴天.m4a"                 one song, into jay-chou
  .\add-songs.ps1 "$HOME\Music\Jay" -Collection jay-chou     every song in a folder
  .\add-songs.ps1 "$HOME\Downloads\晴天.m4a" -WhatIf         show what would happen

A lyrics file with the same name (晴天.lrc) is copied too. Your originals stay where they are,
and a file already in the library is skipped unless you add -Force.
Then press Rescan in Nightingale. Needs kubectl and access to the cluster.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory, Position = 0)][string[]]$Path,
    [ValidateSet('jay-chou', 'mandarin', 'cantonese', 'other')][string]$Collection = 'jay-chou',
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
# What Nightingale 1.5.0 reads from a folder, plus its own song bundles (.nge).
$audio = '.mp3', '.flac', '.ogg', '.opus', '.wav', '.m4a', '.aac', '.wma', '.aiff', '.aif',
    '.mp4', '.mkv', '.avi', '.webm', '.mov', '.m4v', '.nge'

$songs = @(foreach ($p in $Path) {
    $item = Get-Item -LiteralPath $p
    if ($item.PSIsContainer) { Get-ChildItem -LiteralPath $item.FullName -File } else { $item }
})
foreach ($s in $songs | Where-Object Extension -eq '.m4p') {
    Write-Warning "Skipped (copy-protected, Nightingale can't read it): $($s.Name)"
}
$songs = @($songs | Where-Object { $_.Extension -in $audio })
if (-not $songs) { Write-Warning 'No songs found.'; return }

$files = foreach ($s in $songs) {
    $s
    foreach ($ext in '.lrc', '.elrc') {
        $lyrics = [IO.Path]::ChangeExtension($s.FullName, $ext)
        if (Test-Path -LiteralPath $lyrics) { Get-Item -LiteralPath $lyrics }
    }
}

$pod = $null
foreach ($f in $files) {
    $target = "/media/songs/$Collection/$($f.Name)"
    if (-not $PSCmdlet.ShouldProcess($target, "Copy $($f.FullName)")) { continue }
    if (-not $pod) {
        $pod = kubectl -n karaoke get pod -l app=karaoke --field-selector=status.phase=Running -o 'jsonpath={.items[0].metadata.name}'
        if ($LASTEXITCODE -or -not $pod) { throw 'The karaoke pod is not running.' }
    }
    $size = kubectl -n karaoke exec $pod -c karaoke -- sh -c 'if [ -e "$1" ]; then stat -c %s "$1"; else echo none; fi' sh $target
    if ($LASTEXITCODE) { throw "Could not check $target" }
    if ($size -ne 'none' -and -not $Force) { Write-Host "Already there: $($f.Name)"; continue }
    # kubectl cp reads "C:" as a pod name, so copy from inside the file's folder.
    Push-Location -LiteralPath $f.DirectoryName
    try { kubectl cp --no-preserve "./$($f.Name)" "karaoke/${pod}:$target" -c karaoke } finally { Pop-Location }
    if ($LASTEXITCODE) { throw "Copy failed: $($f.Name)" }
    $size = kubectl -n karaoke exec $pod -c karaoke -- stat -c %s $target
    if ([int64]$size -ne $f.Length) { throw "Incomplete copy: $($f.Name) ($size of $($f.Length) bytes)" }
    Write-Host "Added: $Collection/$($f.Name)"
}
