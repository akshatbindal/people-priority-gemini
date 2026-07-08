FROM python:3.12-slim

# Install essential system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy dependency definition and readme required by build backend
COPY pyproject.toml README.md ./

# Install dependencies in the system environment
RUN pip install --no-cache-dir .

# Copy source codebase
COPY src/ ./src/

# Expose port
EXPOSE 8000

# Start the uvicorn web server
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
