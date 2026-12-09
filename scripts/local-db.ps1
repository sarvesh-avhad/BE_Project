# Start a dedicated PostgreSQL cluster bound to loopback using native PostgreSQL tools.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$local = Join-Path $root '.local'
$cluster = Join-Path $local 'pgdata'
$settings = Join-Path $local 'db.env'
New-Item -ItemType Directory -Force $local | Out-Null
if (!(Test-Path $settings)) {
    $secret = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
    Set-Content -LiteralPath $settings -Value "DATABASE_URL=postgresql+psycopg://classmind:${secret}@127.0.0.1:55438/classmind" -Encoding ascii
}
$config = Get-Content -Raw -LiteralPath $settings | ConvertFrom-StringData
$env:PGPASSWORD = ([uri]($config.DATABASE_URL.Replace('postgresql+psycopg:', 'postgresql:'))).UserInfo.Split(':')[1]
try {
    if (!(Test-Path (Join-Path $cluster 'PG_VERSION'))) {
        $passfile = Join-Path $local 'init.password'
        try {
            Set-Content $passfile $env:PGPASSWORD -Encoding ascii
            & initdb -D $cluster -U classmind -A scram-sha-256 --encoding=UTF8 --locale=C "--pwfile=$passfile"
            if ($LASTEXITCODE) { throw 'PostgreSQL initialization failed' }
        } finally { Remove-Item -LiteralPath $passfile -ErrorAction SilentlyContinue }
    }
    & pg_ctl status -D $cluster | Out-Null
    if ($LASTEXITCODE) {
        & pg_ctl start -D $cluster -l (Join-Path $local 'postgres.log') -o '-h 127.0.0.1 -p 55438' -w
        if ($LASTEXITCODE) { throw 'PostgreSQL startup failed' }
    }
    $exists = & psql -X -h 127.0.0.1 -p 55438 -U classmind -d postgres -Atc "select 1 from pg_database where datname='classmind'"
    if ($LASTEXITCODE) { throw 'Could not query local PostgreSQL' }
    if ($exists -ne '1') {
        & createdb -h 127.0.0.1 -p 55438 -U classmind classmind
        if ($LASTEXITCODE) { throw 'Database creation failed' }
    }
} finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
