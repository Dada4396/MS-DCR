# Test Report

## Historical v1.1.0 tests (2026-07-26)

The repository was tested locally with the dependencies listed in `requirements.txt`.

Commands run:

```bash
python tests/smoke_test.py
python tests/benchmark_smoke_test.py
python examples/run_demo.py
python ms_dcr.py --help
```

Expected smoke-test output:

```text
MS-DCR smoke tests passed
```

The smoke test compresses and decompresses both demo mzML files and checks that the spectrum count is preserved.

The benchmark smoke test performs two timed encode/decode repetitions, checks
the decoded spectrum count and validates the run-level and summary CSV files.
The manuscript benchmark command uses `--repeats 10`.

Generated `.msdcr` and restored `.mzML` files are ignored by Git and should not be committed unless they are intentionally added as release artifacts.

## v2.0.0 pre-release checks (2026-12-08)

- The `MSD2` metadata round-trip unit test passed on macOS and in a Linux
  Python 3.11 container.
- The v2.0.0 CLI compressed and decoded the bundled 32-spectrum DDA mzML in
  both environments; the exported mzML parsed and contained 32 spectra.
- A clean Linux Python 3.11 container installed the local package and ran the
  `ms-dcr` console command against the bundled DIA demo, producing an `MSD2`
  archive and a parsed 32-spectrum mzML export.
- The File 17 centroid mzML was encoded and decoded on macOS. Source and export
  matched across 118,934 spectra and 107,531 precursor entries; reconstructed
  peak arrays matched the declared 6dp precision.
- Generated `.dcr` files are ignored by Git; no benchmark files are part of
  these checks.
- These checks do not validate full-size data, HPC execution or downstream
  identification and quantification software.
