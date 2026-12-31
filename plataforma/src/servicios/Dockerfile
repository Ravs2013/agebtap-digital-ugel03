FROM astral/uv:0.11.32 AS uv

FROM python:3.12-slim-bookworm AS construccion
COPY --from=uv /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY agebatp ./agebatp
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim-bookworm
# Lector óptico para el servidor propio. En Google Cloud lo reemplaza Document AI.
RUN --mount=type=tmpfs,target=/var/lib/apt/lists \
    apt-get update && apt-get install --yes --no-install-recommends tesseract-ocr tesseract-ocr-spa
RUN useradd --system --uid 10001 agebatp && install --directory --owner 10001 --mode 700 /datos
COPY --from=construccion /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8080
ENTRYPOINT ["agebatp"]
CMD ["mcp"]
