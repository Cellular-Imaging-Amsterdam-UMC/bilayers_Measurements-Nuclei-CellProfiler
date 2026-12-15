"""Checks of this workflow: the bilayers spec, the Slurm client's arguments, the Dockerfile, the tool
hook, and (marker ``container``) the container on the test data, compared with a reference run of
the original container (tests/data, see generated-notes.md)."""
import csv
import importlib.util
import re
import shutil
from pathlib import Path

import numpy as np
import pytest
import tifffile

from bilayers_auto import BilayersSpec
from bilayers_auto.biaflows import biaflows_args, biaflows_tool
from bilayers_auto.cli import main as bilayers_auto
from bilayers_auto.contract import add_omero_metadata, slurm_argv
from bilayers_auto.runner import RunContext

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.yaml"
DOCKERFILE = ROOT / "Dockerfile"
DATA = Path(__file__).parent / "data"
TEMPLATE_TAG = "v0.2.1"
# Image.csv columns that change from run to run (timing) or with where and how the files were stored
# (also ObjectsPathName_ etc. of the masks; ImageSet_ImageSet encodes the file locations)
RUN_DEPENDENT = ("ExecutionTime_", "PathName_", "URL_", "FileName_", "MD5Digest_", "ImageSet_")


def load_wrapper():
    spec = importlib.util.spec_from_file_location("workflow_wrapper", ROOT / "wrapper.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def instructions(keyword: str) -> list[str]:
    return [line.split(None, 1)[1] for line in DOCKERFILE.read_text().splitlines() if line.upper().startswith(keyword + " ")]


# --- spec and arguments -------------------------------------------------------------------------

def test_config_is_valid_for_bilayers_and_slurm():
    assert bilayers_auto(["validate", str(CONFIG), "--slurm"]) == 0


def test_slurm_arguments_give_the_biaflows_command(tmp_path):
    """The arguments the Slurm client sends resolve to the folders and defaults, and the tool hook calls
    the original BIAFLOWS wrapper with them, as BIOMERO called the original workflow."""
    spec = BilayersSpec(CONFIG)
    argv = slurm_argv(CONFIG, tmp_path, metric_channels="1,2")
    values = spec.parse_args(argv)
    assert values.inputs["infolder"] == tmp_path / "data" / "in"
    assert values.outputs["outfolder"] == tmp_path / "data" / "out"
    assert values.params == {"nuclei_mask_suffix": "_Nuclei_Mask", "cells_mask_suffix": "_Cells_Mask", "metric_channels": "1,2"}
    ctx = RunContext(spec=spec, values=values, inputs=dict(values.inputs), outputs=dict(values.outputs), workdir=tmp_path / "work")
    assert spec.cli_command.split() + biaflows_args(ctx) == [
        "/opt/venv/bin/python", "/app/biaflows/wrapper.py",
        "--infolder", str(tmp_path / "data" / "in"), "--outfolder", str(tmp_path / "data" / "out"),
        "--gtfolder", str(tmp_path / "work" / "gt"), "--local", "-nmc",
        "--nuclei_mask_suffix", "_Nuclei_Mask", "--cells_mask_suffix", "_Cells_Mask", "--metric_channels", "1,2"]


def test_hook_passes_a_descriptor_and_home(tmp_path, monkeypatch):
    """biaflows_tool writes the descriptor BiaflowsJob reads from config.yaml (none in the repository
    or the image), with every parameter the wrapper reads, passes it with --descriptor and runs the
    wrapper with HOME in the work folder."""
    import json
    import subprocess

    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kwargs: calls.append((argv, kwargs)))
    spec = BilayersSpec(CONFIG)
    values = spec.parse_args(slurm_argv(CONFIG, tmp_path))
    work = tmp_path / "work"
    work.mkdir()
    ctx = RunContext(spec=spec, values=values, inputs=dict(values.inputs), outputs=dict(values.outputs), workdir=work)
    biaflows_tool(spec.cli_command)(ctx)
    (argv, kwargs), = calls
    descriptor = work / "biaflows-descriptor.json"
    assert argv[:4] == ["/opt/venv/bin/python", "/app/biaflows/wrapper.py", "--descriptor", str(descriptor)]
    ids = [item["id"] for item in json.loads(descriptor.read_text())["inputs"]]
    assert {"nuclei_mask_suffix", "cells_mask_suffix", "metric_channels"} <= set(ids)
    assert kwargs["env"]["HOME"] == str(work / "home")


def test_no_label_outputs():
    """The outputs are tables only: no label output and no output_labels_only parameter."""
    spec = BilayersSpec(CONFIG)
    assert all("label" not in (item.get("subtype") or []) for item in spec.outputs.values())
    assert "output_labels_only" not in spec.parameters


def test_no_descriptor_shadows_config():
    """The Slurm client reads descriptor.json/descriptor.yaml before config.yaml."""
    assert not [name for name in ("descriptor.json", "descriptor.yaml") if (ROOT / name).exists()]


# --- Dockerfile ---------------------------------------------------------------------------------

def test_dockerfile_entrypoint_is_wrapper():
    assert "wrapper.py" in instructions("ENTRYPOINT")[-1]


def test_base_images_are_fully_qualified():
    for base in instructions("FROM"):
        assert "." in base.split()[0].split("/")[0], base


def test_no_user_switch():
    assert instructions("USER") == []


def test_template_is_pinned_to_one_tag():
    pins = re.findall(r"bilayers-auto-container\.git@([^\s\"]+)", DOCKERFILE.read_text() + (ROOT / "requirements-dev.txt").read_text())
    assert pins and set(pins) == {TEMPLATE_TAG}


def test_tool_is_pinned():
    assert instructions("FROM")[0].split()[0] == "docker.io/cellprofiler/cellprofiler:4.2.6"
    for line in (ROOT / "requirements-tool.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            assert "==" in line or re.search(r"@[0-9a-f]{40}$", line), line


# --- tool hook ----------------------------------------------------------------------------------

def test_multichannel_images_are_interleaved_and_masks_kept(tmp_path):
    """The hook gives CellProfiler plain 2D TIFFs (conversion.plain_tiffs, channels_last): multi-channel
    images channel-interleaved (2 channels padded to RGB), masks as 2D label images."""
    wrapper = load_wrapper()
    source = tmp_path / "in"
    source.mkdir()
    image = np.arange(3 * 8 * 8, dtype=np.uint16).reshape(1, 3, 1, 8, 8)
    mask = np.arange(64, dtype=np.uint16).reshape(1, 1, 1, 8, 8)
    tifffile.imwrite(source / "a.ome.tiff", image, ome=True, metadata={"axes": "TCZYX"})
    tifffile.imwrite(source / "b.ome.tiff", image[:, :2], ome=True, metadata={"axes": "TCZYX"})
    tifffile.imwrite(source / "a_Nuclei_Mask.ome.tiff", mask, ome=True, metadata={"axes": "TCZYX"})
    calls = []
    wrapper.BIAFLOWS = lambda ctx: calls.append(dict(ctx.inputs))
    ctx = RunContext(spec=BilayersSpec(CONFIG), values=None, inputs={"infolder": source}, outputs={}, workdir=tmp_path / "work")
    wrapper.tool(ctx)
    dest = calls[0]["infolder"]
    assert sorted(path.name for path in dest.iterdir()) == ["a.tif", "a_Nuclei_Mask.tif", "b.tif"]
    with tifffile.TiffFile(dest / "a.tif") as tif:
        assert tif.pages[0].photometric == tifffile.PHOTOMETRIC.RGB
        assert np.array_equal(tif.asarray(), np.moveaxis(image[0, :, 0], 0, -1))
    padded = tifffile.imread(dest / "b.tif")
    assert padded.shape == (8, 8, 3) and not padded[..., 2].any()
    assert np.array_equal(padded[..., :2], np.moveaxis(image[0, :2, 0], 0, -1))
    assert np.array_equal(tifffile.imread(dest / "a_Nuclei_Mask.tif"), mask[0, 0, 0])


def test_stacks_are_refused(tmp_path):
    wrapper = load_wrapper()
    tifffile.imwrite(tmp_path / "z.ome.tiff", np.zeros((1, 1, 2, 8, 8), np.uint16), ome=True, metadata={"axes": "TCZYX"})
    with pytest.raises(ValueError, match="2D"):
        wrapper.check_2d(tmp_path)


# --- the container on the test data -------------------------------------------------------------

def export_like(folder: Path, dest: Path) -> Path:
    """The test input as the Slurm client exports it from OMERO: OME-Zarr images (with the omero block)."""
    from bilayers_auto.conversion import ZARR, convert

    for image in sorted(folder.iterdir()):
        for store in convert(image, dest, ZARR):
            add_omero_metadata(store, channels=1 if "Mask" in image.name else 3)
    return dest


def table(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def assert_image_table_matches(actual: Path, expected: Path):
    """Image.csv equals the reference run's, without its run-dependent columns."""
    rows_actual, rows_expected = table(actual), table(expected)
    header = rows_expected[1]
    assert rows_actual[1] == header
    keep = [index for index, name in enumerate(header) if not any(part in name for part in RUN_DEPENDENT)]
    assert len(rows_actual) == len(rows_expected)
    for row_actual, row_expected in zip(rows_actual[2:], rows_expected[2:]):
        for index in keep:
            a, e = row_actual[index], row_expected[index]
            try:
                assert np.isclose(float(a), float(e), rtol=1e-3, atol=1e-3, equal_nan=True), header[index]
            except ValueError:
                assert a == e, header[index]


@pytest.mark.container
@pytest.mark.parametrize("layout", ["tiff", "ome-zarr"])
@pytest.mark.parametrize("channels,expected", [("1,2,3", "expected"), ("1,2", "expected-channels-1-2")])
def test_container_reproduces_reference_run(tmp_path, layout, channels, expected):
    from bilayers_auto.container_test import container_test

    sample = DATA / "in" if layout == "tiff" else export_like(DATA / "in", tmp_path / "zarr")
    job = tmp_path / "job"
    outputs = container_test(CONFIG, sample=sample, expected=DATA / expected, keep=job, params={"metric_channels": channels})
    names = {path.name for path in outputs}
    assert {"Nuclei.csv", "Cells.csv", "Cytoplasm.csv", "Image.csv", "Experiment.csv", "ro-crate-metadata.json"} <= names
    assert any(re.fullmatch(r"FullMeasurementsNucleiCell_\d+\.cppipe", name) for name in names)
    assert not any(name.endswith((".zarr", ".tif", ".tiff")) for name in names), "no input copied into the output"
    if channels == "1,2,3":
        assert_image_table_matches(job / "data" / "out" / "Image.csv", DATA / "reference" / "Image.csv")
    shutil.rmtree(job, ignore_errors=True)
