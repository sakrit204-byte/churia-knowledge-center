# ============================================================
# BRCRN Knowledge Center — Backend Dockerfile
# Multi-stage build for minimal production image
# ============================================================

# ── Stage 1: Builder ─────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libmagic1 \
    libmagic-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies into /install
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: Production ───────────────────────────────────────
FROM python:3.11-slim AS production

# Security: run as non-root user (with a writable home for Chromium)
RUN groupadd -r brcrn && useradd -r -g brcrn -m -d /home/brcrn brcrn

WORKDIR /app

# Runtime dependencies:
#   libmagic1            — python-magic (MIME sniffing)
#   curl                 — healthcheck
#   chromium + driver    — Selenium headless rendering of lazy-loaded pages
#   fonts-liberation     — basic fonts so Chromium renders/paginates correctly
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    curl \
    chromium \
    chromium-driver \
    fonts-liberation \
    tesseract-ocr \
    tesseract-ocr-nep \
    && rm -rf /var/lib/apt/lists/*

# Tell the importer where the browser/driver live, and give Chromium a writable
# HOME (it runs as the non-root "brcrn" user).
ENV CHROME_BINARY_PATH=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver \
    HOME=/home/brcrn

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application source
COPY --chown=brcrn:brcrn app/ ./app/

# Create local storage directories and set correct ownership
RUN mkdir -p storage/documents storage/thumbnails && chown -R brcrn:brcrn storage

# Switch to non-root user
USER brcrn

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

EXPOSE 8000

# Run with uvicorn — 4 workers for production
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--loop", "uvloop", \
     "--http", "httptools", \
     "--no-access-log"]
