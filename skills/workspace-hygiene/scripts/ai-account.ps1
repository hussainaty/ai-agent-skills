# ai-account.ps1 - per-account CLI tokens (Vercel, Supabase, GitHub ...) so the agent works through
# CLIs instead of a logged-in browser. Tokens are encrypted with Windows DPAPI for the current
# Windows user only and are put into the environment of one child command, never printed.
#
#   set  <account> <service>          the USER runs this; prompts for the token (hidden input)
#   exec <account> -- <command> [args]  run one command with that account's tokens in its env
#                                     (the -- keeps the command's own -flags away from this script)
#   list                              accounts and services that have a token (names only)
#   import <file>                     the USER fills a file of lines  account.service=token ; every
#                                     filled line is encrypted, then the file is overwritten and deleted
#
# Services and the variable each sets: vercel=VERCEL_TOKEN, supabase=SUPABASE_ACCESS_TOKEN,
# github=GH_TOKEN; any other service name sets <SERVICE>_TOKEN.
# Data: $env:AI_BROWSER_HOME\tokens (default D:\job\ai-browser\tokens).

param(
    [Parameter(Position = 0, Mandatory = $true)] [ValidateSet('set', 'exec', 'list', 'import')] [string]$Action,
    [Parameter(Position = 1)] [string]$Account,
    [Parameter(Position = 2, ValueFromRemainingArguments = $true)] [string[]]$Rest = @()
)

$ErrorActionPreference = 'Stop'
$Vars = @{ vercel = 'VERCEL_TOKEN'; supabase = 'SUPABASE_ACCESS_TOKEN'; github = 'GH_TOKEN' }
$Home_ = if ($env:AI_BROWSER_HOME) { $env:AI_BROWSER_HOME } else { 'D:\job\ai-browser' }
$Dir = Join-Path $Home_ 'tokens'

function Assert-Name([string]$n, [string]$what) {
    if ($n -notmatch '^[a-z0-9][a-z0-9-]{0,39}$') { throw "$what must be lowercase letters, digits and '-' (got '$n')" }
}
function Get-Var([string]$service) {
    if ($Vars.ContainsKey($service)) { return $Vars[$service] }
    return ($service.ToUpper() -replace '-', '_') + '_TOKEN'
}
function Save-Token([string]$account, [string]$service, [Security.SecureString]$secure) {
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    $secure | ConvertFrom-SecureString | Set-Content -Path (Join-Path $Dir "$account.$service.dpapi") -Encoding ASCII
}

switch ($Action) {
    'set' {
        Assert-Name $Account 'account'
        $service = $Rest[0]
        Assert-Name $service 'service'
        Save-Token $Account $service (Read-Host -AsSecureString "Token for $service ($Account)")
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
                $var = Get-Var $service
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
    'import' {
        $file = $Account
        if (-not $file -or -not (Test-Path -LiteralPath $file -PathType Leaf)) { throw 'usage: ai-account.ps1 import <file>' }
        $lines = Get-Content -LiteralPath $file
        $n = 0; $bad = @()
        foreach ($line in $lines) {
            $l = $line.Trim()
            if (-not $l -or $l.StartsWith('#')) { continue }
            $i = $l.IndexOf('=')
            if ($i -lt 1) { $bad += '(line without =)'; continue }
            $key = $l.Substring(0, $i).Trim(); $value = $l.Substring($i + 1).Trim().Trim('"')
            if (-not $value) { continue }
            $parts = $key.Split('.')
            if ($parts.Count -ne 2 -or $parts[0] -notmatch '^[a-z0-9][a-z0-9-]{0,39}$' -or $parts[1] -notmatch '^[a-z0-9][a-z0-9-]{0,39}$') { $bad += $key; continue }
            Save-Token $parts[0] $parts[1] (ConvertTo-SecureString $value -AsPlainText -Force)
            Write-Output "saved $($parts[1]) token for $($parts[0])"; $n++
        }
        if ($bad.Count) {
            Write-Output "saved $n token(s); NOT deleting the file because these lines have bad names: $($bad -join ', ')"
            Write-Output 'fix them (lowercase account.service=token) and import again'
            exit 1
        }
        # Overwrite the plain text before deleting, so no readable copy stays on disk.
        $len = (Get-Item -LiteralPath $file).Length
        [IO.File]::WriteAllBytes((Resolve-Path -LiteralPath $file).Path, (New-Object byte[] ([Math]::Max($len, 1))))
        Remove-Item -LiteralPath $file -Force
        Write-Output "imported $n token(s); file deleted"
    }
    'list' {
        Get-ChildItem -Path $Dir -Filter '*.dpapi' -ErrorAction SilentlyContinue |
            ForEach-Object { $p = $_.BaseName.Split('.'); "{0,-24} {1}" -f $p[0], $p[1] }
    }
}
