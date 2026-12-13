# Bifrost edition: network-isolated bundle smoke for the fork's NSIS installer.
#
# Silently installs the built NSIS installer, blocks every public host through
# the blackhole proxy (loopback stays open for the chat driver's mock
# provider), then drives the same chat smoke as the macOS leg. A green run
# proves the bundled app installs, creates a profile, starts its gateway and
# chats with no access to github.com / pypi.org / nodejs.org /
# registry.npmjs.org. See bundle-smoke-macos.sh for the proxy caveat.
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)][string]$Artifact,
  [Parameter(Mandatory = $true)][string]$Commit,
  [string]$Tag = '',
  [Parameter(Mandatory = $true)][string]$Work,
  [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = 'Stop'

function Fail([string]$Message) { Write-Error "bifrost bundle smoke: $Message" }
if (-not (Test-Path $Artifact)) { Fail "artifact not found: $Artifact" }
if ([System.IO.Path]::GetFileName($Artifact) -notlike '*-x64.exe') { Fail "expected an x64 NSIS installer: $Artifact" }

New-Item -ItemType Directory -Force $Work, $Out | Out-Null
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$assets = Join-Path $repo 'tests/install/e2e-assets'
$proxy = $null
$uninstaller = $null

# Blackhole proxy: 403 for everything; loopback is untouched.
$probe = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$probe.Start()
$proxyPort = ($probe.LocalEndpoint).Port
$probe.Stop()
# Quote the script path explicitly: PS 5.1 joins ArgumentList items without quoting.
$proxyArgs = '"{0}" {1}' -f (Join-Path $repo 'scripts/bifrost/blackhole_proxy.py'), $proxyPort
$proxy = Start-Process -FilePath python -ArgumentList $proxyArgs -PassThru -WindowStyle Hidden

try {
  $env:HTTPS_PROXY = "http://127.0.0.1:$proxyPort"
  $env:HTTP_PROXY = $env:HTTPS_PROXY
  $env:ALL_PROXY = $env:HTTPS_PROXY
  $env:NO_PROXY = '127.0.0.1,localhost,::1'
  $env:no_proxy = $env:NO_PROXY

  # NSIS per-user silent install (electron-builder's default is per-user).
  $process = Start-Process -FilePath $Artifact -ArgumentList '/S' -Wait -PassThru
  if ($process.ExitCode -ne 0) { Fail "NSIS installer exited with $($process.ExitCode)" }

  $candidates = @()
  foreach ($root in @("$env:LocalAppData\Programs", "$env:ProgramFiles", "${env:ProgramFiles(x86)}")) {
    if (Test-Path $root) {
      $candidates += Get-ChildItem -Path $root -Filter 'Hermes*.exe' -Recurse -Depth 2 -ErrorAction SilentlyContinue
    }
  }
  if ($candidates.Count -ne 1) { Fail "expected exactly one installed Hermes exe, found $($candidates.Count)" }
  $exe = $candidates[0].FullName
  $appDir = $candidates[0].DirectoryName
  $payloadRoot = Join-Path $appDir 'resources\agent-payload'
  if (-not (Test-Path $payloadRoot)) { Fail "payload missing next to the installed exe: $payloadRoot" }
  $uninstaller = Get-ChildItem -Path $appDir -Filter 'Uninstall*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1

  $hermesHome = Join-Path $Work 'home'
  $userData = Join-Path $Work 'user-data'
  New-Item -ItemType Directory -Force $hermesHome, $userData | Out-Null

  $driverArgs = @(
    (Join-Path $assets 'desktop-smoke.ts'),
    '--exe', $exe, '--root', $payloadRoot, '--origin', 'bundled',
    '--home', $hermesHome, '--user-data', $userData, '--out', $Out,
    '--phase', 'installed', '--expect-commit', $Commit
  )
  & node $driverArgs
  if ($LASTEXITCODE -ne 0) { Fail "chat smoke exited with $LASTEXITCODE" }
} finally {
  if ($proxy -and -not $proxy.HasExited) { Stop-Process -Id $proxy.Id -Force -ErrorAction SilentlyContinue }
  # Always uninstall on the persistent self-hosted runner so the next run sees one exe.
  if ($uninstaller) {
    Start-Process -FilePath $uninstaller.FullName -ArgumentList '/S' -Wait -ErrorAction SilentlyContinue
  }
  $env:HTTPS_PROXY = $null; $env:HTTP_PROXY = $null; $env:ALL_PROXY = $null
  $env:NO_PROXY = $null; $env:no_proxy = $null
}
