FROM python:3.11-slim
WORKDIR /app

COPY app/ .
RUN pip install --no-cache-dir -r requirements.txt && \
    addgroup --system app && adduser --system --ingroup app app

USER app
EXPOSE 8080
CMD ["python", "server.py"]
