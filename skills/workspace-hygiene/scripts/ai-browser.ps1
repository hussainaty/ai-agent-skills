# ai-browser.ps1 - one Chrome profile per account context, opened by the agent on demand and
# closed when it is no longer needed. The user's own Chrome window is never touched.
#
#   setup <name> [-Url <url>...]   create the profile and open a normal Chrome window on it so the
#                                  user signs in once (Google, Supabase, Vercel ...). Not automated.
#   open  <name> [-Url <url>] [-Headed]   start the profile under agent-browser (headless by default)
#   run   <name> -- <agent-browser args...>  run one agent-browser command in that profile's session
#                                  (the -- keeps flags such as -i away from this script)
#   close <name> | close-all | sweep [-IdleMinutes 20] | list
#
# Data lives under $env:AI_BROWSER_HOME (default D:\job\ai-browser): profiles\<name>, open.json, logs.
# Only sessions recorded in open.json (all named "ab-<name>") are ever closed.

param(
    [Parameter(Position = 0, Mandatory = $true)]
    [ValidateSet('setup', 'open', 'run', 'close', 'close-all', 'sweep', 'list')]
    [string]$Action,
    [Parameter(Position = 1)] [string]$Name,
    [string[]]$Url = @(),
    [switch]$Headed,
    [int]$IdleMinutes = 20,
    [Parameter(ValueFromRemainingArguments = $true)] [string[]]$Rest = @()
)

$ErrorActionPreference = 'Stop'
# From another shell (powershell -File ... -Url a,b) the list arrives as one string.
$Url = @($Url | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$Home_ = if ($env:AI_BROWSER_HOME) { $env:AI_BROWSER_HOME } else { 'D:\job\ai-browser' }
$Profiles = Join-Path $Home_ 'profiles'
$Registry = Join-Path $Home_ 'open.json'
$Logs = Join-Path $Home_ 'logs'
$Chrome = if ($env:AI_BROWSER_CHROME) { $env:AI_BROWSER_CHROME } else {
    (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe' -ErrorAction SilentlyContinue).'(default)' }

function Assert-Name([string]$n) {
    if ($n -notmatch '^[a-z0-9][a-z0-9-]{0,39}$') { throw "name must be lowercase letters, digits and '-' (got '$n')" }
}
function Get-Registry {
    if (-not (Test-Path $Registry)) { return @{} }
    $h = @{}
    $raw = Get-Content $Registry -Raw
    if ($raw.Trim()) { (ConvertFrom-Json $raw).PSObject.Properties | ForEach-Object { $h[$_.Name] = $_.Value } }
    return $h
}
function Save-Registry($h) {
    New-Item -ItemType Directory -Force -Path $Home_ | Out-Null
    ($h | ConvertTo-Json -Depth 3) | Set-Content -Path $Registry -Encoding UTF8
}
function Get-ABExe {
    if ($env:AI_BROWSER_AB) { return $env:AI_BROWSER_AB }
    $cmd = Get-Command agent-browser.cmd -ErrorAction SilentlyContinue
    if ($cmd) {
        $exe = Join-Path (Split-Path $cmd.Source) 'node_modules\agent-browser\bin\agent-browser-win32-x64.exe'
        if (Test-Path $exe) { return $exe }
    }
    $cmd = Get-Command agent-browser -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    throw 'agent-browser not found; install it or set AI_BROWSER_AB'
}
function ConvertTo-ArgString([string[]]$a) {
    ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join ' '
}
function Invoke-AB([string]$n, [string[]]$abArgs, [int]$TimeoutSec = 120) {
    # agent-browser leaves a daemon running that inherits the caller's output handles, so a pipe
    # (or PowerShell's own capture) never closes. Write to files and wait for this process only.
    New-Item -ItemType Directory -Force -Path $Logs | Out-Null
    $out = Join-Path $Logs "$n.out.log"; $err = Join-Path $Logs "$n.err.log"
    $all = @('--session', "ab-$n") + $abArgs
    $p = Start-Process -FilePath (Get-ABExe) -ArgumentList (ConvertTo-ArgString $all) -NoNewWindow -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle  # Windows PowerShell 5.1 reports no ExitCode unless the handle is opened early
    if (-not $p.WaitForExit($TimeoutSec * 1000)) { throw "agent-browser did not finish in $TimeoutSec s (logs: $out)" }
    $p.WaitForExit()  # lets .NET record the exit code
    Get-Content $out -Tail 40 -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { Get-Content $err -Tail 10 -ErrorAction SilentlyContinue; throw "agent-browser exited $($p.ExitCode) (logs: $out)" }
}
function Close-One([string]$n, $reg) {
    try { Invoke-AB $n @('close') | Out-Null; Write-Output "closed $n" } catch { Write-Output "close $n failed: $_" }
    $reg.Remove($n)
}

switch ($Action) {
    'setup' {
        Assert-Name $Name
        if (-not $Chrome) { throw 'Chrome not found; set AI_BROWSER_CHROME' }
        $dir = Join-Path $Profiles $Name
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $urls = if ($Url.Count) { $Url } else { @('https://accounts.google.com') }
        Start-Process -FilePath $Chrome -ArgumentList (@("--user-data-dir=`"$dir`"", '--no-first-run', '--new-window') + $urls)
        Write-Output "Sign in to every account this context needs in the window that opened, then close that window. Profile: $dir"
    }
    'open' {
        Assert-Name $Name
        $dir = Join-Path $Profiles $Name
        if (-not (Test-Path $dir)) { throw "no profile '$Name'; the user runs: ai-browser.ps1 setup $Name" }
        $abArgs = @('--profile', $dir, '--executable-path', $Chrome)
        if ($Headed) { $abArgs += '--headed' }
        $abArgs += @('open', $(if ($Url.Count) { $Url[0] } else { 'about:blank' }))
        Invoke-AB $Name $abArgs
        $reg = Get-Registry
        $reg[$Name] = [pscustomobject]@{ session = "ab-$Name"; opened = (Get-Date).ToString('o'); lastUsed = (Get-Date).ToString('o') }
        Save-Registry $reg
    }
    'run' {
        Assert-Name $Name
        $reg = Get-Registry
        if (-not $reg.ContainsKey($Name)) { throw "'$Name' is not open; run: ai-browser.ps1 open $Name" }
        Invoke-AB $Name $Rest
        $reg[$Name].lastUsed = (Get-Date).ToString('o'); Save-Registry $reg
    }
    'close' { Assert-Name $Name; $reg = Get-Registry; Close-One $Name $reg; Save-Registry $reg }
    'close-all' { $reg = Get-Registry; foreach ($n in @($reg.Keys)) { Close-One $n $reg }; Save-Registry $reg }
    'sweep' {
        $reg = Get-Registry; $cut = (Get-Date).AddMinutes(-$IdleMinutes)
        foreach ($n in @($reg.Keys)) { if ([datetime]$reg[$n].lastUsed -lt $cut) { Close-One $n $reg } }
        Save-Registry $reg
    }
    'list' {
        $known = if (Test-Path $Profiles) { (Get-ChildItem $Profiles -Directory).Name } else { @() }
        $reg = Get-Registry
        foreach ($n in $known) { "{0,-24} {1}" -f $n, $(if ($reg.ContainsKey($n)) { "open, last used $($reg[$n].lastUsed)" } else { 'closed' }) }
    }
}
