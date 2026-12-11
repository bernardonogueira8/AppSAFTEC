<#
.SYNOPSIS
    Script unificado e seguro de build, empacotamento e publicacao de release do AppSAFTEC.
.EXAMPLE
    .\scripts\release.ps1
    .\scripts\release.ps1 -Version 1.2.0 -SkipPlaywright -SkipFletBuild
    .\scripts\release.ps1 -Version 1.2.0 -PublishOnly
#>
[CmdletBinding()]
param(
    [string]$Version,
    [switch]$SkipPlaywright,
    [switch]$SkipFletBuild,
    [switch]$SkipInstaller,
    [switch]$PublishOnly,
    [switch]$Publish
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

function Write-Utf8NoBom {
    param(
        [string]$RelativePath,
        [string]$Content
    )
    $fullPath = Join-Path $RepoRoot $RelativePath
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($fullPath, $Content, $utf8NoBom)
}

function Read-CurrentVersion {
    $content = Get-Content "version.py" -Raw
    if ($content -match 'APP_VERSION\s*=\s*"([^"]+)"') {
        return $Matches[1]
    }
    return "0.0.0"
}

Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "          SAFTEC - BUILD & RELEASE SEGURO" -ForegroundColor Cyan
Write-Host "======================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Verifica branch atual
$branch = (git rev-parse --abbrev-ref HEAD).Trim()
if ($branch -ne "main") {
    Write-Host "[AVISO] Voce esta na branch: $branch" -ForegroundColor Yellow
    $confirm = Read-Host "Deseja continuar mesmo assim? [s/n]"
    if ("$confirm".Trim().ToLower() -ne "s") {
        Write-Host "Operacao cancelada." -ForegroundColor Yellow
        exit 1
    }
}

# 2. Le e valida versao SemVer (x.y.z)
$currentVersion = Read-CurrentVersion
while ([string]::IsNullOrWhiteSpace($Version) -or ($Version -notmatch '^\d+\.\d+\.\d+$')) {
    if (-not [string]::IsNullOrWhiteSpace($Version)) {
        Write-Host "[ERRO] Formato '$Version' invalido. Use x.y.z (ex: 1.2.0)." -ForegroundColor Red
    }
    $Version = ("$(Read-Host ">>> Digite a versao (Atual: $currentVersion)")").Trim()
}

Write-Host "[OK] Versao $Version validada!" -ForegroundColor Green

if ($PublishOnly) {
    $SkipPlaywright = $true
    $SkipFletBuild = $true
    $SkipInstaller = $true
}

# 3. Sincroniza version.py, pyproject.toml e InnoSetup/installer.iss
if (-not $PublishOnly) {
    Write-Host "[1/6] Atualizando version.py, pyproject.toml e installer.iss..."
    Write-Utf8NoBom "version.py" ("APP_VERSION = `"$Version`"`n")

    $pyproject = Get-Content "pyproject.toml" -Raw -Encoding UTF8
    $pyproject = [regex]::Replace($pyproject, '(?m)^version\s*=\s*"[^"]+"', "version = `"$Version`"", 1)
    Write-Utf8NoBom "pyproject.toml" $pyproject

    $iss = Get-Content "InnoSetup\installer.iss" -Raw -Encoding UTF8
    $iss = [regex]::Replace($iss, '(?m)^AppVersion=.*', "AppVersion=$Version")
    $iss = [regex]::Replace($iss, '(?m)^OutputBaseFilename=.*', "OutputBaseFilename=SAFTEC_Setup_$Version")
    Write-Utf8NoBom "InnoSetup\installer.iss" $iss
}

# 4. Sincroniza dependencias e instala Firefox do Playwright (se habilitado)
if (-not $SkipPlaywright) {
    Write-Host "[2/6] Sincronizando dependencias do ambiente (uv sync)..."
    uv sync
    if ($LASTEXITCODE -ne 0) { throw "Falha no uv sync." }

    Write-Host "[3/6] Instalando Firefox do Playwright em ms-playwright..."
    if (Test-Path "ms-playwright") { Remove-Item -Recurse -Force "ms-playwright" }
    $env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $RepoRoot "ms-playwright"
    uv run python -m playwright install firefox
    if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar Firefox do Playwright." }
}

# 5. Build Flet Windows
if (-not $SkipFletBuild) {
    Write-Host "[4/6] Gerando build Flet para Windows..."
    if (Test-Path "build") { Remove-Item -Recurse -Force "build" }

    uv run python -c "import sys; sys.argv=['fleting', 'db', 'init']; from fleting.cli.cli import main; main()"
    if ($LASTEXITCODE -ne 0) { throw "Falha no fleting db init." }
    uv run python -c "import sys; sys.argv=['fleting', 'db', 'migrate']; from fleting.cli.cli import main; main()"
    if ($LASTEXITCODE -ne 0) { throw "Falha no fleting db migrate." }

    $venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    $needsAsciiStage = $RepoRoot -match '[^\x00-\x7F]'
    $stageDir = Join-Path $env:TEMP "SAFTEC_flet_build"

    try {
        uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt
        if ($LASTEXITCODE -ne 0) { throw "Falha no uv export." }

        if ($needsAsciiStage) {
            Write-Host "[INFO] Caminho do projeto contem acentos ($RepoRoot)." -ForegroundColor Yellow
            Write-Host "[INFO] Compilando em pasta temporaria ASCII ($stageDir) para evitar erro do Flutter/MSBuild..." -ForegroundColor Yellow

            if (Test-Path $stageDir) { Remove-Item -Recurse -Force $stageDir }
            New-Item -ItemType Directory -Force -Path $stageDir | Out-Null

            & robocopy $RepoRoot $stageDir /E /NFL /NDL /NJH /NJS /NC /NS `
                /XD ".git" ".venv" "build" "ms-playwright" "playwright_outlook_profile" "InnoSetup" "logs" "data" "tests" "__pycache__" ".idea" ".vscode" "bin" ".flet" ".pytest_cache" ".ruff_cache" `
                /XF "*.exe" "*.log" "*.pdf" | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "Falha ao preparar pasta temporaria de build (robocopy exit $LASTEXITCODE)." }

            Push-Location $stageDir
            try {
                & $venvPython -m flet.cli build windows --build-version $Version
                if ($LASTEXITCODE -ne 0) { throw "Falha no flet build windows." }
            } finally {
                Pop-Location
            }

            $stageOut = Join-Path $stageDir "build\windows"
            $destOut = Join-Path $RepoRoot "build\windows"
            New-Item -ItemType Directory -Force -Path $destOut | Out-Null
            & robocopy $stageOut $destOut /E /NFL /NDL /NJH /NJS /NC /NS | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "Falha ao copiar artefatos do build (robocopy exit $LASTEXITCODE)." }
        } else {
            & $venvPython -m flet.cli build windows --build-version $Version
            if ($LASTEXITCODE -ne 0) { throw "Falha no flet build windows." }
        }
    } finally {
        if (Test-Path "requirements.txt") { Remove-Item -Force "requirements.txt" }
        if ($needsAsciiStage -and (Test-Path $stageDir)) {
            Remove-Item -Recurse -Force $stageDir -ErrorAction SilentlyContinue
        }
    }
}

# 6. Gera version.json
Write-Host "[5/6] Gerando InnoSetup\Output\version.json..."
New-Item -ItemType Directory -Force -Path "InnoSetup\Output" | Out-Null
$versionMeta = @{
    version = $Version
    url     = "https://github.com/bernardonogueira8/AppSAFTEC/releases/download/v$Version/SAFTEC_Setup_$Version.exe"
} | ConvertTo-Json -Compress
Write-Utf8NoBom "InnoSetup\Output\version.json" ($versionMeta + "`n")

# 7. Compila instalador Inno Setup
$installerExe = "InnoSetup\Output\SAFTEC_Setup_$Version.exe"
if (-not $SkipInstaller) {
    $firefoxCheck = Get-ChildItem -Path "ms-playwright" -Filter "firefox.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $firefoxCheck) {
        throw "Firefox do Playwright nao encontrado em ms-playwright\. Execute 01_create-setup.bat sem -SkipPlaywright."
    }

    Write-Host "[6/6] Compilando instalador com Inno Setup 6..."
    $iscc = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $iscc)) {
        throw "ISCC.exe nao encontrado em '$iscc'. Instale o Inno Setup 6."
    }
    & $iscc "InnoSetup\installer.iss"
    if ($LASTEXITCODE -ne 0) { throw "Falha na compilacao do Inno Setup." }
}

Write-Host ""
Write-Host "======================================================" -ForegroundColor Green
Write-Host "  BUILD CONCLUIDO COM SUCESSO!" -ForegroundColor Green
Write-Host "  Versao   : $Version" -ForegroundColor Green
Write-Host "  Installer: $installerExe" -ForegroundColor Green
Write-Host "  JSON     : InnoSetup\Output\version.json" -ForegroundColor Green
Write-Host "======================================================" -ForegroundColor Green
Write-Host ""

$openDir = Read-Host "Abrir pasta de output? [s/n]"
if ("$openDir".Trim().ToLower() -eq "s") {
    Start-Process explorer.exe "InnoSetup\Output"
}

if (-not $Publish) {
    $ans = Read-Host "Publicar release v$Version no GitHub agora? [s/n]"
    $Publish = ("$ans".Trim().ToLower() -eq "s")
}

if ($Publish) {
    if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
        Write-Host "[AVISO] GitHub CLI (gh) nao encontrado. Instale em https://cli.github.com" -ForegroundColor Yellow
        exit 0
    }
    if (-not (Test-Path $installerExe)) {
        throw "Instalador '$installerExe' nao encontrado para publicacao."
    }

    git add version.py pyproject.toml InnoSetup/installer.iss
    $staged = git diff --cached --name-only
    if ($staged) {
        git commit -m "chore: bump version to $Version"
        if ($LASTEXITCODE -ne 0) { throw "Falha ao criar commit de versao." }
    }

    $tagName = "v$Version"
    $existingTag = git tag -l $tagName
    if ($existingTag) {
        Write-Host "[AVISO] Tag local $tagName ja existe." -ForegroundColor Yellow
        $overwriteTag = Read-Host "Deseja recriar a tag $tagName apontando para o HEAD atual? [s/n]"
        if ("$overwriteTag".Trim().ToLower() -ne "s") {
            Write-Host "Publicacao cancelada." -ForegroundColor Yellow
            exit 1
        }
        git tag -d $tagName
        git push origin ":refs/tags/$tagName" 2>$null
    }

    git tag -a $tagName -m "Release $Version"
    git push origin $branch
    if ($LASTEXITCODE -ne 0) { throw "Falha no git push da branch $branch (sem --force)." }

    git push origin $tagName
    if ($LASTEXITCODE -ne 0) { throw "Falha no git push da tag $tagName." }

    gh release create $tagName `
        $installerExe `
        "InnoSetup\Output\version.json" `
        --title $tagName `
        --notes "Release $Version - consulte CHANGELOG.md para detalhes."
    if ($LASTEXITCODE -ne 0) { throw "Falha ao publicar release no GitHub." }

    Write-Host "Release $tagName publicada no GitHub com sucesso!" -ForegroundColor Green
}
