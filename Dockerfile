FROM python:3.13-slim

WORKDIR /app

# Install system dependencies (git needed for version info)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN pip install --no-cache-dir poetry==1.8.3

# Copy Poetry configuration
COPY pyproject.toml ./

# Configure Poetry to not create virtual env in container
RUN poetry config virtualenvs.create false

# Generate lock file and install dependencies
RUN poetry lock --no-update && \
    poetry install --no-interaction --no-ansi --no-root

# Copy application code
COPY . .

# Copy local Azure credentials for testing (from build context)
#COPY .azure-creds /root/.azure

# Create rules directory if it doesn't exist
RUN mkdir -p /app/rules/spring

# Expose ports
# Port 8000: REST API server
# Port 8001: MCP server
EXPOSE 8000 8000
EXPOSE 8001 8001

# Default command (can be overridden)
CMD ["python", "main.py"]
