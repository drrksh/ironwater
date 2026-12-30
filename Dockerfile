# Compiles the engine once, then runs the server without a compiler in the image.
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/deps -r requirements.txt
COPY engine engine
COPY bots bots
COPY data data
COPY tools tools
COPY server server
COPY web/dist web/dist
RUN PYTHONPATH=/deps/lib/python3.12/site-packages python engine/build.py

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /deps /usr/local
COPY --from=build /app /app
WORKDIR /app
# Games save themselves here. The rest of /app stays read-only for the server.
RUN useradd --system --uid 10001 iw && mkdir saves && chown iw saves
USER iw
EXPOSE 3000
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "3000", "--log-level", "warning"]
