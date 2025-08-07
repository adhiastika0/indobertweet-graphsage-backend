# 🛡️ Antijudol API - YouTube Comment Moderation

API komprehensif untuk moderasi dan analisis komentar YouTube menggunakan AI/ML dan graph neural networks.

## 🚀 Fitur Utama

- **🤖 AI Judol Detection** - Prediksi promosi judol menggunakan BERT + GraphSAGE
- **📥 YouTube Scraping** - Ekstraksi komentar dari video YouTube
- **🗑️ Comment Moderation** - Delete komentar yang tidak pantas
- **🚫 User Banning** - Ban author yang melanggar aturan

## 🔧 Tech Stack

- **FastAPI** - Web framework
- **BERT** (IndoBERTweet) - Semantic embedding
- **GraphSAGE** - Graph neural network
- **YouTube Data API v3** - Comment moderation
- **PyTorch** - Deep learning dengan CUDA support

## 📋 Prerequisites

### System Requirements

- Python 3.10+
- CUDA 12.4+ (untuk GPU support)
- RAM minimal 8GB (16GB recommended)
- Storage minimal 5GB

### API Keys

- **YouTube Data API v3** key
- **Google Cloud Storage** credentials (optional, untuk model dari cloud)

## 🛠️ Installation & Setup

### 1. Clone Repository

```bash
git clone <repository-url>
cd antijudol-api
```

### 2. Setup Python Environment

```bash
# Buat virtual environment
python -m venv .venv

# Aktifkan virtual environment
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
# Install semua dependencies
pip install -r requirements.txt
```

### 4. Setup Environment Variables

Buat file `.env` di root directory:

```env
# YouTube API Configuration
YOUTUBE_API_KEY="your_youtube_api_key_here"

# Application Settings
DEBUG=True

# Google Cloud Storage (Optional - jika menggunakan model dari cloud)
GOOGLE_APPLICATION_CREDENTIALS="path/to/service-account.json"
```

### 5. Download Model Files

Ada 2 opsi untuk model files:

#### Opsi A: Local Model (Recommended untuk development)

1. Download model files dan simpan di folder `model-bert/`:

   ```
   model-bert/
   ├── config.json
   ├── model.safetensors
   ├── tokenizer.json
   ├── tokenizer_config.json
   └── vocab.txt
   ```

2. Pastikan file `scaler_minmax.pkl` dan `best_graphsage_model_V2.pt` ada di root directory

#### Opsi B: Google Cloud Storage (Untuk production)

1. Setup Google Cloud credentials
2. Model akan otomatis didownload dari `gs://antijudol-storage/model-bert`

### 6. Verify Installation

```bash
# Test apakah semua dependencies terinstall
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}')"
```

## 🚀 Running the Application

### Development Mode

```bash
# Jalankan dengan hot reload
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Production Mode

```bash
# Jalankan tanpa reload
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

### Docker (Recommended untuk production)

```bash
# Build Docker image
docker build -t antijudol-api .

# Run container dengan GPU support
docker run --gpus all -p 8080:8080 -v $(pwd)/.env:/antijudol-api/.env antijudol-api
```

## 📚 API Documentation

Setelah aplikasi berjalan, akses dokumentasi di:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 🔑 API Usage Examples

### 1. Health Check

```bash
curl http://localhost:8000/health
```

### 2. Predict Judol Comments

```bash
curl -X POST "http://localhost:8000/predict" \
  -H "Content-Type: application/json" \
  -d '{
    "instance": [
      {
        "account_age_gap_days": 7,
        "comment": "Lancar dong ini nanti main di 𝗥𝗜𝗔𝗡𝗚𝟰𝗗",
        "comment_id": "Ugz3nZDIh-hf7ryU0s14AaABAg",
        "like_count": 0,
        "channel_id": "UCciC3MiEk502gXtzooDY9LQ",
        "comment_published_at": "2025-06-28T00:53:55Z",
        "video_id": "LYXkqlbRJZo"
      }
    ]
  }'
```

### 3. Scrape YouTube Comments

```bash
curl "http://localhost:8000/comment?video_id=dQw4w9WgXcQ&max_results=100"
```

### 4. Delete Comments (Requires OAuth)

```bash
curl -X POST "http://localhost:8000/moderate/delete" \
  -H "Authorization: Bearer your_oauth_token" \
  -H "Content-Type: application/json" \
  -d '{
    "comment_ids": ["comment_id_1", "comment_id_2"],
    "ban_author": false
  }'
```

## 🔧 Configuration

### Model Configuration

- **BERT Model**: IndoBERTweet base uncased
- **GraphSAGE**: Custom implementation untuk spam detection
- **Batch Size**: 16 (dapat disesuaikan berdasarkan GPU memory)
- **Max Length**: 128 tokens

### API Rate Limits

- **Prediction**: Unlimited
- **Scraping**: 50 pages per request (~5000 comments)
- **Moderation**: 500 comments per request

## 📂 Project Structure

```
antijudol-api/
├── services/
│   ├── preprocess.py      # AI/ML prediction logic
│   ├── comment.py         # YouTube scraping
│   └── moderation.py      # Comment moderation
├── model-bert/            # BERT model files
├── main.py               # FastAPI application
├── requirements.txt      # Python dependencies
├── Dockerfile           # Docker configuration
├── .env                 # Environment variables
└── README.md           # This file
```

## 🐛 Troubleshooting

### Common Issues

#### 1. CUDA Not Available

```bash
# Check CUDA installation
nvidia-smi
python -c "import torch; print(torch.cuda.is_available())"
```

#### 2. Model Files Missing

```bash
# Verify model files exist
ls -la model-bert/
ls -la scaler_minmax.pkl best_graphsage_model_V2.pt
```

#### 3. YouTube API Quota Exceeded

- Check API key validity
- Monitor quota usage di Google Cloud Console
- Implement retry logic dengan exponential backoff

#### 4. Memory Issues

```bash
# Monitor memory usage
htop
# Reduce batch size in preprocess.py
```

### Debug Mode

Set `DEBUG=True` di `.env` untuk verbose logging:

```env
DEBUG=True
```

## 🚢 Deployment

### Google Cloud Platform (Vertex AI)

1. Build Docker image dengan GPU support
2. Push ke Google Container Registry
3. Deploy ke Vertex AI Endpoints

### AWS (EC2 dengan GPU)

1. Gunakan AMI dengan CUDA pre-installed
2. Setup Docker dengan nvidia-docker2
3. Configure load balancer

### Azure (Container Instances)

1. Enable GPU support
2. Configure container scaling
3. Setup monitoring

## 📊 Performance Optimization

### GPU Optimization

- Gunakan mixed precision training
- Optimize batch size berdasarkan GPU memory
- Enable CUDA memory caching

### API Optimization

- Implement response caching
- Use connection pooling
- Enable gzip compression

### Memory Management

```python
# Clear GPU cache setelah prediction
torch.cuda.empty_cache()
```

## 🔒 Security

### API Security

- Implement rate limiting
- Validate all input data
- Use HTTPS dalam production
- Secure API key storage

### OAuth 2.0 Setup

1. Create OAuth app di Google Cloud Console
2. Configure scopes: `https://www.googleapis.com/auth/youtube.force-ssl`
3. Handle token refresh

## 📈 Monitoring & Logging

### Application Metrics

- Response time per endpoint
- GPU utilization
- Memory usage
- Error rates

### Logging Configuration

```python
import logging
logging.basicConfig(level=logging.INFO)
```

## 🤝 Contributing

1. Fork repository
2. Create feature branch
3. Commit changes
4. Push ke branch
5. Create Pull Request

## 📝 License

MIT License - lihat file LICENSE untuk detail.

## 📞 Support

- **Email**: support@antijudol.com
- **Documentation**: `/docs` atau `/redoc`
- **Issues**: GitHub Issues

## 🔄 Changelog

### v2.1.0

- Added GraphSAGE integration
- Improved GPU utilization
- Enhanced error handling
- Docker optimization

### v2.0.0

- FastAPI migration
- BERT model integration
- Batch processing support
- OAuth 2.0 authentication

---

**Happy coding! 🚀**
