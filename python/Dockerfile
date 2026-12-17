FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OPEN_ADMIN_DATA_DIR=/data \
    OPEN_ADMIN_HOST=0.0.0.0 \
    OPEN_ADMIN_PORT=8888 \
    TZ=Asia/Shanghai

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir '.[mysql,s3]'

VOLUME ["/data"]
EXPOSE 8888

CMD ["open-admin", "serve"]
