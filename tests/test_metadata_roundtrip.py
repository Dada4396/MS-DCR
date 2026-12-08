import base64
from pathlib import Path
import tempfile
import unittest
import zlib

from lxml import etree
import numpy as np

from ms_dcr.core import MSDCRConfig, NS, decode_binary_array
from ms_dcr.mzml_container import MetadataEngine


def binary(values, dtype):
    return base64.b64encode(zlib.compress(np.array(values, dtype=dtype).tobytes())).decode()


def fixture():
    spectra = []
    for i, level in enumerate((1, 2, 2)):
        precursors = ""
        if level == 2:
            precursors = (
                '<precursorList count="1"><precursor spectrumRef="scan=1">'
                '<isolationWindow><cvParam accession="MS:1000827" value="410.2"/></isolationWindow>'
                '<selectedIonList count="1"><selectedIon><cvParam accession="MS:1000744" value="410.2"/>'
                '<cvParam accession="MS:1000041" value="2"/></selectedIon></selectedIonList>'
                '<activation><cvParam accession="MS:1000045" value="30"/></activation>'
                '</precursor></precursorList>'
            )
        mz = binary([100.12345678, 101.2], "<f8")
        intensity = binary([0, 0.00000001], "<f4")
        spectra.append(
            f'<spectrum id="scan={i+1}" index="{i}" defaultArrayLength="2">'
            f'<cvParam accession="MS:1000511" value="{level}"/>'
            f'<cvParam accession="MS:100012{8 if level == 1 else 7}" value=""/>'
            '<scanList count="1"><scan><cvParam accession="MS:1000016" value="13" unitAccession="UO:0000010"/></scan></scanList>'
            f'{precursors}<binaryDataArrayList count="2">'
            f'<binaryDataArray encodedLength="{len(mz)}"><referenceableParamGroupRef ref="mz"/>'
            f'<binary>{mz}</binary></binaryDataArray>'
            f'<binaryDataArray encodedLength="{len(intensity)}"><cvParam accession="MS:1000515"/>'
            '<cvParam accession="MS:1000521"/><cvParam accession="MS:1000574"/>'
            f'<binary>{intensity}</binary></binaryDataArray></binaryDataArrayList></spectrum>'
        )
    return (
        '<indexedmzML xmlns="http://psi.hupo.org/ms/mzml"><mzML version="1.1.0">'
        '<referenceableParamGroupList count="1"><referenceableParamGroup id="mz">'
        '<cvParam accession="MS:1000514"/><cvParam accession="MS:1000523"/><cvParam accession="MS:1000574"/>'
        '</referenceableParamGroup></referenceableParamGroupList>'
        '<run id="test"><spectrumList count="3">' + "".join(spectra)
        + '</spectrumList></run></mzML><indexListOffset>1</indexListOffset></indexedmzML>'
    )


class MetadataRoundTripTest(unittest.TestCase):
    def test_round_trip_and_truncated_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, container, exported = [Path(tmp) / name for name in ("in.mzML", "out.dcr", "out.mzML")]
            source.write_text(fixture(), encoding="utf-8")
            engine = MetadataEngine(MSDCRConfig(block_size=2, t_min=2, acquisition_mode="dda"))
            summary = engine.compress(source, container)
            self.assertEqual(summary["spectra_count"], 3)
            self.assertEqual(container.read_bytes()[:4], b"MSD2")
            engine.decompress(container, exported)
            tree = etree.parse(str(exported))
            self.assertEqual(etree.QName(tree.getroot()).localname, "mzML")
            scans = tree.xpath("//ms:spectrum", namespaces=NS)
            self.assertEqual([scan.get("id") for scan in scans], ["scan=1", "scan=2", "scan=3"])
            self.assertEqual(tree.xpath("//ms:precursor/@spectrumRef", namespaces=NS), ["scan=1", "scan=1"])
            for accession, value in (("1000827", "410.2"), ("1000744", "410.2"), ("1000041", "2"), ("1000045", "30")):
                self.assertEqual(tree.xpath(f'//ms:precursor//ms:cvParam[@accession="MS:{accession}"]/@value', namespaces=NS), [value, value])
            self.assertEqual(tree.xpath('//ms:scan/ms:cvParam/@unitAccession', namespaces=NS), ["UO:0000010"] * 3)
            for scan in scans:
                mz, intensity = scan.xpath(".//ms:binaryDataArray", namespaces=NS)
                np.testing.assert_array_equal(decode_binary_array(mz), [100.123457, 101.2])
                np.testing.assert_array_equal(decode_binary_array(intensity), np.array([0, 1e-8], dtype="<f4"))
            container.write_bytes(container.read_bytes()[:-4])
            incomplete = Path(tmp) / "incomplete.mzML"
            with self.assertRaises(ValueError):
                engine.decompress(container, incomplete)
            self.assertFalse(incomplete.exists())


if __name__ == "__main__":
    unittest.main()
