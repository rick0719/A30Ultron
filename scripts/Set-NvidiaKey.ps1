$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$secretDir = Join-Path $root 'secrets'
$secretPath = Join-Path $secretDir 'nvidia-api-key.dpapi'

New-Item -ItemType Directory -Force -Path $secretDir | Out-Null
$key = Read-Host 'Cole a chave NVIDIA NIM (a entrada fica oculta)' -AsSecureString
if ($key.Length -lt 20) { throw 'A chave parece curta demais; nenhum arquivo foi salvo.' }

$encrypted = ConvertFrom-SecureString -SecureString $key
[System.IO.File]::WriteAllText($secretPath, $encrypted, (New-Object System.Text.UTF8Encoding($false)))

$account = "$env:USERDOMAIN\$env:USERNAME"
icacls $secretDir /inheritance:r /grant:r ($account + ':(OI)(CI)F') 'SYSTEM:(OI)(CI)F' | Out-Null
icacls $secretPath /inheritance:r /grant:r ($account + ':(F)') 'SYSTEM:(F)' | Out-Null

Write-Host 'Chave protegida com DPAPI para esta conta do Windows. O valor n?o foi exibido.'
