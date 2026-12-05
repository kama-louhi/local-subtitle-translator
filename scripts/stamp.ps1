# Which list of packages an environment was set up from: when a newer download brings another list, set up again.
function Get-PackageStamp {
    $root = Split-Path -Parent $PSScriptRoot
    (@("requirements.txt", "constraints.txt") | ForEach-Object { (Get-FileHash -LiteralPath (Join-Path $root $_) -Algorithm SHA256).Hash }) -join " "
}
