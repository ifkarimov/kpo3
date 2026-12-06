FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common common
COPY store store
CMD ["python", "-m", "uvicorn", "store.main:app", "--host", "0.0.0.0", "--port", "8000"]
