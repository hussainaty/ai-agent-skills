# ai-account.ps1 - per-account CLI tokens (Vercel, Supabase, GitHub ...) so the agent works through
# CLIs instead of a logged-in browser. Tokens are encrypted with Windows DPAPI for the current
# Windows user only and are put into the environment of one child command, never printed.
#
#   set  <account> <service>          the USER runs this; prompts for the token (hidden input)
#   exec <account> -- <command> [args]  run one command with that account's tokens in its env
#                                     (the -- keeps the command's own -flags away from this script)
#   list                              accounts and services that have a token (names only)
#
# Services and the variable each sets: vercel=VERCEL_TOKEN, supabase=SUPABASE_ACCESS_TOKEN,
# github=GH_TOKEN. Data: $env:AI_BROWSER_HOME\tokens (default D:\ai-browser\tokens).

param(
    [Parameter(Position = 0, Mandatory = $true)] [ValidateSet('set', 'exec', 'list')] [string]$Action,
    [Parameter(Position = 1)] [string]$Account,
    [Parameter(Position = 2, ValueFromRemainingArguments = $true)] [string[]]$Rest = @()
)

$ErrorActionPreference = 'Stop'
$Vars = @{ vercel = 'VERCEL_TOKEN'; supabase = 'SUPABASE_ACCESS_TOKEN'; github = 'GH_TOKEN' }
$Home_ = if ($env:AI_BROWSER_HOME) { $env:AI_BROWSER_HOME } else { 'D:\ai-browser' }
$Dir = Join-Path $Home_ 'tokens'

function Assert-Name([string]$n, [string]$what) {
    if ($n -notmatch '^[a-z0-9][a-z0-9-]{0,39}$') { throw "$what must be lowercase letters, digits and '-' (got '$n')" }
}

switch ($Action) {
    'set' {
        Assert-Name $Account 'account'
        $service = $Rest[0]
        if (-not $Vars.ContainsKey($service)) { throw "service must be one of: $($Vars.Keys -join ', ')" }
        New-Item -ItemType Directory -Force -Path $Dir | Out-Null
        $secure = Read-Host -AsSecureString "Token for $service ($Account)"
        $secure | ConvertFrom-SecureString | Set-Content -Path (Join-Path $Dir "$Account.$service.dpapi") -Encoding ASCII
        Write-Output "saved $service token for $Account"
    }
    'exec' {
        Assert-Name $Account 'account'
        if (-not $Rest.Count) { throw 'usage: ai-account.ps1 exec <account> -- <command> [args]' }
        $files = Get-ChildItem -Path $Dir -Filter "$Account.*.dpapi" -ErrorAction SilentlyContinue
        if (-not $files) { throw "no tokens for '$Account'; the user runs: ai-account.ps1 set $Account <service>" }
        $saved = @{}
        try {
            foreach ($f in $files) {
                $service = $f.BaseName.Split('.')[1]
                if (-not $Vars.ContainsKey($service)) { continue }
                $var = $Vars[$service]
                $saved[$var] = [Environment]::GetEnvironmentVariable($var, 'Process')
                $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR(
                    [Runtime.InteropServices.Marshal]::SecureStringToBSTR((Get-Content $f.FullName | ConvertTo-SecureString)))
                [Environment]::SetEnvironmentVariable($var, $plain, 'Process')
            }
            $exe = $Rest[0]; $cmdArgs = @($Rest | Select-Object -Skip 1)
            # Windows PowerShell 5.1 turns a native command's stderr into error records; under
            # 'Stop' the first one would abort the command, so let them pass as output.
            $ErrorActionPreference = 'Continue'
            & $exe @cmdArgs
            exit $LASTEXITCODE
        } finally {
            foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], 'Process') }
        }
    }
    'list' {
        Get-ChildItem -Path $Dir -Filter '*.dpapi' -ErrorAction SilentlyContinue |
            ForEach-Object { $p = $_.BaseName.Split('.'); "{0,-24} {1}" -f $p[0], $p[1] }
    }
}
