# ==============================================================================
# STAGE 1: Builder
# ==============================================================================
FROM python:3.12-slim AS builder

WORKDIR /build

# Install system compilation dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Pre-download ML models so they are cached in /root
ENV PATH=/root/.local/bin:$PATH
RUN python -c "import easyocr; easyocr.Reader(['en'], gpu=False)"
RUN python -c "from transformers import pipeline; pipeline('object-detection', model='facebook/detr-resnet-50'); pipeline('image-text-to-text', model='Salesforce/blip-image-captioning-base')"

# Verify that /root/.local exists after installation
RUN test -d /root/.local

# ==============================================================================
# STAGE 2: Runner
# ==============================================================================
FROM python:3.12-slim AS runner

WORKDIR /app

# Install runtime dependencies only (including libmagic1 for python-magic)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages and cached models from builder stage
COPY --from=builder /root/.local /root/.local
COPY --from=builder /root/.EasyOCR /root/.EasyOCR
COPY --from=builder /root/.cache /root/.cache
ENV PATH=/root/.local/bin:$PATH

# Verify that /root/.local exists in the runner stage
RUN test -d /root/.local

# Copy project files
COPY . .

# Set environment paths and permissions
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

# Expose uvicorn running app.main:app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
