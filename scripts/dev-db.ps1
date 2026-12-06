#Requires -Version 5.1
<#
.SYNOPSIS
    Manages the local portable MariaDB 12.3 LTS dev instance inside .local/.
    Binds strictly to 127.0.0.1:3306 (never exposed externally).
    Stores generated dev credentials in gitignored .local/.env.local.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('init', 'start', 'stop', 'status', 'test')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$MariaDir = Join-Path $LocalDir 'mariadb'
$DataDir = Join-Path $LocalDir 'mariadb-data'
$EnvFile = Join-Path $LocalDir '.env.local'
$PidFile = Join-Path $DataDir 'mariadb.pid'
$ErrLog = Join-Path $DataDir 'mariadb.err'
$MyIni = Join-Path $DataDir 'my.ini'

$Mariadbd = Join-Path $MariaDir 'bin\mariadbd.exe'
$MariaClient = Join-Path $MariaDir 'bin\mariadb.exe'
$MariaAdmin = Join-Path $MariaDir 'bin\mariadb-admin.exe'
$MariaInstallDb = Join-Path $MariaDir 'bin\mariadb-install-db.exe'

function New-RandomPassword {
    param([int]$Length = 24)
    $chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    $bytes = New-Object byte[] $Length
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $sb = New-Object System.Text.StringBuilder
    foreach ($b in $bytes) { [void]$sb.Append($chars[$b % $chars.Length]) }
    return $sb.ToString()
}

function Read-EnvFile {
    $map = @{}
    if (Test-Path $EnvFile) {
        Get-Content $EnvFile | ForEach-Object {
            $line = $_.Trim()
            if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
                $parts = $line.Split('=', 2)
                $map[$parts[0].Trim()] = $parts[1].Trim()
            }
        }
    }
    return $map
}

function Ensure-EnvFile {
    if (-not (Test-Path $EnvFile)) {
        New-Item -ItemType Directory -Force -Path $LocalDir | Out-Null
        $dbPass = New-RandomPassword 24
        $rootPass = New-RandomPassword 28
        $content = @"
# Auto-generated local dev secrets (GITIGNORED - never commit or share)
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=qbox_dev
DB_USER=qbox_dev
DB_PASS=$dbPass
DB_ROOT_PASS=$rootPass
TXADMIN_PORT=40120
TXADMIN_PROFILE=qbox_dev
FXSERVER_PORT=30120
SV_MAXCLIENTS=8
"@
        Set-Content -Path $EnvFile -Value $content -Encoding UTF8
        Write-Host "Generated local credentials file at $EnvFile (gitignored)."
    }
    return Read-EnvFile
}

function Test-DbListening {
    param([int]$Port = 3306)
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $connected = $iar.AsyncWaitHandle.WaitOne(500, $false)
        if ($connected -and $client.Connected) {
            $client.EndConnect($iar)
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        return $false
    }
}

function Invoke-SqlWithDefaults {
    param(
        [string]$User,
        [string]$Password,
        [string]$Sql,
        [string]$Database = '',
        [int]$Port = 3306
    )
    $tmpCnf = [System.IO.Path]::GetTempFileName()
    try {
        $cnfBody = "[client]`nhost=127.0.0.1`nport=$Port`nuser=$User`npassword=$Password`n"
        [System.IO.File]::WriteAllText($tmpCnf, $cnfBody, (New-Object System.Text.UTF8Encoding($false)))
        $argsList = @("--defaults-extra-file=$tmpCnf", '--protocol=tcp', '--batch', '--raw')
        if ($Database) { $argsList += $Database }
        $argsList += @('-e', $Sql)
        $out = & $MariaClient @argsList 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "MariaDB query failed (exit $LASTEXITCODE): $($out -join ' ')"
        }
        return $out
    } finally {
        if (Test-Path $tmpCnf) { Remove-Item -Force $tmpCnf }
    }
}

if (-not (Test-Path $Mariadbd)) {
    throw "Portable MariaDB not found at $Mariadbd. Run .\scripts\setup-local-prereqs.ps1 first."
}

$envMap = Ensure-EnvFile
$dbPort = [int]($(if ($envMap['DB_PORT']) { $envMap['DB_PORT'] } else { 3306 }))
$dbName = $(if ($envMap['DB_NAME']) { $envMap['DB_NAME'] } else { 'qbox_dev' })
$dbUser = $(if ($envMap['DB_USER']) { $envMap['DB_USER'] } else { 'qbox_dev' })
$dbPass = $envMap['DB_PASS']
$rootPass = $envMap['DB_ROOT_PASS']

switch ($Action) {
    'init' {
        if (Test-Path (Join-Path $DataDir 'mysql')) {
            Write-Host "MariaDB data directory already initialized at $DataDir."
        } else {
            New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
            Write-Host "Initializing portable MariaDB data directory at $DataDir..."
            $initOut = & $MariaInstallDb --datadir="$DataDir" --password="$rootPass" --port=$dbPort 2>&1
            if ($LASTEXITCODE -ne 0) {
                throw "mariadb-install-db failed (exit $LASTEXITCODE): $($initOut -join [Environment]::NewLine)"
            }
            $dataSlash = $DataDir -replace '\\', '/'
            $baseSlash = $MariaDir -replace '\\', '/'
            $iniContent = @"
[mysqld]
basedir=$baseSlash
datadir=$dataSlash
bind-address=127.0.0.1
port=$dbPort
pid-file=$dataSlash/mariadb.pid
log-error=$dataSlash/mariadb.err
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
innodb_buffer_pool_size=512M
max_connections=100
skip-name-resolve=1
slow_query_log=1
long_query_time=0.2
"@
            [System.IO.File]::WriteAllText($MyIni, $iniContent, (New-Object System.Text.UTF8Encoding($false)))
            Write-Host "Wrote localhost-only MariaDB config at $MyIni."
        }

        if (-not (Test-DbListening -Port $dbPort)) {
            & $PSCommandPath -Action start
        }

        Write-Host "Ensuring database '$dbName' and least-privilege user '$dbUser'@'127.0.0.1' exist..."
        $sql = @"
CREATE DATABASE IF NOT EXISTS ``$dbName`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$dbUser'@'127.0.0.1' IDENTIFIED BY '$dbPass';
CREATE USER IF NOT EXISTS '$dbUser'@'localhost' IDENTIFIED BY '$dbPass';
GRANT ALL PRIVILEGES ON ``$dbName``.* TO '$dbUser'@'127.0.0.1';
GRANT ALL PRIVILEGES ON ``$dbName``.* TO '$dbUser'@'localhost';
FLUSH PRIVILEGES;
"@
        Invoke-SqlWithDefaults -User 'root' -Password $rootPass -Sql $sql -Port $dbPort | Out-Null
        Write-Host "OK: Database '$dbName' and user '$dbUser' configured."
    }

    'start' {
        if (-not (Test-Path (Join-Path $DataDir 'mysql'))) {
            throw "MariaDB not initialized yet. Run .\scripts\dev-db.ps1 -Action init"
        }
        if (Test-DbListening -Port $dbPort) {
            Write-Host "MariaDB is already listening on 127.0.0.1:$dbPort."
            return
        }
        Write-Host "Starting portable MariaDB on 127.0.0.1:$dbPort..."
        Start-Process -FilePath $Mariadbd -ArgumentList "--defaults-file=`"$MyIni`"" -WindowStyle Hidden
        $deadline = (Get-Date).AddSeconds(20)
        while ((Get-Date) -lt $deadline) {
            if (Test-DbListening -Port $dbPort) {
                Write-Host "OK: MariaDB listening on 127.0.0.1:$dbPort."
                return
            }
            Start-Sleep -Milliseconds 400
        }
        $tail = if (Test-Path $ErrLog) { (Get-Content $ErrLog -Tail 20) -join [Environment]::NewLine } else { '(no error log)' }
        throw "Timed out waiting for MariaDB on 127.0.0.1:$dbPort.`n$tail"
    }

    'stop' {
        if (-not (Test-DbListening -Port $dbPort)) {
            Write-Host "MariaDB is not running on 127.0.0.1:$dbPort."
            return
        }
        $tmpCnf = [System.IO.Path]::GetTempFileName()
        try {
            $cnfBody = "[client]`nhost=127.0.0.1`nport=$dbPort`nuser=root`npassword=$rootPass`n"
            [System.IO.File]::WriteAllText($tmpCnf, $cnfBody, (New-Object System.Text.UTF8Encoding($false)))
            & $MariaAdmin "--defaults-extra-file=$tmpCnf" '--protocol=tcp' shutdown
            if ($LASTEXITCODE -ne 0) { throw "mariadb-admin shutdown exited $LASTEXITCODE" }
        } finally {
            if (Test-Path $tmpCnf) { Remove-Item -Force $tmpCnf }
        }
        $deadline = (Get-Date).AddSeconds(15)
        while ((Get-Date) -lt $deadline) {
            if (-not (Test-DbListening -Port $dbPort)) {
                Write-Host "OK: MariaDB stopped cleanly."
                return
            }
            Start-Sleep -Milliseconds 300
        }
        throw "MariaDB still listening on 127.0.0.1:$dbPort after shutdown request."
    }

    'status' {
        $listening = Test-DbListening -Port $dbPort
        $pidVal = if (Test-Path $PidFile) { (Get-Content $PidFile -Raw).Trim() } else { 'none' }
        Write-Output "MariaDB 127.0.0.1:$dbPort listening=$listening pid=$pidVal dataDir=$DataDir"
    }

    'test' {
        if (-not (Test-DbListening -Port $dbPort)) {
            throw "MariaDB is not running on 127.0.0.1:$dbPort. Run -Action start first."
        }
        $res = Invoke-SqlWithDefaults -User $dbUser -Password $dbPass -Database $dbName -Port $dbPort -Sql "SELECT VERSION() AS mariadb_version, DATABASE() AS active_db, JSON_VALUE(JSON_OBJECT('qbox_compat', 'ok'), '$.qbox_compat') AS json_value_ok;"
        $res | ForEach-Object { Write-Output $_ }
    }
}
