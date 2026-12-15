# Fully qualified, so engines without short-name resolution (Podman) build it as Docker does.
# CellProfiler 4.2.6, the base image of the original workflow (Ubuntu 18.04, CellProfiler in /opt/venv, Python 3.8)
FROM docker.io/cellprofiler/cellprofiler:4.2.6

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

# >>> tool layer: install the wrapped workflow, pinned (filled in per workflow)
# The original BIAFLOWS wrapper's dependencies (Cytomine client, BIAFLOWS utilities), pinned to the
# versions of the published original image, in CellProfiler's environment as in the original Dockerfile
COPY requirements-tool.txt /app/biaflows/requirements-tool.txt
RUN python -m pip install --no-deps -r /app/biaflows/requirements-tool.txt
# W_Measurements-Nuclei-CellProfiler v1.0.1, unchanged; its wrapper reads the pipeline from /app
COPY biaflows/wrapper.py /app/biaflows/wrapper.py
COPY biaflows/FullMeasurementsNucleiCell.cppipe /app/FullMeasurementsNucleiCell.cppipe
# <<< tool layer

# --- bilayers layer: spec parsing, OME-Zarr conversion, RO-Crate ---
# CellProfiler's image has Python 3.8: bilayers_auto gets its own Python 3.12 environment. Its base
# has glibc 2.27, so only wheels that run on it are installed (see bilayers-overrides.txt).
ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python
COPY bilayers-overrides.txt /opt/bilayers-overrides.txt
# Resolved with wheels only (the template and bilayers-schema, pure Python from git, are then built).
RUN python -m pip install uv==0.11.6 && uv venv /opt/bilayers --python 3.12 \
    && echo "bilayers-auto-container @ git+https://github.com/NL-BioImaging/bilayers-auto-container.git@v0.2.0" \
       | uv pip compile --no-cache --python /opt/bilayers/bin/python --only-binary :all: --override /opt/bilayers-overrides.txt \
         -o /opt/bilayers-requirements.txt - \
    && uv pip install --no-cache --python /opt/bilayers/bin/python --no-deps -r /opt/bilayers-requirements.txt \
    && chmod -R a+rX /opt/bilayers /opt/uv-python

# folder (in the build context) holding this workflow's config.yaml
ARG WORKFLOW_DIR=.
COPY ${WORKFLOW_DIR}/config.yaml wrapper.py /app/
# The BIAFLOWS wrapper reads its parameters from a descriptor (BiaflowsJob); generated from config.yaml,
# inside the image only (a descriptor.json in the repository would make the Slurm client ignore config.yaml)
RUN /opt/bilayers/bin/bilayers-auto to-biaflows /app/config.yaml -o /app/biaflows/descriptor.json
RUN mkdir -p /data/in /data/out
WORKDIR /app
LABEL org.opencontainers.image.title="bilayers_Measurements-Nuclei-CellProfiler" \
      org.opencontainers.image.description="bilayers workflow container for Measurements-Nuclei-CellProfiler (CellProfiler 4.2.6), generated using bilayers-auto-container (https://github.com/NL-BioImaging/bilayers-auto-container)" \
      org.opencontainers.image.source="https://github.com/Cellular-Imaging-Amsterdam-UMC/bilayers_Measurements-Nuclei-CellProfiler" \
      org.opencontainers.image.licenses="Apache-2.0 AND BSD-3-Clause"
ENTRYPOINT ["/opt/bilayers/bin/python", "/app/wrapper.py"]
