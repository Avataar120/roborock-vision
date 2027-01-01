FROM python:3.12-slim

RUN pip install --no-cache-dir "onnxruntime==1.20.1" "numpy==2.1.3" "Pillow==11.0.0"

# Both models are published under the Apache 2.0 licence. The build stops if a file changed.
COPY download.py /app/download.py
RUN python3 /app/download.py /app/models

COPY app.py /app/app.py
WORKDIR /app
CMD ["python3", "-u", "/app/app.py"]
