"""Generate the test input in tests/data/in (run once; the files are committed).

The source repository has no test data, so the input is synthetic, made with bilayers_auto's
generator (``bilayers_auto.sample_data``, as ``bilayers-auto synthetic``): per image a 3-channel
uint16 OME-TIFF with bright nuclei on a dark, noisy background, its nuclei mask (the generator's
ground-truth labels) and a cell mask (each nucleus grown by CELL_GROWTH pixels, without merging
neighbours). The expected output in tests/data/expected comes from a reference run of the
original container (see generated-notes.md), not from this script.

The original pipeline reads a multi-channel image only from a channel-interleaved TIFF (an RGB
TIFF, as it was made for); ``--reference <folder>`` also writes the same pixels in that form,
with the same masks, as the input of the reference run.

    python tests/make_test_data.py [--reference <folder>]
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
import tifffile
from scipy import ndimage

from bilayers_auto.sample_data import Synthetic, synthetic_image

SPEC = Synthetic(size=128, channels=3, objects=6, radius=8, noise=30.0, dtype="uint16")
IMAGES = 2
CELL_GROWTH = 6
NUCLEI_SUFFIX = "_Nuclei_Mask"
CELLS_SUFFIX = "_Cells_Mask"
FOLDER = Path(__file__).parent / "data" / "in"


def grow_labels(labels: np.ndarray, distance: int) -> np.ndarray:
    """Each background pixel within ``distance`` takes the label of its nearest object."""
    nearest, indices = ndimage.distance_transform_edt(labels == 0, return_indices=True)
    grown = labels[tuple(indices)]
    grown[nearest > distance] = 0
    return grown.astype(labels.dtype)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", type=Path, help="also write the reference-run input (RGB TIFFs) here")
    args = parser.parse_args()
    FOLDER.mkdir(parents=True, exist_ok=True)
    for seed in range(IMAGES):
        image, labels = synthetic_image(SPEC, seed)
        stem = f"synthetic_{seed}"
        tifffile.imwrite(FOLDER / f"{stem}.ome.tif", image, ome=True, metadata={"axes": "TCZYX", "Name": stem})
        nuclei = labels.squeeze()
        tifffile.imwrite(FOLDER / f"{stem}{NUCLEI_SUFFIX}.tif", nuclei, photometric="minisblack")
        tifffile.imwrite(FOLDER / f"{stem}{CELLS_SUFFIX}.tif", grow_labels(nuclei, CELL_GROWTH), photometric="minisblack")
        print(stem, image.shape, image.dtype, "nuclei:", int(nuclei.max()))
        if args.reference:
            args.reference.mkdir(parents=True, exist_ok=True)
            rgb = np.moveaxis(image.squeeze(), 0, -1)  # CYX -> YXC
            tifffile.imwrite(args.reference / f"{stem}.tif", rgb, photometric="rgb")
            for suffix in (NUCLEI_SUFFIX, CELLS_SUFFIX):
                shutil.copy2(FOLDER / f"{stem}{suffix}.tif", args.reference / f"{stem}{suffix}.tif")


if __name__ == "__main__":
    main()
