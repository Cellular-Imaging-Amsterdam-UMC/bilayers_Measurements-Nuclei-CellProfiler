# How this repository was generated

Created from the BIAFLOWS workflow
[W_Measurements-Nuclei-CellProfiler](https://github.com/Cellular-Imaging-Amsterdam-UMC/W_Measurements-Nuclei-CellProfiler)
at tag **v1.0.1** (commit `ab07a77defe8345bd598565358bcf088a5132c2d`; BIAFLOWS `descriptor.json` +
`BiaflowsJob` wrapper running a headless CellProfiler 4.2.6 pipeline), following the
`create-bilayers-container` skill of
[bilayers-auto-container](https://github.com/NL-BioImaging/bilayers-auto-container) at template tag
**v0.2.0**, then moved to template tag **v0.2.1** (see "Update to template v0.2.1"), with AI
assistance (Claude Code). Refs NL-BioImaging/biomero-workflows#3.

## Update to template v0.2.1

| Change | What it does |
|---|---|
| `Dockerfile`, `requirements-dev.txt` | Template pinned to `v0.2.1` (was `v0.2.0`). The build step that generated `/app/biaflows/descriptor.json` (`bilayers-auto to-biaflows`) is removed: `biaflows_tool` now writes the descriptor itself. The bilayers layer already follows the skill's recipe for glibc 2.27 images (v0.2.1): wheels only, with the `openslide-bin` override (`bilayers-overrides.txt`); uv is installed with pip (CellProfiler's Python is 3.8, the uv-binary recipe is for 3.7); the tool layer uses CellProfiler's pip, not an old apt pip, so `PIP_NO_CACHE_DIR` needs no change. |
| `config.yaml` | `--descriptor /app/biaflows/descriptor.json` removed from `cli_command`: `biaflows_tool` passes `--descriptor <work folder>/biaflows-descriptor.json`, written from `config.yaml` (with the three parameters the wrapper reads, `bj.parameters.<id>`). |
| `wrapper.py` | Plain `biaflows_tool(cli_command)`: no setting of `HOME` (`biaflows_tool` sets it to the work folder for the subprocess). The hand-written `interleave_channels`/`read_yxc` are replaced by `conversion.plain_tiffs(..., channels_last=True)`; for the test data its TIFFs are byte-identical to `interleave_channels`' for the images and the TIFF-input masks. What remains is tool-specific: refusing Z stacks / time series (`check_2d`) and padding 2-channel images to RGB with an empty third channel (`pad_two_channels`; CellProfiler cannot read a 2-sample TIFF, which `plain_tiffs` writes). Difference: masks from OME-Zarr input, which were linked as converted OME-TIFFs (`<mask>.ome.tiff`, TCZYX), are now plain 2D `<mask>.tif` with the same pixels; results unchanged (below). |
| `tests/test_workflow.py` | Template tag `v0.2.1`; the expected BIAFLOWS command has no `--descriptor` in `cli_command`; new test that the hook writes the descriptor (with the parameters), passes `--descriptor` and sets `HOME`; the hook test runs `tool()` (with `plain_tiffs` and the padding). The container tests were already within margins (CSV tables within `rtol` through `container_test`, `Image.csv` within `rtol` without the run-dependent columns); unchanged. |
| `README.md`, `generated-notes.md`, `workflow-outputs` skill | Input handling described with `plain_tiffs`; file names CellProfiler records (masks now `<mask>.tif`). |
| `.github/workflows/release.yml`, `.claude/skills/{update,release}-workflow` | The template's v0.2.1 `workflow-files/`, verbatim (`PUBLISH: "true"`). |

## Tasks performed

| Change | What it does |
|---|---|
| `biaflows/wrapper.py`, `biaflows/FullMeasurementsNucleiCell.cppipe` | The source's BIAFLOWS wrapper and pipeline, byte for byte (LF, as committed upstream). The wrapper reads the pipeline from `/app/FullMeasurementsNucleiCell.cppipe`, so the image puts it there. |
| `descriptor.json` not copied | The Slurm client would prefer it over `config.yaml`. BiaflowsJob still needs a descriptor to parse its parameters: `biaflows_tool` (template v0.2.1) writes it from `config.yaml` into the run's work folder and passes it with `--descriptor` (at v0.2.0 the image generated it at build time); none is in the repository or the image. The source's Docker Hub CI (`.github/workflows/docker-image.yml`) is replaced by CI + the Release workflow. |
| `config.yaml` (new) | Drafted with `bilayers-auto from-biaflows`, then: one `image` input `--infolder` (format `tiff`; subtype color/grayscale/label, as it holds the images and their label masks; 2D), one `measurement` output `--outfolder` (CSV; no label outputs, so no `output_labels_only`), the three parameters with the source's ids and defaults (textbox, not optional, descriptions on the `Mask` naming rule and channels), citations for the workflow (Apache-2.0) and CellProfiler 4.2.6 (BSD-3-Clause, DOI 10.1186/s12859-021-04344-9), `docker_image` `cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:v1.0.0`. `cli_command` is the BIAFLOWS wrapper with CellProfiler's Python. |
| `wrapper.py` | Template entrypoint with a `tool(ctx)` hook around `biaflows_tool(<cli_command>)` (BIAFLOWS calling convention, as BIOMERO called the original; it writes the descriptor and sets `HOME` to the work folder). Before it: the TIFFs are rewritten as plain 2D TIFFs (`conversion.plain_tiffs`, `channels_last=True`; multi-channel images channel-interleaved, 3 channels as RGB), 2-channel images padded with an empty third, stacks refused. |
| `Dockerfile` | Template Dockerfile; base `docker.io/cellprofiler/cellprofiler:4.2.6` (the source's base). Tool layer: `requirements-tool.txt` installed with `--no-deps` into CellProfiler's `/opt/venv`, the source files. Bilayers layer: own Python 3.12 venv (`uv`, pinned `uv==0.11.6`) with the template at v0.2.1, resolved with wheels only and without `openslide-bin` (`bilayers-overrides.txt`, see below); entrypoint `/opt/bilayers/bin/python /app/wrapper.py`; OCI labels with the generated-with notice. |
| `requirements-tool.txt` | The packages the published original image (`cellularimagingcf/w_measurements-nuclei-cellprofiler:v1.0.1`) added to or changed in its base, from `pip freeze` of both: Cytomine client v2.7.3 and BIAFLOWS utilities v0.10.0 at their tag commits, and e.g. scikit-image 0.21.0, tifffile 2023.7.10, pillow 10.4.0 (which the original's unpinned install had upgraded in CellProfiler's environment). The rebuilt image's `pip freeze` of `/opt/venv` equals the original's plus `uv`. |
| `bilayers-overrides.txt` | Leaves `openslide-bin` out of the wheels-only resolution (glibc 2.27; see "Template issues", now the skill's recipe). |
| `tests/test_workflow.py`, `pytest.ini`, `tests/make_test_data.py`, `tests/data/` | Spec validation (+ Slurm parser), the Slurm client's arguments -> the exact BIAFLOWS command, Dockerfile rules, pins, no descriptor, the descriptor/`HOME` of the hook, the interleaving hook; `container` tests: the image on the TIFF test input and on its export-like OME-Zarr copy, with default channels and `metric_channels=1,2`, compared with reference runs (below). |
| `run.sh`, `.gitattributes` | From the skill's reference, flags `--infolder`/`--outfolder`; LF endings kept for it and `biaflows/`. |
| `.github/workflows/ci.yml` | Validate + `pytest -m "not container"`. |
| `.github/workflows/release.yml`, `.claude/skills/{update,release}-workflow` | The template's `workflow-files/`, verbatim; `PUBLISH: "true"` (Docker Hub `cellularimagingcf`). |
| `.claude/skills/workflow-outputs/SKILL.md` | What every output holds, the folder structure, how the tables join, and a loader tested on the test run's output. |
| `notebooks/read-outputs.ipynb` | The template notebook with that loader and an example analysis; executed on the test run's output, committed without outputs. |
| `README.md`, `LICENSE`, `.gitignore`, `.dockerignore`, `requirements-dev.txt` | Docs (generated-with notice, inputs, parameters, outputs, Run it yourself, release, credits); the source's Apache-2.0 licence, kept as this repository's licence since it contains the source's files. |

### Choices and findings

- **Multi-channel images must be channel-interleaved for this pipeline.** The pipeline loads the
  image as a CellProfiler *Color image* and extracts metadata *from the image file headers*. With
  that, CellProfiler 4.2.6 reads a planar multi-channel TIFF (what OME-Zarr converts to, and what the
  synthetic OME-TIFF is) as separate frames: image set 2 then pairs frame 2 of the first image with
  the second image's masks, silently, and all channels get the first channel's values. Checked with
  the original container itself (reference runs on planar OME-TIFF, biomero-converter OME-TIFF,
  plain planar TIFF: wrong; RGB TIFF, 4-sample contiguous TIFF and single-channel TIFF: right;
  2-sample TIFF: CellProfiler error). So `wrapper.py` rewrites multi-channel images as
  channel-interleaved TIFFs before the original wrapper runs (`conversion.plain_tiffs`,
  `channels_last=True`), and pads 2 channels to 3; the pipeline is not changed.
- `HOME` is the work folder for the tool: the BIAFLOWS helpers create `$HOME/standalone/tmp`
  and CellProfiler/Java write settings to `HOME`; the image must not rely on `HOME` (Singularity).
  `biaflows_tool` sets it (template v0.2.1).
- The source's `pip install --upgrade pip` is left out (pip does not change results).
- Masks are declared through the input's `subtype` (`label`); there is one input folder because the
  pipeline reads images and masks from one folder (and the Slurm client exports them into one).

### Template issues (found at v0.2.0; 1 and 2 are the skill's recipe or `biaflows_tool` behaviour in v0.2.1)

1. **Bilayers layer on glibc < 2.28.** The skill's recipe (`uv venv /opt/bilayers --python 3.12 && uv pip
   install "bilayers-auto-container @ ...@v0.2.0"`) fails on CellProfiler 4.2.x images (Ubuntu 18.04,
   glibc 2.27): biomero-converter depends on `openslide-bin`, which only has manylinux_2_28 wheels and
   refuses to build from source. biomero-converter imports `openslide` only for MIRAX (`.mrxs`) slides.
   Workaround: resolve with `--only-binary :all:` and an override that leaves `openslide-bin` out
   (`bilayers-overrides.txt`), then install that resolution with `--no-deps` (uv refuses to build the
   template's own git package under `--only-binary` in one step).
2. **BIAFLOWS hook needs a descriptor.** `biaflows_tool` runs a wrapper whose `BiaflowsJob.from_cli`
   reads `/app/descriptor.json` (default), but the skill removes `descriptor.json`. Was worked around by
   generating it in the image; since v0.2.1 `biaflows_tool` writes it into the work folder and passes
   `--descriptor` (workaround removed).
3. Minor: `bilayers-auto command` on Windows prints container paths with backslashes (`\data\in`)
   (still so in v0.2.1).

## Test data

The source has no test or example data, so the input is **synthetic**, generated with
`bilayers_auto.sample_data` (`tests/make_test_data.py`; `Synthetic(size=128, channels=3, objects=6,
radius=8, noise=30, dtype=uint16)`, seeds 0 and 1): per image a 3-channel uint16 OME-TIFF, its nuclei
mask (the generator's ground-truth labels) and a cell mask (nuclei grown by 6 px). Stored in
`tests/data/in` (348 KB, generated here, no licence restrictions).

**Expected output: reference runs of the original published container**
`cellularimagingcf/w_measurements-nuclei-cellprofiler:v1.0.1` (digest
`sha256:1089f3bb119cf1f58f7727931485d7155391c2545da7230b34063b8f19767166`), BIAFLOWS-style as BIOMERO
called it, on the same pixels as RGB TIFFs (the form the original pipeline reads correctly;
`python tests/make_test_data.py --reference <folder>`):

```
docker run --rm -v <ref>/in:/data/in -v <ref>/out:/data/out -v <ref>/gt:/data/gt \
  cellularimagingcf/w_measurements-nuclei-cellprofiler:v1.0.1 --infolder /data/in --outfolder /data/out \
  --gtfolder /data/gt --local -nmc --nuclei_mask_suffix _Nuclei_Mask --cells_mask_suffix _Cells_Mask --metric_channels 1,2,3
```

and the same with `--metric_channels 1,2`. Stored: `tests/data/expected` (Nuclei, Cells, Cytoplasm
CSV), `tests/data/expected-channels-1-2`, `tests/data/reference/` (Image.csv, Experiment.csv and the
run logs). Two reference runs gave byte-identical object tables; Image.csv differed only in
`ExecutionTime_*`.

**Results** (template v0.2.1; `bilayers-auto container-test` / `pytest -m container`, margins: default
`--rtol 1e-3`):

| Input | Parameters | Nuclei.csv | Cells.csv | Cytoplasm.csv | Image.csv |
|---|---|---|---|---|---|
| TIFF (`tests/data/in`) | defaults | 14 rows match | 14 rows match | 14 rows match | match* |
| export-like OME-Zarr (converted from it, with the `omero` block) | defaults | match | match | match | match* |
| TIFF | `metric_channels=1,2` | match | match | match | - |
| export-like OME-Zarr | `metric_channels=1,2` | match | match | match | - |

\* without the run-dependent columns (execution times, paths, URLs, file names, MD5 digests,
`ImageSet_ImageSet`). 2 images x 6 nuclei / cells / cytoplasms. For information: the object tables are
also byte-identical to the reference run (checked with `cmp` on the kept container-test output for the
export-like OME-Zarr input and on the `run.sh` output), as at v0.2.0.

## Verified

At template v0.2.1 (image rebuilt from this repository):

- `bilayers-auto validate config.yaml --slurm`: no issues.
- `bilayers-auto command config.yaml -- --infolder=/data/in --outfolder=/data/out ...` gives the
  wrapper command with the parameters; the exact BIAFLOWS command the hook runs from the Slurm
  client's arguments is checked in `test_slurm_arguments_give_the_biaflows_command`.
- `pytest -m "not container"`: 12 passed. `pytest -m container`: 4 passed (table above).
- The run log shows `biaflows_tool`'s call: `... wrapper.py --descriptor /data/bilayers-work-*/biaflows-descriptor.json
  --infolder ... --local -nmc --nuclei_mask_suffix _Nuclei_Mask --cells_mask_suffix _Cells_Mask --metric_channels 1,2,3`;
  the image holds no descriptor.
- `bilayers-auto container-test config.yaml --sample <export-like OME-Zarr> --expected tests/data/expected --keep ...`:
  passed; the output holds the CSV tables, the pipeline, the RO-Crate (`ro-crate-metadata.json`
  describing config, input and the 6 results), `config.yaml`, `parameters.yaml`; no input copied.
- `./run.sh tests/data/in <out> --metric_channels=1,2,3` (Git Bash, Docker): same outputs,
  `bilayers-auto compare` OK.
- The rebuilt CellProfiler environment equals the published original's (`pip freeze`, plus `uv`; checked at
  v0.2.0, the tool layer is unchanged since).
- `workflow-outputs` loader and `notebooks/read-outputs.ipynb` executed on the test run's output (again at
  v0.2.1, on the `run.sh` output).

## Still to verify

- Real data (RGB brightfield/fluorescence images with masks from a segmentation workflow) and
  images exported by BIOMERO from OMERO; only synthetic data was used.
- Images of other data types (uint8, float) and with 1, 2 or 4+ channels through the container
  (the interleaving was checked with the original container for 1, 3 and 4 channels at v0.2.0, and is
  unit-tested, also the 2-channel padding; with `plain_tiffs` only the 3-channel test data went through the
  container).
- Apptainer/Singularity (the image follows the rules: no USER, writes only to the given folders,
  /tmp and the work folder; HOME set by the wrapper), and a run through BIOMERO on Slurm.
- Release (needs the Docker Hub secrets) and publishing the image.

## Template update v0.3.0 (2026-12-19)

[v0.3.0](https://github.com/NL-BioImaging/bilayers-auto-container/releases/tag/v0.3.0) lets `--params` take an
earlier run's `parameters.yaml` or output folder, to run again with its values (command line arguments still
win; the output folder is the new run's), refuses a params file's unknown keys or invalid options with every
problem listed, and takes bilayers' `secret` parameters only from the environment (this workflow has none).
The tool layer and its results are unchanged.

| What | Change |
|---|---|
| `Dockerfile`, `requirements-dev.txt` | `bilayers-auto-container` pinned to **v0.3.0** (was v0.2.1). |
| `tests/test_workflow.py` | Template tag `v0.3.0`. |
| `run.sh` | `--params` also takes an earlier run's output folder, mounted read-only for the container. |
| `README.md` | The README's *Run it yourself* says how to run again with an earlier run's values; the container contract link points to v0.3.0. |

Verified: `bilayers-auto validate config.yaml --slurm` and `pytest -m "not container"` pass with v0.3.0. Not
run locally: `pytest -m container` and `run.sh` (Docker was not running); the Release workflow runs the
container test on the rebuilt image before it publishes it.
