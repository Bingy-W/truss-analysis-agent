param(
    [string]$AbaqusCmd = "F:\abaqus2026\abaqus.bat"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Work = Join-Path $Root "abaqus_work"
$Scripts = Join-Path $Root "abaqus_scripts"

New-Item -ItemType Directory -Force -Path $Work | Out-Null
Push-Location $Work
try {
    python (Join-Path $Scripts "export_inp_from_completed_models.py")

    Remove-Item -Force -ErrorAction SilentlyContinue Truss_10span_4level_Analysis.com, Truss_10span_4level_Analysis.dat, Truss_10span_4level_Analysis.msg, Truss_10span_4level_Analysis.odb, Truss_10span_4level_Analysis.odb_f, Truss_10span_4level_Analysis.prt, Truss_10span_4level_Analysis.sta, Truss_10span_4level_Analysis.lck
    & $AbaqusCmd job=Truss_10span_4level_Analysis input=Truss_10span_4level_Analysis.inp interactive

    Remove-Item -Force -ErrorAction SilentlyContinue Frame_8story_4bay_Analysis.com, Frame_8story_4bay_Analysis.dat, Frame_8story_4bay_Analysis.msg, Frame_8story_4bay_Analysis.odb, Frame_8story_4bay_Analysis.prt, Frame_8story_4bay_Analysis.sta, Frame_8story_4bay_Analysis.lck
    & $AbaqusCmd job=Frame_8story_4bay_Analysis input=Frame_8story_4bay_Analysis.inp interactive

    & $AbaqusCmd python (Join-Path $Scripts "extract_abaqus_results.py")
}
finally {
    Pop-Location
}
