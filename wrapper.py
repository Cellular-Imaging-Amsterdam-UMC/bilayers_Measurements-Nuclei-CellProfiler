"""bilayers container entrypoint.

Resolves the values the Slurm client passes (see config.yaml), converts OME-Zarr/TIFF where the
tool needs it, runs ``exec_function.cli_command`` and writes RO-Crate metadata.

Tool hook: the original BIAFLOWS wrapper of W_Measurements-Nuclei-CellProfiler (unchanged, in
/app/biaflows), called BIAFLOWS-style with ``biaflows_tool`` (which also writes the descriptor
BiaflowsJob reads from config.yaml and sets HOME to the work folder). Before it runs, the input
TIFFs are rewritten as plain 2D TIFFs with interleaved channels (``conversion.plain_tiffs``,
``channels_last``): the pipeline loads the image as a CellProfiler "Color image" with metadata from
the file headers, which reads a channel-interleaved (RGB) TIFF as one image, but the planes of a
planar multi-channel TIFF (as converted from OME-Zarr) as separate images, pairing them with the
wrong masks. CellProfiler cannot read a 2-sample TIFF, so 2-channel images get an empty third
channel.
"""
from pathlib import Path

import numpy as np
import tifffile

from bilayers_auto import BilayersSpec, run
from bilayers_auto.biaflows import biaflows_tool
from bilayers_auto.conversion import TIFF, image_format, plain_tiffs

CONFIG = Path(__file__).with_name("config.yaml")
BIAFLOWS = biaflows_tool(BilayersSpec(CONFIG).cli_command)


def check_2d(folder: Path) -> None:
    """Refuse Z stacks and time series: the pipeline measures 2D images."""
    for entry in sorted(folder.iterdir()):
        if entry.is_file() and image_format(entry) == TIFF:
            with tifffile.TiffFile(entry) as tif:
                series = tif.series[0]
                for size, axis in zip(series.shape, series.axes.upper()):
                    if axis in "ZTQI" and size != 1:
                        raise ValueError(f"{entry.name}: {size} planes along {axis}; this workflow measures 2D "
                                         "images (one Z plane, one time point)")


def pad_two_channels(folder: Path) -> None:
    """2-channel (YXC) TIFFs written by plain_tiffs as RGB with an empty third channel."""
    for entry in sorted(folder.glob("*.tif")):
        if entry.is_symlink():
            continue
        data = tifffile.imread(entry)
        if data.ndim == 3 and data.shape[-1] == 2:
            data = np.concatenate([data, np.zeros_like(data[..., :1])], axis=-1)
            tifffile.imwrite(entry, data, photometric="rgb", planarconfig="contig")


def tool(ctx):
    name, source = next(iter(ctx.inputs.items()))
    check_2d(source)
    ctx.inputs[name] = plain_tiffs(source, ctx.workdir / "cellprofiler-in", channels_last=True)
    pad_two_channels(ctx.inputs[name])
    BIAFLOWS(ctx)


if __name__ == "__main__":
    raise SystemExit(run(spec=CONFIG, tool=tool))
