FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/models

WORKDIR /app

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY services/qa_service/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY shared/ shared/
COPY services/qa_service/ services/qa_service/
COPY services/carbon_controller/ services/carbon_controller/

RUN useradd --create-home appuser
USER appuser

EXPOSE 8001
CMD ["uvicorn", "services.qa_service.main:app", "--host", "0.0.0.0", "--port", "8001"]
