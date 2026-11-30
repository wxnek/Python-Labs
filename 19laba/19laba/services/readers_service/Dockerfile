FROM python:3.12-slim
WORKDIR /app
COPY services/readers_service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY common /app/common
COPY services/readers_service /app/service
ENV PYTHONPATH=/app
EXPOSE 8001
CMD ["uvicorn", "service.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
