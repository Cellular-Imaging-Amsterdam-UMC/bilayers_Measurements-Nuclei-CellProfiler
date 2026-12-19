# bilayers_Measurements-Nuclei-CellProfiler

> 🧩 **Standalone tool, also integrated in <img src="https://raw.githubusercontent.com/NL-BioImaging/OMERO.biomero/refs/tags/v1.2.1/webapp/src/img/biomero-logo.svg" alt="BIOMERO" height="16" style="height:16px; width:auto; vertical-align:middle;"> BIOMERO 2.0** — Use it on its own (see below), or as part of a complete FAIR infrastructure: see the [**NL-BIOMERO Documentation**](https://nl-bioimaging.github.io/NL-BIOMERO/) 📖

> This bilayers workflow container was generated with AI assistance (Claude Code, using the
> `create-bilayers-container` skill) using
> [bilayers-auto-container](https://github.com/NL-BioImaging/bilayers-auto-container) from
> [W_Measurements-Nuclei-CellProfiler](https://github.com/Cellular-Imaging-Amsterdam-UMC/W_Measurements-Nuclei-CellProfiler)
> (v1.0.1). It runs on Slurm, is described by a [bilayers](https://github.com/bilayer-containers/bilayers)
> spec (`config.yaml`), and adds OME-Zarr conversion and RO-Crate metadata. See
> [generated-notes.md](generated-notes.md) for how it was made.

Batch feature extraction for 2D fluorescence images with **CellProfiler 4.2.6**, for images that
already have two segmentations: a **nuclei mask** and a **cell mask** (label images, one integer per
object). The headless CellProfiler pipeline `FullMeasurementsNucleiCell.cppipe` measures morphology
(area, perimeter, shape descriptors, Zernike and moment features) and per-channel intensity
statistics of every nucleus, cell and cytoplasm (cell minus nuclei), relates nuclei to their cells,
and writes CSV tables.

The original BIAFLOWS workflow runs unchanged inside the container (`biaflows/`): its `wrapper.py`
fills the mask suffixes and channels into the pipeline and runs CellProfiler.

## Inputs

One input folder holding, for each image, three files (OME-Zarr or TIFF, as the Slurm client exports them):

| File | Example | What |
|---|---|---|
| the image | `a.ome.zarr` / `a.tif` | 2D, one or more channels (RGB or multi-channel) |
| its nuclei mask | `a_Nuclei_Mask.ome.zarr` | label image: 0 = background, one value per nucleus |
| its cell mask | `a_Cells_Mask.ome.zarr` | label image: one value per cell |

- Images and masks are paired by **sorted file name** (CellProfiler "Order" matching): give every
  image both masks, named `<image name><suffix>`.
- Every file **without `Mask` in its name** is taken as an image to measure, so the suffixes must
  contain `Mask`.
- 2D only: one Z plane and one time point per image (stacks are refused).
- OME-Zarr is converted to TIFF for CellProfiler. The TIFFs are then written as plain 2D TIFFs, a
  multi-channel image channel-interleaved (RGB for 3 channels; 2 channels get an empty third), the
  form this pipeline reads as one colour image (see [generated-notes.md](generated-notes.md)).

## Parameters

| Flag | Type | Default | Meaning |
|---|---|---|---|
| `--nuclei_mask_suffix` | text | `_Nuclei_Mask` | File name suffix of the nuclei masks (must contain `Mask`) |
| `--cells_mask_suffix` | text | `_Cells_Mask` | File name suffix of the cell masks (must contain `Mask`) |
| `--metric_channels` | text | `1,2,3` | Channels (1-based, comma-separated) to measure intensities in: `1,2,3` for RGB/3 channels, `1` for one channel, `1,2,3,4` for four |

## Outputs

| File | Contents |
|---|---|
| `Nuclei.csv` | One row per nucleus: shape, size, intensity per channel, location, parent cell |
| `Cells.csv` | One row per cell: the same, plus number of nuclei and per-cell means of the nucleus measurements |
| `Cytoplasm.csv` | One row per cytoplasm (cell minus nuclei), numbered like its cell |
| `Image.csv` | One row per image: object counts, per-image means, file and header metadata |
| `Experiment.csv` | Run metadata (CellProfiler version, pipeline, timestamp) |
| `FullMeasurementsNucleiCell_<timestamp>.cppipe` | The pipeline as it ran (with this run's suffixes and channels) |
| `ro-crate-metadata.json`, `ro-crate-preview.html`, `README.md`, `config.yaml`, `parameters.yaml` | RO-Crate provenance: the run, the workflow spec and this run's values |

Each CSV starts with a `# header l,d,s,...` row of OMERO.table column types (skip it when reading,
e.g. `pandas.read_csv(path, skiprows=1)`). Lengths are in pixels, intensities rescaled to 0-1 by
the image's data type. The `workflow-outputs` skill (`.claude/skills/workflow-outputs/SKILL.md`)
describes every column; `notebooks/read-outputs.ipynb` loads a run's output folder.

## Run it yourself

**Get the image**: the image is published to Docker Hub by the Release workflow:

```
docker pull cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:v1.0.0
```

(until the first release, build it: `docker build -t cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:v1.0.0 .`,
the name `run.sh` reads from `config.yaml`).

**With the script** (Linux/macOS, or Git Bash on Windows):

```
./run.sh <input folder> <output folder> --metric_channels=1,2,3
./run.sh <input folder> <output folder> --params params.yaml
RUNTIME=apptainer ./run.sh <input folder> <output folder>          # or podman, singularity
RUNTIME=apptainer IMAGE=measurements.sif ./run.sh <input folder> <output folder>
```

`./run.sh --help` lists the options. Parameters left out take their defaults.

**Without the script**, the commands it runs:

```
docker run --rm -v <in>:/data/in -v <out>:/data/out cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:v1.0.0 \
    --infolder=/data/in --outfolder=/data/out --metric_channels=1,2,3
apptainer run --bind <in>:/data/in,<out>:/data/out docker://cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:v1.0.0 \
    --infolder=/data/in --outfolder=/data/out --metric_channels=1,2,3
```

(Podman as Docker; add `:Z` to the volumes on SELinux hosts.)

**A parameters file** (`--params params.yaml`):

```yaml
nuclei_mask_suffix: _Nuclei_Mask
cells_mask_suffix: _Cells_Mask
metric_channels: "1,2"
```

To run again with an earlier run's values, give its `parameters.yaml` (every output folder has one):
`./run.sh images/ more-results/ --params results/parameters.yaml`. Arguments on the command line still
win, e.g. to change one value, and the output folder is the new run's. With `docker run`, mount the
earlier output folder and give it as `--params` (template v0.3.0).

**Settings** (environment, e.g. `ZIP_OUTPUT=true ./run.sh ...`, or `-e NAME=value` with
Docker/Podman, `--env NAME=value` with Apptainer):

| Variable | Default | Effect |
|---|---|---|
| `ZIP_OUTPUT` | `false` | replace the output by one uncompressed `Measurements-Nuclei-CellProfiler.zip` |
| `RO_CRATE` | `true` | write the RO-Crate metadata |
| `RO_CRATE_INPUT` | `reference` | `copy` puts the input images into the output folder |
| `CONVERT_INPUTS` | `true` | convert OME-Zarr inputs to TIFF for CellProfiler |
| `OUTPUT_FORMAT`, `OMEZARR_VERSION` | `auto` | image output conversion (this workflow writes no images) |

On Slurm, BIOMERO runs the image with the same arguments (`--infolder`, `--outfolder` and the
parameters) and imports the CSV files as OMERO tables when chosen.

## Development and release

- `pip install -r requirements-dev.txt`, then `bilayers-auto validate config.yaml --slurm`,
  `pytest -m "not container"` and, with Docker running, `pytest -m container` (builds the image and
  compares its output on `tests/data` with a reference run of the original container).
  The `update-workflow` skill (`.claude/skills/update-workflow`) describes changing and verifying it.
- **Release**: run the Release workflow (Actions > Release, or
  `gh workflow run release.yml -f version=vX.Y.Z`); it sets `docker_image.tag`, tests, builds and
  pushes `cellularimagingcf/bilayers_measurements-nuclei-cellprofiler:vX.Y.Z` to Docker Hub (needs the
  repository secrets `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN` or `REGISTRY_USERNAME`/`REGISTRY_TOKEN`),
  then tags and creates the GitHub release. See the `release-workflow` skill.

## Credits and licence

- Workflow: [W_Measurements-Nuclei-CellProfiler](https://github.com/Cellular-Imaging-Amsterdam-UMC/W_Measurements-Nuclei-CellProfiler)
  v1.0.1 by Cellular Imaging, Amsterdam UMC (pipeline, BIAFLOWS wrapper; in `biaflows/`), licensed
  under the Apache License 2.0 (`LICENSE`), as is this repository.
- [CellProfiler](https://cellprofiler.org) 4.2.6 (BSD-3-Clause): Stirling DR, Swain-Bowden MJ, Lucas AM,
  Carpenter AE, Cimini BA, Goodman A. *CellProfiler 4: improvements in speed, utility and usability.*
  BMC Bioinformatics 22, 433 (2021). https://doi.org/10.1186/s12859-021-04344-9
- BIAFLOWS utilities ([TorecLuik/biaflows-utilities](https://github.com/TorecLuik/biaflows-utilities) v0.10.0)
  and the [Cytomine Python client](https://github.com/cytomine-uliege/Cytomine-python-client) v2.7.3,
  used by the original wrapper.
