FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN pip install --no-cache-dir kubernetes prometheus-client

COPY shared/ shared/
COPY services/carbon_controller/ services/carbon_controller/

RUN useradd --create-home appuser
USER appuser

CMD ["python", "-m", "services.carbon_controller.controller"]
