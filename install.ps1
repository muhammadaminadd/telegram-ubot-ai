# Install tgub on Windows (PowerShell):
#   irm https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.ps1 | iex
# No git needed. Uses uv if present, else pipx, else installs pipx for the current user. No admin rights needed.

$src = if ($env:TGUB_SOURCE) { $env:TGUB_SOURCE } else { 'https://github.com/muhammadaminadd/telegram-ubot-ai/archive/refs/heads/main.zip' }

function Say($m) { Write-Host "tgub: $m" }

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Say 'installing with uv'
    uv tool install --force --python '>=3.10' $src
    if ($LASTEXITCODE) { throw 'uv install failed' }
    uv tool update-shell 2>$null | Out-Null
}
else {
    $py = $null
    foreach ($c in @('py -3', 'python', 'python3')) {
        $exe, $arg = $c -split ' ', 2
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        & $exe @($arg | Where-Object { $_ }) -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>$null
        if ($LASTEXITCODE -eq 0) { $py = @($exe) + @($arg | Where-Object { $_ }); break }
    }
    if (-not $py) {
        throw 'Python 3.10+ not found. Install it with: winget install Python.Python.3.12  (or from https://www.python.org/downloads/), then run this again.'
    }
    $pyExe = $py[0]; $pyArgs = @($py | Select-Object -Skip 1)

    & $pyExe @pyArgs -m pipx --version 2>$null | Out-Null
    if ($LASTEXITCODE) {
        Say 'installing pipx for the current user'
        & $pyExe @pyArgs -m pip install --user --quiet pipx
        if ($LASTEXITCODE) { throw 'could not install pipx' }
    }
    Say 'installing with pipx'
    & $pyExe @pyArgs -m pipx install --force $src
    if ($LASTEXITCODE) { throw 'pipx install failed' }
    & $pyExe @pyArgs -m pipx ensurepath 2>$null | Out-Null
}

Say 'done. Open a new terminal, then run: tgub --help'
