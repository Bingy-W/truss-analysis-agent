# Complete Model Calculation Reliability Validation

This directory is the second-layer validation package for the two completed complex models obtained from the first-layer input-recognition run.

## Purpose

The validation does not rely on Abaqus screenshots alone. It combines four evidence types:

- model consistency between the completed JSON and the standard case definition;
- finite element equation self-consistency;
- whole-structure equilibrium residuals;
- independent numerical comparison with Abaqus exports.

## Data Source

The completed models are extracted from:

`E:/agent/experiments/input_recognition/interactive_missing_info/run_packages/run_20260519_130045/logs/complete_and_missing_full_detection_20260519_130045.json`

The standard answers are used only for model consistency acceptance. The calculation input is the completed `parsed_problem` generated after clarification.

## Run

Run the framework-side checks without Abaqus:

```powershell
cd E:\agent\experiments\calculation_reliability\complete_model_validation
python scripts\run_all.py --skip-abaqus
```

Run Abaqus and export numerical results:

```powershell
cd E:\agent\experiments\calculation_reliability\complete_model_validation
powershell -ExecutionPolicy Bypass -File abaqus_scripts\run_abaqus_all.ps1
python scripts\compare_with_abaqus.py
```

The default Abaqus command in `run_abaqus_all.ps1` is `F:\abaqus2026\abaqus.bat`.

## Outputs

Each case directory contains:

- `completed_model.json`
- `model_consistency.json`
- `framework_results.json`
- `equation_checks.json`
- `equilibrium_checks.json`
- `abaqus_results.json`
- `comparison_metrics.json`
- `comparison_metrics.csv`

Top-level summary files are written after each run.
