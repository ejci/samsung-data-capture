FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY samsung_capture/ ./samsung_capture/
ENV PYTHONUNBUFFERED=1
USER nobody
CMD ["python", "-m", "samsung_capture"]
