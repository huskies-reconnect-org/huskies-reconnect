# Huskies Reconnect API as a container, for AWS Lightsail (docs/aws-deploy.md).
# Render still builds from requirements.txt directly and ignores this file.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

# Don't run as root inside the container.
RUN useradd --create-home --uid 10001 api
USER api

# Which commit is running; /health/ready reports it. Set by the deploy workflow.
ARG GIT_COMMIT=unknown
ENV GIT_COMMIT=$GIT_COMMIT

EXPOSE 8000
# Lightsail terminates HTTPS in front of the container, so trust its forwarded headers.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
