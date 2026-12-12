# Synthetic CPU smoke check for InkDetectorOptimized. The NVIDIA base and
# locked research dependencies make this a large build (allow at least
# 60 GB based on the incomplete September 2026 build). A GPU is optional.
# This image includes the installed model package, without the research
# scripts, data or trained weights. The full image build is unverified.
FROM nvcr.io/nvidia/pytorch:24.03-py3

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency management
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

COPY pyproject.toml uv.lock .python-version README.md LICENSE ./
COPY vesuvius_model.py scroll_augmentations.py ./
COPY src/vesuvius_autoresearch/ ./src/vesuvius_autoresearch/
COPY volume_cartographer_wrapper/ ./volume_cartographer_wrapper/

RUN uv sync --frozen --no-dev
CMD ["/app/.venv/bin/python", "vesuvius_model.py"]
