# GitHub Release Checklist

Use this checklist when preparing the next MS-DCR release.

## Repository

- Use the public repository at `https://github.com/Dada4396/MS-DCR`.
- Push the reviewed `main` branch after all tests pass.
- Confirm that the README quick-start commands work on a fresh clone.
- Confirm that the v2.0.0 `.dcr` CLI quick start and `python tests/test_metadata_roundtrip.py` pass in a fresh environment.
- Run the legacy smoke and benchmark tests separately; they exercise `MSD1`.

## Release

- Tag the reviewed metadata-preserving release as `v2.0.0`; keep `v1.0.0` and `v1.1.0` intact.
- Attach a ZIP or source archive only if GitHub does not generate one automatically.
- Confirm that `CITATION.cff` renders correctly in GitHub's citation widget.
- Keep the GitHub repository linked to Zenodo and archive the new release.
- Add the new version-specific DOI and release date to `CITATION.cff` only after Zenodo creates them.
- Keep the v1.1.0 benchmark citation distinct from the new v2.0.0 code citation.

## Manuscript wording

Historical benchmark availability sentence (v1.1.0):

> Source code, documentation, benchmark utilities and demo mzML files for MS-DCR are available at `https://github.com/Dada4396/MS-DCR`. The archived v1.1.0 release is available at `https://doi.org/10.5281/zenodo.21608786`.

Revise this sentence after v2.0.0 is public; do not assign the v1.1.0 DOI to the new release.

## Before the next release

- Confirm the creator and contributor metadata in `CITATION.cff` and Zenodo.
- Confirm that demo data can be publicly redistributed.
- Confirm that MIT licensing is acceptable to all authors and your institution.
