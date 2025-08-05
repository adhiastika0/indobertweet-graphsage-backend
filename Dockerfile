# Gunakan base image dari NVIDIA yang sudah menyertakan CUDA Toolkit
FROM nvidia/cuda:12.4.1-base-ubuntu22.04

# Set environment variables agar tidak ada prompt interaktif saat instalasi
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install Python 3.10 dan pip
RUN apt-get update && \
    apt-get install -y python3.10 python3-pip && \
    rm -rf /var/lib/apt/lists/*

# Buat symlink agar 'python' menunjuk ke 'python3.10'
RUN ln -s /usr/bin/python3.10 /usr/bin/python

WORKDIR /antijudol-api

# Salin requirements.txt terlebih dahulu untuk caching layer
COPY requirements.txt requirements.txt

# Install dependencies
# Perhatikan: torch+cu126 di requirements.txt akan menggunakan CUDA dari base image
RUN pip3 install --no-cache-dir -r requirements.txt

COPY model-bert ./model-bert/
COPY scaler_minmax.pkl .
COPY best_graphsage_model_V2.pt .

# Salin seluruh kode aplikasi
COPY . .

# Vertex AI akan mengirim request ke port 8080 secara default
EXPOSE 8080

# Jalankan aplikasi menggunakan uvicorn.
# Vertex AI memerlukan host 0.0.0.0 dan port 8080.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]