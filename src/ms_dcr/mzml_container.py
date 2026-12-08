"""MS-DCR archive with a self-contained mzML metadata template."""

import base64
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import struct
import tempfile
import zipfile
import zlib

from lxml import etree
import numpy as np

from .core import (
    FLOAT32_ACCESSION, FLOAT64_ACCESSION, MSDCRConfig, MSDCREngine,
    MS_LEVEL_ACCESSION, MZML_NS, NO_COMPRESSION_ACCESSION, Spectrum,
    ZLIB_ACCESSION, decode_binary_array,
)

MAGIC = b"MSD2"
Q = "{" + MZML_NS + "}"
MZ = "MS:1000514"
INTENSITY = "MS:1000515"
ENCODING = {FLOAT32_ACCESSION, FLOAT64_ACCESSION, ZLIB_ACCESSION, NO_COMPRESSION_ACCESSION}
FRAME = struct.Struct("<Q")
SPECTRUM_PATH = f"{Q}run/{Q}spectrumList/{Q}spectrum"


@contextmanager
def atomic_output(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        yield temp
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def parameters(node, groups):
    for child in node:
        if child.tag == Q + "cvParam":
            yield child
        elif child.tag == Q + "referenceableParamGroupRef":
            yield from groups[child.get("ref")]


def peak_arrays(node, groups):
    arrays = {}
    for array in node.findall(f"{Q}binaryDataArrayList/{Q}binaryDataArray"):
        params = list(parameters(array, groups))
        accessions = {p.get("accession") for p in params}
        kinds = accessions & {MZ, INTENSITY}
        if not kinds:
            continue
        kind = next(iter(kinds))
        if len(kinds) != 1 or kind in arrays:
            raise ValueError(f"Ambiguous peak arrays in {node.get('id')}")
        arrays[kind] = (array, params, accessions)
    if set(arrays) != {MZ, INTENSITY}:
        raise ValueError(f"Missing m/z or intensity array in {node.get('id')}")
    return arrays


def strip_peaks(node, groups):
    values = {}
    for kind, (array, params, accessions) in peak_arrays(node, groups).items():
        if (len(accessions & {FLOAT32_ACCESSION, FLOAT64_ACCESSION}) != 1
                or len(accessions & {ZLIB_ACCESSION, NO_COMPRESSION_ACCESSION}) != 1
                or any("compression" in p.get("name", "").lower()
                       and p.get("accession") not in ENCODING for p in params)):
            raise ValueError(f"Unsupported binary encoding in {node.get('id')}")
        binary = array.find(Q + "binary")
        if binary is None:
            raise ValueError(f"Missing binary payload in {node.get('id')}")
        # Resolve referenced CV terms for the codec and retain their units.
        flat = etree.Element(Q + "binaryDataArray")
        flat.extend(deepcopy(p) for p in params)
        flat.append(deepcopy(binary))
        values[kind] = decode_binary_array(flat)
        kept = [deepcopy(p) for p in params if p.get("accession") not in ENCODING]
        for child in list(array):
            if child.tag in {Q + "cvParam", Q + "referenceableParamGroupRef"}:
                array.remove(child)
        for idx, p in enumerate(kept):
            array.insert(idx, p)
        for idx, (accession, name) in enumerate(
            ((FLOAT64_ACCESSION, "64-bit float"), (ZLIB_ACCESSION, "zlib compression")),
            start=len(kept),
        ):
            array.insert(idx, etree.Element(Q + "cvParam", cvRef="MS", accession=accession, name=name, value=""))
        binary.text = None
        array.set("encodedLength", "0")
    mz, intensity = values[MZ], values[INTENSITY]
    if mz.size != intensity.size or mz.size != int(node.get("defaultArrayLength")):
        raise ValueError(f"Peak counts do not match in {node.get('id')}")
    if not np.isfinite(mz).all() or not np.isfinite(intensity).all():
        raise ValueError(f"Non-finite peaks in {node.get('id')}")
    if np.any(mz < 0) or (mz.size > 1 and np.any(mz[1:] < mz[:-1])):
        raise ValueError(f"Expected sorted, nonnegative m/z values in {node.get('id')}")
    level = next(p.get("value") for p in parameters(node, groups) if p.get("accession") == MS_LEVEL_ACCESSION)
    return Spectrum(node.attrib["id"], int(node.attrib["index"]), int(level), 0.0, mz, intensity)


def restore_peaks(node, groups, spectrum):
    if (node.get("id"), int(node.get("index"))) != (spectrum.spectrum_id, spectrum.index):
        raise ValueError("Decoded scan does not match its mzML metadata")
    if len(spectrum.mz) != int(node.get("defaultArrayLength")) or len(spectrum.intensity) != len(spectrum.mz):
        raise ValueError("Decoded peak count does not match its mzML metadata")
    for kind, (array, _, _) in peak_arrays(node, groups).items():
        values = spectrum.mz if kind == MZ else spectrum.intensity
        encoded = base64.b64encode(zlib.compress(np.asarray(values, dtype="<f8").tobytes()))
        array.find(Q + "binary").text = encoded.decode("ascii")
        array.set("encodedLength", str(len(encoded)))


def exact_read(handle, size):
    result = handle.read(size)
    if len(result) != size:
        raise ValueError("Truncated MS-DCR block")
    return result


def unindexed_root(root):
    if root.tag == Q + "indexedmzML":
        root = root.find(Q + "mzML")
    if root is None or root.tag != Q + "mzML":
        raise ValueError("Expected an mzML document")
    return root


def write_mzml_part(writer, node, restore):
    if node.tag in {Q + "mzML", Q + "run", Q + "spectrumList"}:
        with writer.element(node.tag, attrib=dict(node.attrib), nsmap=node.nsmap):
            for child in node:
                write_mzml_part(writer, child, restore)
    else:
        if node.tag == Q + "spectrum":
            restore(node)
        writer.write(node, with_tail=False)
        if node.tag == Q + "spectrum":
            node.clear()


class MetadataEngine(MSDCREngine):
    """Reuse adaptive routing and encode the mzML metadata alongside the peaks."""

    def compress(self, input_path, output_path, limit=None):
        if limit is not None:
            raise ValueError("--limit is unavailable when preserving full mzML metadata")
        source, output = Path(input_path), Path(output_path)
        if source.resolve() == output.resolve():
            raise ValueError("Input and output must be different files")
        if output.suffix.lower() != ".dcr":
            raise ValueError("Use the .dcr extension for new MS-DCR archives")
        if not 0 <= self.config.decimal_places <= 9 or self.config.block_size < 1:
            raise ValueError("Expected decimal places in 0..9 and a positive block size")
        groups, block = {}, []
        count = blocks = reference = peak_count = 0
        with atomic_output(output) as temp, temp.open("wb") as raw:
            raw.write(MAGIC)
            with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                info = zipfile.ZipInfo("blocks")
                with archive.open(info, "w", force_zip64=True) as payloads:
                    def flush():
                        nonlocal blocks, reference, peak_count
                        payload, reference = self._encode_block(block, blocks, reference)
                        data = self.cctx.compress(json.dumps(payload, separators=(",", ":")).encode())
                        payloads.write(FRAME.pack(len(data)))
                        payloads.write(data)
                        blocks += 1
                        block.clear()
                        peak_count = 0

                    parser = etree.iterparse(str(source), events=("end",), huge_tree=True,
                                             resolve_entities=False, no_network=True)
                    for _, node in parser:
                        if node.tag == Q + "referenceableParamGroup":
                            groups[node.attrib["id"]] = list(node)
                        elif node.tag == Q + "spectrum":
                            spectrum = strip_peaks(node, groups)
                            if spectrum.mz.size and spectrum.mz[-1] > (2**62 - 1) / 10**self.config.decimal_places:
                                raise ValueError("m/z value exceeds the codec integer range")
                            if block and (len(block) >= self.config.block_size
                                          or peak_count + spectrum.mz.size > 500_000):
                                flush()
                            block.append(spectrum)
                            peak_count += spectrum.mz.size
                            count += 1
                    if block:
                        flush()
                root = unindexed_root(parser.root)
                spectra = root.find(f"{Q}run/{Q}spectrumList")
                if not count or spectra is None or int(spectra.get("count")) != count:
                    raise ValueError("Unexpected mzML spectrum count")
                summary = {"format": "MS-DCR", "container_version": 2, "source_file": source.name,
                           "config": self.config.as_dict(), "spectra_count": count, "blocks_count": blocks}
                archive.writestr("metadata.json", json.dumps(summary))
                with archive.open("template.mzML", "w", force_zip64=True) as template:
                    etree.ElementTree(root).write(template, encoding="utf-8", xml_declaration=True)
        return {**summary, "input_bytes": source.stat().st_size, "output_bytes": output.stat().st_size,
                "compression_ratio": output.stat().st_size / source.stat().st_size}

    def inspect(self, input_path):
        with zipfile.ZipFile(input_path) as archive:
            return json.loads(archive.read("metadata.json"))

    def decompress(self, input_path, output_path):
        source, output = Path(input_path), Path(output_path)
        if source.resolve() == output.resolve():
            raise ValueError("Input and output must be different files")

        def decoded(payloads, count):
            for _ in range(count):
                length, = FRAME.unpack(exact_read(payloads, FRAME.size))
                data = json.loads(self.dctx.decompress(exact_read(payloads, length)))
                yield from self._decode_block(data)
            if payloads.read(1):
                raise ValueError("Unexpected trailing MS-DCR block data")

        try:
            with zipfile.ZipFile(source) as archive, archive.open("template.mzML") as template:
                info = json.loads(archive.read("metadata.json"))
                if info["container_version"] != 2:
                    raise ValueError("Unsupported MS-DCR container version")
                self.config = MSDCRConfig(**info["config"])
                root = unindexed_root(etree.parse(template, etree.XMLParser(
                    resolve_entities=False, no_network=True, huge_tree=True)).getroot())
                groups = {node.attrib["id"]: list(node) for node in root.iter(Q + "referenceableParamGroup")}
                observed = 0
                with archive.open("blocks") as payloads, atomic_output(output) as temp:
                    spectra = decoded(payloads, info["blocks_count"])

                    def restore(node):
                        nonlocal observed
                        spectrum = next(spectra, None)
                        if spectrum is None:
                            raise ValueError("MS-DCR archive is missing spectra")
                        restore_peaks(node, groups, spectrum)
                        observed += 1

                    with etree.xmlfile(str(temp), encoding="utf-8") as writer:
                        writer.write_declaration()
                        write_mzml_part(writer, root, restore)
                    if next(spectra, None) is not None or observed != info["spectra_count"]:
                        raise ValueError("Unexpected decoded spectrum count")
        except zipfile.BadZipFile as exc:
            raise ValueError(f"Invalid or truncated MS-DCR archive: {exc}") from exc
        return {"source_file": info["source_file"], "spectra_count": observed, "output_file": str(output)}
