FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1

# Libraries come first, so a code change does not download them again.
COPY pyproject.toml ./
COPY store_api/__init__.py ./store_api/
RUN pip install --no-cache-dir . && useradd --system app

COPY store_api ./store_api
USER app
CMD ["uvicorn", "store_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
