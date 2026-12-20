# Only the verified, noindex static release is retained in the final image.
# No runtime command, server, credentials or repository files are published.
FROM python:3.12-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY site/ site/
COPY web/engine/ web/engine/
COPY data/v2/ data/v2/
RUN python site/build_railway_preview.py

FROM scratch AS static-release
WORKDIR /app
COPY --from=build /src/dist/ /app/dist/
