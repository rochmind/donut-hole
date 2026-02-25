FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy project files
COPY pyproject.toml ./
COPY alembic.ini ./
COPY alembic ./alembic/
COPY app ./app/
COPY tests ./tests/
COPY scripts ./scripts/

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e .

# Create exports directory
RUN mkdir -p /app/exports

# Copy startup script
COPY scripts/docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

# Expose port
EXPOSE 8343

# Run migrations then start application
ENTRYPOINT ["/app/docker-entrypoint.sh"]
