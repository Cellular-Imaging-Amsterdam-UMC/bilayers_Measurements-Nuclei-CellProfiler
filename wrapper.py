"""bilayers container entrypoint.

Resolves the values the Slurm client passes (see config.yaml), converts OME-Zarr/TIFF where the
tool needs it, runs ``exec_function.cli_command`` and writes RO-Crate metadata.

Tool hook: the original BIAFLOWS wrapper of W_Measurements-Nuclei-CellProfiler (unchanged, in
/app/biaflows), called BIAFLOWS-style with ``biaflows_tool``. Before it runs:

* images with more than one channel are rewritten as channel-interleaved TIFFs
  (``interleave_channels``): the pipeline loads the image as a CellProfiler "Color image" with
  metadata from the file headers, which reads a channel-interleaved (RGB) TIFF as one image, but
  the planes of a planar multi-channel TIFF (as converted from OME-Zarr) as separate images,
  pairing them with the wrong masks;
* HOME is set to the work folder: the BIAFLOWS helpers write their temporary folder to
  $HOME/standalone/tmp, and CellProfiler and Java write settings there.
"""
import logging
import os
from pathlib import Path

import numpy as np
import tifffile

from bilayers_auto import BilayersSpec, run
from bilayers_auto.biaflows import biaflows_tool
from bilayers_auto.conversion import find_images, image_stem, link_or_copy

CONFIG = Path(__file__).with_name("config.yaml")
logger = logging.getLogger("bilayers_auto")


def read_yxc(path: Path) -> np.ndarray:
    """The image as YX or YXC (channels last); other axes must be single planes (the pipeline is 2D)."""
    with tifffile.TiffFile(path) as tif:
        series = tif.series[0]
        data, axes = series.asarray(), series.axes.upper()
    keep = []
    for index, axis in enumerate(axes):
        if axis in "YXCS":
            keep.append(axis)
        elif data.shape[index] != 1:
            raise ValueError(f"{path.name}: {data.shape[index]} planes along {axis}; this workflow measures 2D "
                             "images (one Z plane, one time point)")
    data = data.reshape([size for size, axis in zip(data.shape, axes) if axis in "YXCS"])
    channels = [axis for axis in keep if axis in "CS"]
    if len(channels) > 1:
        raise ValueError(f"{path.name}: both channels and samples ({axes}); not supported")
    if channels:
        data = np.moveaxis(data, keep.index(channels[0]), -1)
    return data


def interleave_channels(source: Path, dest: Path) -> Path:
    """A folder for CellProfiler: multi-channel images written as channel-interleaved TIFFs
    (``<name>.tif``; 3 channels as RGB, 2 channels padded with an empty third, as CellProfiler
    cannot read 2-sample TIFFs), everything else linked as it is."""
    dest.mkdir(parents=True, exist_ok=True)
    images = find_images(source)
    for entry in sorted(source.iterdir()):
        data = read_yxc(entry) if entry in images and entry.is_file() else None
        if data is None or data.ndim == 2 or data.shape[-1] == 1:
            link_or_copy(entry, dest / entry.name)
            continue
        if data.shape[-1] == 2:
            data = np.concatenate([data, np.zeros_like(data[..., :1])], axis=-1)
        target = dest / f"{image_stem(entry)}.tif"
        logger.info("Writing %s as a channel-interleaved TIFF (%d channels): %s", entry.name, data.shape[-1], target.name)
        tifffile.imwrite(target, data, photometric="rgb" if data.shape[-1] == 3 else "minisblack", planarconfig="contig")
    return dest


BIAFLOWS = biaflows_tool(BilayersSpec(CONFIG).cli_command)


def tool(ctx):
    name, source = next(iter(ctx.inputs.items()))
    ctx.inputs[name] = interleave_channels(source, ctx.workdir / "cellprofiler-in")
    home = ctx.workdir / "home"
    home.mkdir(exist_ok=True)
    os.environ["HOME"] = str(home)
    BIAFLOWS(ctx)


if __name__ == "__main__":
    raise SystemExit(run(spec=CONFIG, tool=tool))
