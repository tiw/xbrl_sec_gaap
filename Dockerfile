# Multi-stage build for taxonomy knowledge base
FROM python:3.11-slim as builder

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libxml2-dev \
    libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY pyproject.toml .
RUN pip install --no-cache-dir build && \
    pip install --no-cache-dir .

# Production stage
FROM python:3.11-slim as production

# Create non-root user
RUN groupadd -r taxonomy && useradd -r -g taxonomy taxonomy

# Set working directory
WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    libxml2 \
    libxslt1.1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy application from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY taxonomy_kb/ ./taxonomy_kb/
COPY knowledge_base/ ./knowledge_base/
COPY *.py ./

# Create necessary directories
RUN mkdir -p /app/data /app/logs /app/backups && \
    chown -R taxonomy:taxonomy /app

# Switch to non-root user
USER taxonomy

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Expose port
EXPOSE 8000

# Default command
CMD ["python", "-m", "uvicorn", "taxonomy_kb.api.app:app", "--host", "0.0.0.0", "--port", "8000"]