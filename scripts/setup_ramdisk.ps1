# ============================================================
# setup_ramdisk.ps1 — RAMDISK pour extracteur EDF Flamanville
# ============================================================
# Prérequis : ImDisk Toolkit (gratuit)
#   https://sourceforge.net/projects/imdisk-toolkit/
#
# Usage :
#   # Créer RAMDISK de 4GB sur R:\ et copier les PDFs
#   .\setup_ramdisk.ps1 -SizeGB 4 -CopyPDFs
#
#   # Supprimer le RAMDISK
#   .\setup_ramdisk.ps1 -Cleanup
#
# Gain estimé : +40 à +60% vitesse I/O sur 37 834 PDFs
# (lecture RAM ~10 GB/s vs disque ~100 MB/s)
# ============================================================

param(
    [int]    $SizeGB      = 4,
    [string] $DriveLetter = "R",
    [string] $RootPDF     = "C:\Users\emmsa\Documents\To_do\PDF_complet",
    [string] $ExtractDir  = "C:\Users\emmsa\Documents\To_do\extracteur_libelles",
    [switch] $CopyPDFs,
    [switch] $Cleanup
)

$ErrorActionPreference = "Stop"
$Drive = "${DriveLetter}:"

function Find-ImDisk {
    $paths = @(
        "C:\Program Files\ImDisk\imdisk.exe",
        "C:\Program Files (x86)\ImDisk\imdisk.exe"
    )
    foreach ($p in $paths) {
        if (Test-Path $p) { return $p }
    }
    $found = Get-Command "imdisk.exe" -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    Write-Error @"
ImDisk non trouvé.
Télécharger : https://sourceforge.net/projects/imdisk-toolkit/
Installer en tant qu'administrateur puis relancer.
"@
}

function New-RamDisk {
    if (Test-Path $Drive) {
        Write-Host "✅ RAMDISK $Drive déjà monté" -ForegroundColor Green
        return
    }
    $mb     = $SizeGB * 1024
    $imdisk = Find-ImDisk
    Write-Host "⚙️  Création RAMDISK $Drive (${SizeGB}GB)..." -ForegroundColor Cyan
    & $imdisk -a -s "${mb}M" -m $Drive -p "/fs:NTFS /q /y"
    if ($LASTEXITCODE -ne 0) { throw "Erreur imdisk (code $LASTEXITCODE)" }
    $waited = 0
    while (-not (Test-Path $Drive) -and $waited -lt 20) {
        Start-Sleep -Milliseconds 500; $waited++
    }
    if (-not (Test-Path $Drive)) { throw "RAMDISK créé mais non accessible" }
    Write-Host "✅ RAMDISK $Drive prêt (${SizeGB}GB)" -ForegroundColor Green
}

function Copy-PDFs {
    $dest = Join-Path $Drive "PDFs"
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
    Write-Host "📋 Copie des PDFs vers $dest..." -ForegroundColor Cyan
    $n   = (Get-ChildItem $RootPDF -Recurse -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
    $sw  = [System.Diagnostics.Stopwatch]::StartNew()
    robocopy $RootPDF $dest "*.pdf" /E /MT:8 /NP /NFL /NDL /NC /NS | Out-Null
    $sw.Stop()
    $copied = (Get-ChildItem $dest -Recurse -Filter "*.pdf").Count
    Write-Host "✅ $copied/$n PDFs copiés en $([math]::Round($sw.Elapsed.TotalSeconds,1))s" -ForegroundColor Green
    return $dest
}

function Remove-RamDisk {
    if (-not (Test-Path $Drive)) {
        Write-Host "RAMDISK $Drive non monté." -ForegroundColor Yellow; return
    }
    $imdisk = Find-ImDisk
    Write-Host "🗑️  Suppression RAMDISK $Drive..." -ForegroundColor Yellow
    & $imdisk -d -m $Drive
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ RAMDISK supprimé" -ForegroundColor Green
    } else {
        Write-Warning "Erreur suppression (code $LASTEXITCODE)"
    }
}

function Show-Stats {
    $disk = Get-PSDrive -Name $DriveLetter -ErrorAction SilentlyContinue
    if ($disk) {
        $used = [math]::Round($disk.Used / 1GB, 2)
        $free = [math]::Round($disk.Free / 1GB, 2)
        Write-Host ""
        Write-Host "📊 RAMDISK ${Drive} : Utilisé=${used}GB  Libre=${free}GB" -ForegroundColor Cyan
    }
}

# ── MAIN ──────────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "╔══════════════════════════════════════════════════╗" -ForegroundColor Blue
Write-Host "║  RAMDISK — Extracteur EDF Flamanville 3         ║" -ForegroundColor Blue
Write-Host "╚══════════════════════════════════════════════════╝" -ForegroundColor Blue
Write-Host ""

if ($Cleanup) { Remove-RamDisk; exit 0 }

New-RamDisk

# Créer les dossiers de travail
@("PDFs","tmp","outputs") | ForEach-Object {
    New-Item -ItemType Directory -Path (Join-Path $Drive $_) -Force | Out-Null
}

if ($CopyPDFs -and (Test-Path $RootPDF)) {
    Copy-PDFs | Out-Null
} elseif ($CopyPDFs) {
    Write-Warning "Dossier source non trouvé : $RootPDF"
}

Show-Stats

Write-Host ""
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Blue
Write-Host "  Lancer l'extraction sur le RAMDISK :" -ForegroundColor Green
Write-Host ""
Write-Host "  cd $ExtractDir"
Write-Host "  Remove-Item run_state.json -ErrorAction SilentlyContinue"
Write-Host "  python main.py --pdf-root `"${Drive}\PDFs`""
Write-Host ""
Write-Host "  Supprimer le RAMDISK après usage :"
Write-Host "  .\setup_ramdisk.ps1 -Cleanup"
Write-Host "══════════════════════════════════════════════════" -ForegroundColor Blue
