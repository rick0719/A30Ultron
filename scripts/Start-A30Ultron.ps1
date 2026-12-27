$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$secretPath = Join-Path $root 'secrets\nvidia-api-key.dpapi'

if (-not (Test-Path $secretPath)) {
    throw 'Chave NVIDIA ainda n?o configurada. Execute scripts\Set-NvidiaKey.ps1 uma vez.'
}
if (Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue) {
    throw 'A porta 8000 j? est? ocupada. Verifique o processo antes de iniciar o A30Ultron.'
}
try {
    $health = Invoke-RestMethod 'http://127.0.0.1:8010/health' -TimeoutSec 4
    if ($health.status -ne 'ok') { throw 'O host A30 n?o respondeu como saud?vel.' }
} catch {
    throw 'O host A30 precisa estar ativo em 127.0.0.1:8010 antes de iniciar o A30Ultron.'
}

$secure = ConvertTo-SecureString (Get-Content -LiteralPath $secretPath -Raw)
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    $env:NVIDIA_API_KEY = $plain
    $env:NIM_API_KEY = $plain
    $env:A30_HOST_URL = 'http://127.0.0.1:8010'
    $env:A30_SKILLS_DIR = Join-Path $env:USERPROFILE 'agente_a30\skills'

    # The HUD's primary /v1/ultron/reply/stream path uses ultron_brain,
    # not the generic OpenAI-compatible engine configured by `ultron serve`.
    # Route that brain to the same Nemotron NIM model explicitly.
    $env:ULTRON_PROVIDER = 'nvidia'
    $env:ULTRON_API_BASE = 'https://integrate.api.nvidia.com/v1'
    $env:ULTRON_BRAIN_MODEL = 'nvidia/nemotron-3.5-lightning-30b-a3b'
    $env:ULTRON_BRAIN_EFFORT = 'none'

    $uiScript = Join-Path $PSScriptRoot 'Start-A30UltronUI.ps1'
    $uiListening = Get-NetTCPConnection -State Listen -LocalPort 5173 -ErrorAction SilentlyContinue
    if (-not $uiListening) {
        Start-Process powershell.exe -ArgumentList @(
            '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', $uiScript
        ) -WorkingDirectory $root
    }

    Set-Location $root
    uv run ultron serve --host 127.0.0.1 --port 8000 --engine nim --model 'nvidia/nemotron-3.5-lightning-30b-a3b'
} finally {
    $env:NVIDIA_API_KEY = $null
    $env:NIM_API_KEY = $null
    $env:A30_HOST_URL = $null
    $env:A30_SKILLS_DIR = $null
    $env:ULTRON_PROVIDER = $null
    $env:ULTRON_API_BASE = $null
    $env:ULTRON_BRAIN_MODEL = $null
    $env:ULTRON_BRAIN_EFFORT = $null
    if ($pointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
    $plain = $null
}
