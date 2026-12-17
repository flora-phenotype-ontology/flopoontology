# Plant traits from an uploaded image (service.py), for the atlas page /vision/.
FROM python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY flopovision.py service.py page.html /app/
COPY examples /app/examples
WORKDIR /app
ENV HF_HOME=/cache PYTHONUNBUFFERED=1
CMD ["uvicorn", "service:app", "--host", "127.0.0.1", "--port", "8790", "--workers", "1"]
