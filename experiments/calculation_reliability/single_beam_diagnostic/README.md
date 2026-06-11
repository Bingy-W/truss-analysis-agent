# Single Beam Diagnostic

This folder isolates the Case 11 frame discrepancy with one-member beam tests.

Run order:

1. `python run_framework_single_beam.py`
2. `python write_single_beam_inp.py`
3. `abaqus job=<job_name> input=abaqus_inp/<job_name>.inp interactive`
4. `abaqus python extract_single_beam_odb.py`
5. `python summarize_single_beam.py`

The framework script compares a direct-stiffness Euler-Bernoulli beam against
closed-form cantilever results. The Abaqus script runs matching B21 beam models
for horizontal and vertical cantilevers, with two rectangular profile dimension
orders, then exports displacement, reaction, derived end-force, and raw SM/SF
field results.
