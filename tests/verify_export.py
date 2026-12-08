"""Compare source and exported mzML scan metadata and numeric arrays."""

from itertools import zip_longest
from pathlib import Path
import sys

from lxml import etree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ms_dcr.mzml_container import Q, strip_peaks


def iter_spectra(path):
    groups = {}
    for _, node in etree.iterparse(
        path, events=("end",), tag=(Q + "referenceableParamGroup", Q + "spectrum"),
        huge_tree=True, resolve_entities=False, no_network=True,
    ):
        if node.tag == Q + "referenceableParamGroup":
            groups[node.attrib["id"]] = list(node)
            continue
        yield node, strip_peaks(node, groups)
        node.clear()
        parent = node.getparent()
        while node.getprevious() is not None:
            del parent[0]


def signature(node):
    return (node.tag, dict(node.attrib), (node.text or "").strip(),
            tuple(signature(child) for child in node if child.tag != Q + "binaryDataArrayList"))


def verify(original, exported, decimals):
    count = precursor_count = 0
    scale = 10**decimals
    for left, right in zip_longest(iter_spectra(original), iter_spectra(exported)):
        if left is None or right is None:
            raise ValueError("Different spectrum counts")
        before, a = left
        after, b = right
        if signature(before) != signature(after):
            raise ValueError(f"Different scan metadata: {a.spectrum_id}")
        np.testing.assert_array_equal(np.rint(a.mz * scale) / scale, b.mz, err_msg=a.spectrum_id)
        np.testing.assert_array_equal(a.intensity, b.intensity, err_msg=a.spectrum_id)
        count += 1
        precursor_count += len(before.findall(f"{Q}precursorList/{Q}precursor"))
    if not count:
        raise ValueError("No spectra compared")
    print(f"{count} spectra and {precursor_count} precursor entries verified at {decimals} dp")


if __name__ == "__main__":
    verify(sys.argv[1], sys.argv[2], int(sys.argv[3]))
