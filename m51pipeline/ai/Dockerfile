# M51 AI tail — dedicated, reproducible env for the optional decon/denoise/star-removal pass.
#
# Spike finding (SPIKE.md): NONE of these tools use the GPU on this box. onnxruntime's CUDA EP
# needs CUDA 12 / cuDNN 9; the RTX 5080 box is CUDA 13, so all three run on the CPU execution
# provider — fast enough for our 1-2 MP frames. So this is a LEAN CPU image, not a CUDA base:
# no 20 GB nvcr pytorch image hauled in to run code that never touches the GPU.
#
# Build (on the box; bppc is in the docker group):
#   docker build -t m51-ai:cpu-2.5.1 m51pipeline/ai
#
# Contents:
#   - GraXpert (pip, onnxruntime)        -> decon (deconv-obj) + denoise (denoising), LINEAR FITS
#   - StarNet2 2.5.1 ORT CLI (vendored)  -> starless, STRETCHED PNG/TIFF  (pinned by SHA-256)
#   - run.py                             -> single dispatch entry: --op {decon,denoise,starless}
FROM python:3.11-slim

# GraXpert/onnxruntime/opencv runtime libs (headless: no display, but Qt/cv2 link these .so's).
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0 libgomp1 curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Python tools. onnxruntime (CPU build) is the shared inference backend; astropy for FITS I/O
# in run.py's siblings. Versions captured from the spike for reproducible reruns.
RUN pip install --no-cache-dir \
        "graxpert==3.2.0a2" \
        "onnxruntime==1.26.0" \
        "astropy==7.2.0" \
        "numpy==2.2.6"

# Vendor the self-contained StarNet2 ORT CLI (bundles its own onnxruntime + opencv + weights).
# Pinned version + SHA-256 so a rebuild can't silently swap the model.
ARG SN_URL=https://download.starnetastro.com/starnet2_linux_2.5.1-0205_ORT_x64_cli.zip
ARG SN_SHA=9330a1b118c45f96f26efd0e3e49cb3115091851847512cf27af24c880ee7ccd
RUN curl -sL -o /tmp/sn.zip "$SN_URL" \
    && echo "$SN_SHA  /tmp/sn.zip" | sha256sum -c - \
    && unzip -q /tmp/sn.zip -d /opt \
    && mv /opt/starnet2_linux_2.5.1-0205_ORT_x64_cli /opt/starnet2 \
    && rm /tmp/sn.zip
# StarNet2's bundled libs (libonnxruntime, libopencv_*) live in /opt/starnet2/lib.
ENV LD_LIBRARY_PATH=/opt/starnet2/lib
ENV STARNET_BIN=/opt/starnet2/starnet2

COPY run.py /opt/m51ai/run.py
WORKDIR /work
ENTRYPOINT ["python", "/opt/m51ai/run.py"]
