# MS-DCR

**MS-DCR v2.0.0** is a reference implementation of adaptive
compression routing for heterogeneous mass spectrometry (MS) data. It uses the
v1.1.0 routing codec and makes a self-contained, metadata-preserving `.dcr`
archive (`MSD2`) the default. The archived v1.1.0 implementation and its
reported benchmarks remain separate from this version.

MS-DCR evaluates each mzML data block and routes it to one of two compression paths:

- **Path A, stacked compression** for blocks that pass the minimum-count and Jaccard-similarity gates.
- **Path B, independent compression** for small, heterogeneous or low-similarity blocks.

The repository provides mzML parsing, adaptive block routing, Zstandard
compression, mzML export, demo data and tests.

## Repository contents

```text
MS-DCR/
  ms_dcr.py                     # source-checkout CLI entry point
  src/ms_dcr/                   # installable Python package
  demo_data/                    # small DDA/DIA mzML demo subsets
  examples/run_demo.py          # legacy MSD1 demo
  scripts/extract_mzml_demo.py  # helper for making small demo mzML files
  scripts/benchmark_ms_dcr.py   # legacy MSD1 benchmark runner
  tests/test_metadata_roundtrip.py  # MSD2 metadata round-trip test
  tests/smoke_test.py           # legacy MSD1 smoke test
  docs/                         # data, provenance and reproducibility notes
  CITATION.cff                  # citation metadata
```

## Installation

Python 3.8 or later is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

You can also run the CLI from a source checkout after installing the dependencies:

```bash
python ms_dcr.py --help
```

## Quick start

Compress the demo DIA file to the new `.dcr` container:

```bash
ms-dcr compress \
  -i demo_data/demo_dia_32spectra.mzML \
  -o demo_data/demo_dia_32spectra.dcr \
  --decimal-places 6 \
  --acquisition-mode dia
```

Inspect the MS-DCR metadata:

```bash
ms-dcr inspect \
  -i demo_data/demo_dia_32spectra.dcr
```

Export reconstructed peak arrays and retained metadata to mzML:

```bash
ms-dcr decompress \
  -i demo_data/demo_dia_32spectra.dcr \
  -o demo_data/demo_dia_32spectra.restored.mzML
```

Run the MSD2 metadata round-trip test:

```bash
python tests/test_metadata_roundtrip.py
```

The `.dcr` archive contains the metadata needed for export, so the source mzML
is not needed for decoding. Where present in the input, the export retains scan
IDs and order, retention-time units, spectrum types, precursor lists, selected
ions, isolation windows and activation parameters. Auxiliary arrays and
chromatograms are retained in the metadata template. The exported file is a
new, unindexed mzML with reconstructed peak arrays; it is not a byte-for-byte
copy of the source mzML or RAW file. The `--decimal-places` setting may round
m/z values. Test the exported mzML in the intended downstream application.

The new writer accepts sorted, finite spectra with standard 32/64-bit float
peak arrays using zlib or no compression. This release does not provide a
ProteoWizard reader or direct `.dcr` integration with downstream tools; first
use `ms-dcr decompress` to export mzML. The CLI has been smoke-tested on macOS
and in a Linux Python 3.11 container. A File 17 mzML was also checked end to
end on macOS for scan metadata and 6dp peak-array agreement. These checks do
not establish HPC or downstream-software compatibility.

## Legacy format and benchmarks

Legacy `MSD1` archives remain readable, but their export is minimal mzML
without the original scan metadata. To write one for comparison, use
`--legacy-minimal` and a `.msdcr` output name. The historical `MZPK` container
from `DCR_compressor.py` requires its original decoder; it cannot be read by
this CLI. To obtain a self-contained `MSD2` archive, re-encode the source mzML.

The following scripts still exercise the v1.1.0 `MSD1` reference workflow,
not the default v2.0.0 archive:

```bash
python examples/run_demo.py
python tests/smoke_test.py
```

Run a 10-repeat legacy benchmark and export run-level and summary CSV files:

```bash
python scripts/benchmark_ms_dcr.py \
  demo_data/demo_dda_32spectra.mzML \
  demo_data/demo_dia_32spectra.mzML \
  --repeats 10 \
  --output-dir benchmark_results
```

The benchmark checks decoded spectrum counts; throughput is in decimal MB/s.
Its results must not be described as v2.0.0 `MSD2` performance without a new
benchmark using the new container.

## Core algorithmic scope

The codec implements:

1. mzML spectrum parsing;
2. block-level routing using `T_min` and Jaccard similarity;
3. adaptive stacked encoding with tag arrays;
4. independent safe-path encoding;
5. Zstd compression of block payloads;
6. metadata-preserving mzML export for `MSD2` archives.

Downstream identification and quantification were performed with established
proteomics applications and are described in the associated manuscript.

## Demo data

The included demo files are small mzML subsets extracted from original DDA and DIA data:

- `demo_data/demo_dia_32spectra.mzML`
- `demo_data/demo_dda_32spectra.mzML`

They are included only to make the core release runnable without multi-GB data downloads.

## Citation

The archived v1.1.0 release is available at
<https://doi.org/10.5281/zenodo.21608786>. It does not archive v2.0.0.
A version-specific DOI for v2.0.0 will be added after the new release is
deposited. Cite the version actually used for a given experiment.

## License

This repository is released under the MIT License.
