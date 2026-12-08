# Changelog

## v2.0.0 (2026-12-08)

- Make the self-contained `MSD2` `.dcr` container the default output.
- Preserve source mzML metadata alongside encoded spectra for mzML export.
- Keep legacy `MSD1` decoding available; `MZPK` archives require their original decoder.
- Document the format change and the scope of compatibility tests separately from v1.1.0 benchmarks.

## v1.1.0

- Add a repeatable encoding and decoding benchmark runner with run-level CSV output.
- Add mean and sample-standard-deviation summaries for repeated timing tests.
- Verify the decoded spectrum count on every benchmark repetition.
- Update citation metadata, documentation and data-availability notes.

## v1.0.0

- Initial public-ready MS-DCR core release.
- Provides mzML parsing, adaptive block routing, stacked and independent compression paths, Zstd wrapping, minimal mzML restoration, demo data and smoke tests.
