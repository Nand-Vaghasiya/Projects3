FROM python:3.12-slim
WORKDIR /opt/desk
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 WORK_HOME=/workspace OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr tesseract-ocr-eng fonts-dejavu-core poppler-utils && rm -rf /var/lib/apt/lists/*
COPY requirements.txt models.txt ./
ARG EXTRAS=0
RUN pip install --no-cache-dir -r requirements.txt && if [ "$EXTRAS" = "1" ]; then pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r models.txt; fi
COPY . .
RUN useradd --create-home reviewer && mkdir /workspace && chown reviewer /workspace
USER reviewer
EXPOSE 8000
CMD ["python","-m","uvicorn","valveloom.app:app","--host","0.0.0.0"]
