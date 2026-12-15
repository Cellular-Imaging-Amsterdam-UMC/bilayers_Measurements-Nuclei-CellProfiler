---
name: workflow-outputs
description: Understand, check and analyse the output data of the bilayers_Measurements-Nuclei-CellProfiler container — the files a run writes, what each one means, the RO-Crate metadata and parameters that record how they were made, and how to load them (Python, Fiji/napari, OMERO). Use when the user asks about this workflow's results or output folder, wants to load, inspect, validate, compare or summarise them, or asks which parameters or version produced them.
---

# The output data of this workflow

A run of this container (`run.sh`, `docker run`, or BIOMERO on Slurm) writes everything into
one output folder (`/data/out` in the container; on Slurm it is zipped and imported into OMERO).
Read files from it as data; do not run anything it contains.

## What this workflow writes

All outputs are tables (and one text file); this workflow writes no images. Facts marked
*(source)* come from the pipeline (`biaflows/FullMeasurementsNucleiCell.cppipe`), the original
wrapper (`biaflows/wrapper.py`) and the CellProfiler 4.2 module documentation, not from a run;
everything else was checked on the test run (synthetic data, 2 images x 6 nuclei, see
`generated-notes.md`).

### Objects measured — how the tables are made

- **Inputs per image set:** the image (any file without `Mask` in its name, loaded as a colour
  image and split into `Channel<n>` for each channel in `metric_channels`), its nuclei mask
  (`<image><nuclei_mask_suffix>`) and its cell mask (`<image><cells_mask_suffix>`), each mask a
  label image (0 = background, one integer per object). The files are paired by sorted name
  (CellProfiler "Order" matching), one image set per image; `ImageNumber` counts them from 1 in
  that order.
- **Objects:** `Nuclei` and `Cells` are the masks' objects as given (nothing is segmented here;
  object numbers follow the masks' label values: the test masks were numbered 1..n, masks with gaps
  in their numbering were not tried); `Cytoplasm` is each cell minus the nuclei
  pixels (MaskObjects, inverted nuclei mask, numbering *retained*: cytoplasm n belongs to cell n).
- **Modules** *(source)*: MeasureObjectIntensity (each `Channel<n>` on Cells, Cytoplasm, Nuclei),
  MeasureObjectSizeShape (with Zernike and advanced features), RelateObjects (parent Cells, child
  Nuclei, distances "Both", per-parent means), ExportToSpreadsheet (comma-separated, per-image means).
- **Parameters:** `nuclei_mask_suffix` / `cells_mask_suffix` select the mask files (they must
  contain `Mask`); `metric_channels` sets which channels are measured and so the `_Channel<n>`
  column sets (e.g. `1,2` drops every `_Channel3` column). Nothing else is tunable.
- **Intensities** are CellProfiler's rescaled values, 0-1: pixel value / maximum of the image's data
  type ("intensity range from image metadata"; observed `Scaling_OG` = 65535 for uint16, 255 for
  uint8 *(source)*). Multiply by `Scaling_OG` (Image.csv) for raw grey values.
- **Units:** all lengths, areas and coordinates are in **pixels** (pixel sizes are not used);
  `X` = column, `Y` = row, 0-based, origin top-left of the image. 2D only (one Z plane).

### Nuclei — `Nuclei.csv` (CSV)
- **Content:** one row per nucleus (object of the nuclei mask) per image.
- **Columns** (179 with 3 channels; groups):

  | column | meaning | unit | notes |
  |---|---|---|---|
  | `ImageNumber` | image set (row of Image.csv) | - | 1-based |
  | `ObjectNumber` | nucleus number within the image | - | 1..n |
  | `AreaShape_Area`, `_Perimeter`, `_ConvexArea`, `_BoundingBoxArea` | size | px, px² | |
  | `AreaShape_Eccentricity`, `_Solidity`, `_Extent`, `_FormFactor`, `_Compactness`, `_EulerNumber`, `_Orientation` | shape descriptors | - / degrees | |
  | `AreaShape_MajorAxisLength`, `_MinorAxisLength`, `_Max/MinFeretDiameter`, `_EquivalentDiameter`, `_Maximum/Mean/MedianRadius` | lengths | px | |
  | `AreaShape_Center_X/Y`, `_BoundingBoxMinimum/Maximum_X/Y` | position | px | |
  | `AreaShape_Zernike_<n>_<m>` (30), `_CentralMoment_*`, `_SpatialMoment_*`, `_NormalizedMoment_*`, `_HuMoment_*`, `_InertiaTensor*` | advanced shape features | - | *(source)* CellProfiler definitions |
  | `Intensity_<Mean/Median/Integrated/Std/Min/Max/MAD/Lower-/UpperQuartile>Intensity_Channel<n>` | intensity statistics in the object | rescaled 0-1 (integrated: sum) | per measured channel |
  | `Intensity_*IntensityEdge_Channel<n>` | the same on the object's edge pixels | rescaled | |
  | `Intensity_MassDisplacement_Channel<n>` | distance centre of mass - centre | px | |
  | `Location_Center_X/Y`, `Location_CenterMassIntensity_X/Y/Z_Channel<n>`, `Location_MaxIntensity_X/Y/Z_Channel<n>` | positions | px | Z is 0 |
  | `Number_Object_Number` | = ObjectNumber | - | |
  | `Parent_Cells` | number of the cell containing the nucleus | - | 0: in no cell |
  | `Distance_Centroid_Cells`, `Distance_Minimum_Cells` | nucleus centroid to the parent cell's centroid / to its edge | px | RelateObjects |
- **Observed in the test run:** 12 rows (2 images x 6), header
  `ImageNumber,ObjectNumber,AreaShape_Area,...`, first row: `ImageNumber 1, ObjectNumber 1,
  AreaShape_Area 253, AreaShape_Perimeter 57.94, Intensity_MeanIntensity_Channel1 0.01523,
  Location_Center_X 39, Location_Center_Y 65, Parent_Cells 1`. Identical to the reference run of
  the original container.
- **Caveats:** objects touching the border are kept; a nucleus outside every cell has
  `Parent_Cells` 0 and NaN distances.
- **Sources:** `biaflows/FullMeasurementsNucleiCell.cppipe`; CellProfiler 4.2 manual
  (MeasureObjectSizeShape, MeasureObjectIntensity, RelateObjects).

### Cells — `Cells.csv` (CSV)
- **Content:** one row per cell (object of the cell mask) per image.
- **Columns** (354 with 3 channels): the same AreaShape, Intensity and Location groups as Nuclei,
  plus

  | column | meaning | unit | notes |
  |---|---|---|---|
  | `Children_Nuclei_Count` | nuclei whose parent is this cell | count | |
  | `Children_Cytoplasm_Count` | its cytoplasm objects | count | 1 (0 if the cell is all nucleus) |
  | `Mean_Nuclei_<measurement>` (176) | mean of each Nuclei measurement over the cell's nuclei | as the measurement | NaN without nuclei |
- **Observed:** 12 rows; first row `ObjectNumber 1, AreaShape_Area 685, Children_Nuclei_Count 1,
  Intensity_MeanIntensity_Channel1 0.005753`. Identical to the reference run.

### Cytoplasm — `Cytoplasm.csv` (CSV)
- **Content:** one row per cytoplasm object (cell minus nuclei), numbered like its cell.
- **Columns** (177): AreaShape, Intensity and Location groups as above, `Number_Object_Number`,
  `Parent_Cells` (= ObjectNumber).
- **Observed:** 12 rows; first row `AreaShape_Area 432` (= 685 - 253), `Intensity_MeanIntensity_Channel1
  0.000200` (background between nuclei). Identical to the reference run.

### Image — `Image.csv` (CSV)
- **Content:** one row per image set.
- **Columns** (771): `ImageNumber`; `Count_Nuclei`, `Count_Cells`, `Count_Cytoplasm`;
  `Mean_<Object>_<measurement>` (per-image mean of every object measurement); `FileName_OG`,
  `PathName_OG`, `URL_OG` (the image), `ObjectsFileName_Nuclei/Cells`, ... (the masks);
  `Metadata_*` read from the image file header (SizeX/Y/C/Z, ...); `Height_*`, `Width_*`,
  `Scaling_OG`, `MD5Digest_*`, `Series_*`, `Frame_*`, `ExecutionTime_<module>`,
  `ModuleError_<module>`, `Group_*`, `ImageSet_ImageSet` (encoded file list).
- **Observed:** 2 rows, `Count_Nuclei` 6 and 6, `Scaling_OG` 65535. Equal to the reference run
  except the run-dependent columns (`ExecutionTime_*`, paths, URLs, file names, MD5 digests,
  `ImageSet_ImageSet`).
- **Caveats:** `FileName_OG` and the paths are those inside the container: a multi-channel image is
  given to CellProfiler as `<image name>.tif` (rewritten as a plain, channel-interleaved TIFF by
  `wrapper.py`), a mask as `<mask name>.tif` (seen: `synthetic_0.tif`, `synthetic_0_Nuclei_Mask.tif`,
  also for OME-Zarr input); match them to the input images by name without the extension.

### Experiment — `Experiment.csv` (CSV, key/value)
- **Content:** `Key,Value` rows: `CellProfiler_Version` (4.2.6), `ChannelType_*`, `Pipeline_Pipeline`
  (the whole pipeline text), `Run_Timestamp`, `Metadata_Tags`, `ImageSet_Zip_Dictionary`.

### The pipeline that ran — `FullMeasurementsNucleiCell_<timestamp>.cppipe` (text)
- The CellProfiler pipeline with this run's mask suffixes and channels filled in (timestamp in ms);
  open it in CellProfiler 4.2.6 to repeat the analysis.

### All tables
- First row `# header l,l,d,...`: OMERO.table column types (`l` integer, `d` float, `s` text,
  `b` boolean), inferred by the original wrapper from the first 10 data rows; skip it when reading
  (`skiprows=1`). Missing values are `NaN`.

## Structure of the output folder

Test run (input: 2 images, each with its nuclei and cell mask, as OME-Zarr):

```
out/
├── Nuclei.csv                                   one row per nucleus, all images
├── Cells.csv                                    one row per cell
├── Cytoplasm.csv                                one row per cytoplasm (cell minus nuclei)
├── Image.csv                                    one row per image (counts, per-image means)
├── Experiment.csv                               run metadata (key, value)
├── FullMeasurementsNucleiCell_1797356607479.cppipe   the pipeline that ran
├── ro-crate-metadata.json                       RO-Crate: run, workflow, input, outputs
├── ro-crate-preview.html  (+ ro-crate-preview_files/)
├── README.md                                    what the folder is (written with the RO-Crate)
├── config.yaml                                  the workflow spec
└── parameters.yaml                              this run's values
```

More images add rows to the same tables (not more files); more measured channels add
`_Channel<n>` columns. `OUTPUT_FORMAT` changes nothing (no images are written). With
`ZIP_OUTPUT=true` the folder holds only `Measurements-Nuclei-CellProfiler.zip`.

## How the outputs fit together

- **Image <-> objects:** `ImageNumber` in every object table is the row of `Image.csv` with the same
  `ImageNumber`; `FileName_OG` there names the image (see the Image caveat: compare names without
  extension). Image sets follow the sorted file names of the input folder.
- **Nucleus -> cell:** `Nuclei.Parent_Cells` = `Cells.ObjectNumber` (within one `ImageNumber`);
  `Cells.Children_Nuclei_Count` counts them, `Cells.Mean_Nuclei_*` averages them.
- **Cytoplasm <-> cell:** `Cytoplasm.ObjectNumber` = `Cytoplasm.Parent_Cells` = `Cells.ObjectNumber` (1:1).
- **Objects <-> masks:** objects are the masks' labels, so `ObjectNumber` maps to the label value in
  `<image><suffix>` (test masks numbered 1..n); `Location_Center_X/Y` are pixel column/row in that mask
  and in the image.
- **OMERO:** the Slurm client turns each `.csv` into an OMERO table (using the `# header` types) when
  chosen; the `.cppipe`, `config.yaml`, `parameters.yaml`, `README.md` and RO-Crate files are only
  attached with "attach file outputs". No images are imported (none are written).

## Loading everything for analysis

Tested on the test run's output folder (Python 3.12.13, pandas 3.1.2), giving Image (2 x 771),
Nuclei (12 x 180), Cells (12 x 355), Cytoplasm (12 x 178) and per_cell (12 x 528):

```python
from pathlib import Path

import pandas as pd


def read_table(path):
    """A CellProfiler table of this workflow; its first row ('# header l,d,s,...') holds OMERO.table column types."""
    with open(path, encoding="utf-8") as handle:
        skip = 1 if handle.readline().startswith("# header") else 0
    return pd.read_csv(path, skiprows=skip)


def load_outputs(output):
    """The tables of one run: {"Image", "Nuclei", "Cells", "Cytoplasm": DataFrame, "per_cell": DataFrame}.

    Every object table gets an "Image" column (the image's file name, from Image.csv). "per_cell" is one
    row per cell: its Cells.csv measurements, its cytoplasm's (prefixed "Cytoplasm_") and its number of
    nuclei; nuclei join to cells on (ImageNumber, Parent_Cells) = (ImageNumber, ObjectNumber).
    """
    output = Path(output)
    tables = {name: read_table(output / f"{name}.csv") for name in ("Image", "Nuclei", "Cells", "Cytoplasm")}
    names = tables["Image"].set_index("ImageNumber")["FileName_OG"]
    for name in ("Nuclei", "Cells", "Cytoplasm"):
        table = tables[name]
        tables[name] = pd.concat([table.iloc[:, :1], table["ImageNumber"].map(names).rename("Image"), table.iloc[:, 1:]], axis=1)
    cytoplasm = tables["Cytoplasm"].drop(columns=["Image", "ObjectNumber", "Number_Object_Number"])
    cytoplasm = cytoplasm.rename(columns=lambda c: c if c in ("ImageNumber", "Parent_Cells") else f"Cytoplasm_{c}")
    per_cell = tables["Cells"].merge(cytoplasm, how="left", left_on=["ImageNumber", "ObjectNumber"],
                                     right_on=["ImageNumber", "Parent_Cells"]).drop(columns="Parent_Cells")
    tables["per_cell"] = per_cell
    return tables
```

```python
tables = load_outputs("out")
tables["per_cell"].groupby("Image")[["AreaShape_Area", "Cytoplasm_AreaShape_Area", "Intensity_MeanIntensity_Channel1"]].mean()
```

The notebook `notebooks/read-outputs.ipynb` does all of this for a run's output folder:
provenance, the folder tree, every image (OME-Zarr 0.4, 0.5 and 0.6, TIFF) and table, a first
look, and this loader with an example analysis. Start from it for post-processing.

## The rest of the folder: provenance

The output folder is a [Workflow RO-Crate](https://w3id.org/workflowhub/workflow-ro-crate/):

| File | What it holds |
|---|---|
| `ro-crate-metadata.json` | JSON-LD: the run (`#run`, a `CreateAction` with name, start and end time), the workflow (`config.yaml`, `mainEntity`, language Bilayers), the software (container image and version), the input (by file URI, not copied, unless `RO_CRATE_INPUT=copy`) and every output, with EDAM formats |
| `config.yaml` | the bilayers spec of the workflow version that ran: inputs, outputs, parameters with defaults, tool command, citations |
| `parameters.yaml` | the values this run used, every parameter (defaults included), grouped by the config's `section_id`s; BIAFLOWS-style extras under `extra` |
| `ro-crate-preview.html` (+ `ro-crate-preview_files/`) | a human-readable view of the crate (open in a browser) |

With `ZIP_OUTPUT=true` the folder holds only `<algorithm_folder_name>.zip` (stored, not
compressed) with all of the above inside; unzip it first.

To answer "how was this made": the image and version are in `ro-crate-metadata.json` (the
software) and `config.yaml` (`docker_image`); the values in `parameters.yaml`; the tool and its
citation in `config.yaml` (`citations`) and the repository `README.md`.

```python
import json, yaml
crate = json.load(open("out/ro-crate-metadata.json"))
graph = {e["@id"]: e for e in crate["@graph"]}
run = graph["#run"]            # CreateAction: instrument (workflow), object (input), result (outputs)
params = yaml.safe_load(open("out/parameters.yaml"))
```

## Loading the images

- **OME-Zarr** (`*.ome.zarr`, `*.zarr` folders), version 0.4 (Zarr v2), 0.5 or 0.6 (Zarr v3,
  metadata under `ome` in `zarr.json`; `OMEZARR_VERSION` picks the one written): read with
  `zarr>=3`. The `multiscales` metadata lists the resolution levels, full resolution first by
  its `path`, e.g. `0` or `s0`. In 0.4 and 0.5 the axes are in `multiscales[].axes` and the
  pixel sizes in each dataset's `scale`. In 0.6 (RFC-5) the axes are in
  `multiscales[].coordinateSystems[].axes`, and each dataset has one transformation, a scale or
  a `sequence`, with `input`/`output`. `ome-zarr-py` does not read 0.6 yet; the notebook's
  `open_image` reads all three. Viewers: napari (`napari-ome-zarr`), Fiji (OME-Zarr reader /
  BigDataViewer).
- **TIFF / OME-TIFF**: `tifffile.imread(...)` (and `tifffile.TiffFile(...).ome_metadata`), Fiji.
- **Label images** (integer, one value per object, 0 = background): count objects with
  `len(numpy.unique(labels)) - 1`, measure them with `skimage.measure.regionprops_table`.
- Images keep the input's pixel sizes and axes where the tool keeps them; check before
  measuring in physical units.

## Checking results

- Every output listed above is present and non-empty; image outputs have the input's
  dimensions (unless the workflow changes them) and the declared format.
- Compare with expected results: `bilayers-auto compare <output folder> <expected folder>`
  (from `requirements-dev.txt`): label images by foreground Dice and object count, other
  images and CSV/TSV numbers within a relative tolerance, other files identical.
- Results that look wrong: first compare `parameters.yaml` with what was intended, and the
  image version with the one tested; then see the `update-workflow` skill.
