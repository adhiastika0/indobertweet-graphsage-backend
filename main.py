from fastapi import FastAPI, Request, Header, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from services.preprocess import preprocess_comment
from services.comment import get_comments_comprehensive  # Import fungsi dari comment.py
from services.moderation import delete_single_comment, delete_multiple_comments, ban_single_comment_author, ban_multiple_comment_authors, check_user_role
from services.report import report_comment as report_comment_workflow, batch_report_comments
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os

# Pydantic models untuk request body dengan contoh dan validasi
class PredictRequest(BaseModel):
    data: List[dict] = Field(
        ...,
        description="List data komentar YouTube untuk diprediksi judol-nya",
        example=[
            {
                "comment_id": "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
                "comment": "Video yang sangat bagus! Terima kasih",
                "account_age_gap_days": 365,
                "like_count": 5,
                "channel_id": "UCabc123",
                "video_id": "dQw4w9WgXcQ",
                "comment_published_at": "2025-01-01T10:00:00Z"
            },
            {
                "comment_id": "UgwHQsJJk2N5AApqeJl4AaABAg",
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!",
                "account_age_gap_days": 30,
                "like_count": 1,
                "channel_id": "UCdef456",
                "video_id": "dQw4w9WgXcQ",
                "comment_published_at": "2025-01-01T10:05:00Z"
            }
        ],
        min_items=1,
        max_items=1000
    )

# Response models untuk dokumentasi Swagger yang lebih baik
class PredictionResult(BaseModel):
    comment_id: str = Field(..., description="ID komentar yang diprediksi", example="UgxgAGqSP4xxVDRGttV4AaABAg")
    prediction: int = Field(..., description="Hasil prediksi (0=normal, 1=judol)", example=0)
    confidence: float = Field(..., description="Confidence score (0-1)", example=0.1956)
    comment: str = Field(..., description="Teks komentar asli", example="20:40 kyk ada penampakan manusia trus ilang gt")

class PredictResponse(BaseModel):
    data: List[PredictionResult] = Field(
        ...,
        description="List hasil prediksi untuk setiap komentar",
        example=[
            {
                "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                "prediction": 0,
                "confidence": 0.1956,
                "comment": "20:40 kyk ada penampakan manusia trus ilang gt"
            },
            {
                "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
                "prediction": 1,
                "confidence": 0.8044,
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!"
            }
        ]
    )

class CommentData(BaseModel):
    comment_id: str = Field(..., description="ID unik komentar YouTube", example="UgxgAGqSP4xxVDRGttV4AaABAg")
    comment: str = Field(..., description="Teks komentar", example="20:40 kyk ada penampakan manusia trus ilang gt")
    like_count: int = Field(default=0, description="Jumlah like komentar", example=5)
    username: str = Field(default="", description="Nama user yang comment", example="John Doe")
    channel_id: str = Field(default="", description="Channel ID author", example="UCabc123")
    channel_created_at: Optional[str] = Field(default="", description="Tanggal pembuatan channel", example="2020-01-01T10:00:00Z")
    channel_default_language: Optional[str] = Field(default="", description="Bahasa default channel", example="id")
    channel_country: Optional[str] = Field(default="", description="Negara channel", example="ID")
    comment_published_at: Optional[str] = Field(default="", description="Timestamp publikasi komentar", example="2025-01-01T10:00:00Z")
    account_age_gap_days: Optional[int] = Field(default=None, description="Selisih hari antara pembuatan channel dan video", example=365)
    comment_age_gap_days: Optional[int] = Field(default=None, description="Selisih hari antara upload video dan komentar", example=7)
    video_title: Optional[str] = Field(default="", description="Judul video", example="Video Tutorial YouTube")
    video_id: Optional[str] = Field(default="", description="ID video YouTube", example="dQw4w9WgXcQ")
    video_published_at: Optional[str] = Field(default="", description="Tanggal upload video", example="2024-12-25T10:00:00Z")
    comment_type: Optional[str] = Field(default="parent", description="Tipe komentar (parent/reply)", example="parent")
    parent_comment_id: Optional[str] = Field(default="", description="ID komentar parent (jika reply)", example="")
    scraping_timestamp: Optional[str] = Field(default="", description="Timestamp saat scraping", example="2025-01-01 10:00:00")
    reported_count: Optional[int] = Field(default=0, description="Total report untuk komentar ini dari Supabase", example=2)

class CommentResponse(BaseModel):
    status: str = Field(..., description="Status response", example="success")
    message: str = Field(..., description="Pesan response", example="Berhasil mengambil 150 komentar")
    video_id: Optional[str] = Field(None, description="YouTube video ID", example="dQw4w9WgXcQ")
    total_comments: Optional[int] = Field(None, description="Total komentar yang berhasil diambil", example=150)
    data: List[CommentData] = Field(
        default_factory=list, 
        description="Data komentar lengkap",
        example=[
            {
                "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                "comment": "20:40 kyk ada penampakan manusia trus ilang gt",
                "like_count": 5,
                "username": "John Doe",
                "channel_id": "UCabc123",
                "channel_created_at": "2020-01-01T10:00:00Z",
                "channel_default_language": "id",
                "channel_country": "ID",
                "comment_published_at": "2025-01-01T10:00:00Z",
                "account_age_gap_days": 365,
                "comment_age_gap_days": 7,
                "video_title": "Video Tutorial YouTube",
                "video_id": "dQw4w9WgXcQ",
                "video_published_at": "2024-12-25T10:00:00Z",
                "comment_type": "parent",
                "parent_comment_id": "",
                "scraping_timestamp": "2025-01-01 10:00:00",
                "reported_count": 100
            },
            {
                "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!",
                "like_count": 1,
                "username": "Spammer Bot",
                "channel_id": "UCdef456",
                "channel_created_at": "2024-12-01T10:00:00Z",
                "channel_default_language": "id",
                "channel_country": "ID",
                "comment_published_at": "2025-01-01T10:05:00Z",
                "account_age_gap_days": 24,
                "comment_age_gap_days": 7,
                "video_title": "Video Tutorial YouTube",
                "video_id": "dQw4w9WgXcQ",
                "video_published_at": "2024-12-25T10:00:00Z",
                "comment_type": "parent",
                "parent_comment_id": "",
                "scraping_timestamp": "2025-01-01 10:00:00",
                "reported_count": 0
            }
        ]
    )

class ModerationSuccess(BaseModel):
    comment_id: str = Field(..., description="ID komentar", example="UgxgAGqSP4xxVDRGttV4AaABAg")
    message: str = Field(..., description="Status message", example="Comment deleted successfully")
    ban_author: Optional[bool] = Field(None, description="Apakah author di-ban", example=True)

class ModerationFailed(BaseModel):
    comment_id: str = Field(..., description="ID komentar", example="UgxgAGqSP4xxVDRGttV4AaABAg")
    error: str = Field(..., description="Error message", example="Comment not found or already deleted")

class ModerationSummary(BaseModel):
    total_processed: int = Field(..., description="Total comments yang diproses", example=25)
    successful: int = Field(..., description="Jumlah berhasil", example=23)
    failed: int = Field(..., description="Jumlah gagal", example=2)
    success_rate: float = Field(..., description="Persentase keberhasilan", example=92.0)
    ban_author: Optional[bool] = Field(None, description="Apakah semua author di-ban", example=True)

class ModerationResponse(BaseModel):
    status: str = Field(..., description="Status operasi", example="completed")
    message: str = Field(..., description="Summary message", example="25 comments berhasil diproses: 23 berhasil, 2 gagal")
    summary: ModerationSummary = Field(..., description="Ringkasan operasi")
    results: dict = Field(
        ..., 
        description="Detail hasil per comment",
        example={
            "success": [
                {"comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg", "message": "Comment deleted successfully", "ban_author": True}
            ],
            "failed": [
                {"comment_id": "UgwHQsJJk2N5AApqeJl4AaABAg", "error": "Comment not found or already deleted"}
            ]
        }
    )

class ModerationRequest(BaseModel):
    comment_ids: List[str] = Field(
        ..., 
        description="List ID komentar YouTube yang akan diproses",
        example=["UgxKREZmQ3l6a0FBaVF4ODF4eHh4", "UgwHQsJJk2N5AApqeJl4AaABAg"],
        min_items=1,
        max_items=500
    )



class UserRoleResponse(BaseModel):
    status: str = Field(..., description="Status response", example="success")
    message: str = Field(..., description="Pesan hasil pengecekan", example="User adalah owner video")
    role: str = Field(..., description="Role user: owner, moderator, atau viewer", example="owner")
    user_channel_id: Optional[str] = Field(None, description="Channel ID user (dari token OAuth)", example="UCabc123")
    details: dict = Field(..., description="Detail hasil pengecekan", example={
        "ownership_check": {
            "status": "success",
            "is_owner": True,
            "user_channel_id": "UCabc123",
            "video_channel_id": "UCabc123"
        },
        "test_comment": {
            "status": "success",
            "comment_id": "UgxTemp123",
            "comment_text": "[TEMP] Testing moderation capabilities"
        },
        "moderation_test": {
            "status": "success",
            "comment_id": "UgxTemp123",
            "moderation_status": "heldForReview"
        },
        "cleanup": {
            "status": "success",
            "message": "Komentar UgxTemp123 berhasil dihapus"
        }
    })

class ReportRequest(BaseModel):
    comment_id: str = Field(..., description="ID komentar YouTube yang akan di-report", example="UgxKREZmQ3l6a0FBaVF4ODF4eHh4")
    reporter_channel_id: str = Field(..., description="Channel ID pelapor (harus unik per komentar)", example="UCabc123")

class ReportResponse(BaseModel):
    status: str = Field(..., description="Status overall report", example="success")
    comment_id: str = Field(..., description="ID komentar yang di-report", example="UgxKREZmQ3l6a0FBaVF4ODF4eHh4")
    reporter_channel_id: str = Field(..., description="Channel ID pelapor", example="UCabc123")
    duplicate: bool = Field(..., description="Apakah channel sudah pernah report komentar ini", example=False)
    youtube: dict = Field(..., description="Hasil mark as spam di YouTube", example={
        "status": "success",
        "message": "Komentar UgxKREZmQ3l6a0FBaVF4ODF4eHh4 berhasil di-mark as spam"
    })
    database: dict = Field(..., description="Hasil pencatatan di Supabase", example={
        "status": "success",
        "action": "inserted",
        "comment_id": "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
        "reported_count": 1,
        "reporter_id": ["UCabc123"],
        "duplicate": False
    })

class BatchReportRequest(BaseModel):
    comment_ids: List[str] = Field(
        ..., 
        description="List ID komentar YouTube yang akan di-report", 
        example=["UgxKREZmQ3l6a0FBaVF4ODF4eHh4", "UgwHQsJJk2N5AApqeJl4AaABAg", "UgxgAGqSP4xxVDRGttV4AaABAg"],
        min_items=1,
        max_items=100
    )
    reporter_channel_id: str = Field(..., description="Channel ID pelapor (sama untuk semua komentar)", example="UCabc123")

class BatchReportSummary(BaseModel):
    total_processed: int = Field(..., description="Total komentar yang diproses", example=3)
    successful: int = Field(..., description="Jumlah report berhasil", example=2)
    duplicates: int = Field(..., description="Jumlah duplikat (sudah pernah report)", example=1)
    failed: int = Field(..., description="Jumlah gagal", example=0)
    success_rate: float = Field(..., description="Persentase keberhasilan (%)", example=100.0)

class BatchReportResponse(BaseModel):
    status: str = Field(..., description="Status overall batch report", example="completed")
    message: str = Field(..., description="Summary message", example="Batch report selesai: 2 sukses, 1 duplikat, 0 gagal")
    reporter_channel_id: str = Field(..., description="Channel ID pelapor", example="UCabc123")
    summary: BatchReportSummary = Field(..., description="Ringkasan batch report")
    results: dict = Field(
        ..., 
        description="Detail hasil per comment",
        example={
            "success": [
                {
                    "comment_id": "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
                    "message": "Report berhasil dicatat",
                    "reported_count": 1,
                    "action": "inserted"
                },
                {
                    "comment_id": "UgwHQsJJk2N5AApqeJl4AaABAg",
                    "message": "Report berhasil dicatat",
                    "reported_count": 2,
                    "action": "updated"
                }
            ],
            "duplicates": [
                {
                    "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                    "message": "Channel sudah pernah report komentar ini",
                    "reported_count": 5
                }
            ],
            "failed": []
        }
    )

app = FastAPI(
    title="🛡️ Antijudol API - YouTube Comment Moderation",
    description="""
    ## YouTube Comment Moderation & Analysis API
    
    API komprehensif untuk moderasi dan analisis komentar YouTube menggunakan AI/ML dan graph neural networks.
    
    ### 🚀 **Fitur Utama:**
    - **🤖 AI Judol Detection** - Prediksi promosi judol menggunakan BERT + GraphSAGE
    - **📥 YouTube Scraping** - Ekstraksi komentar dari video YouTube dengan enrichment data
    - **🗑️ Comment Moderation** - Delete komentar yang tidak pantas
    - **🚫 User Banning** - Ban author yang melanggar aturan
    - **🔍 Role Detection** - Deteksi role user (owner/moderator/viewer) dengan metode aman
    - **🚩 Report System** - Sistem report komentar dengan anti-duplikasi per channel
    - **📊 Report Analytics** - Tracking jumlah report per komentar via Supabase
    
    ### 🆕 **Fitur Terbaru (v2.1.0):**
    
    #### 🚩 **Report System**
    - **Mark as Spam**: Otomatis mark komentar sebagai spam di YouTube via API
    - **Anti-Duplicate**: Satu channel hanya bisa report satu komentar sekali
    - **Report Counter**: Tracking jumlah total report per komentar di Supabase
    - **Report History**: Menyimpan daftar channel yang sudah report per komentar
    
    #### 🔍 **Enhanced Role Detection**
    - **Safe Testing**: Menggunakan test comment sendiri untuk cek moderasi capability
    - **Auto Cleanup**: Test comment otomatis dihapus setelah pengecekan
    - **Channel ID Return**: Mengembalikan user_channel_id untuk tracking
    - **Detailed Response**: Response lengkap dengan detail setiap step pengecekan
    
    #### 📊 **Enriched Comment Data**
    - **Reported Count**: Setiap komentar hasil scraping mengandung jumlah report dari Supabase
    - **Real-time Sync**: Data report tersinkronisasi real-time dengan database
    - **Batch Processing**: Efisien untuk ribuan komentar dengan chunking
    - **Fallback Safety**: Tetap berfungsi meski Supabase tidak dikonfigurasi
    
    ### 🔑 **Authentication:**
    Endpoint moderation memerlukan **OAuth 2.0 Bearer token** di header Authorization.
    
    **Format:** `Authorization: Bearer ya29.a0ARrdaM_your_token`
    
    **Required Scopes:**
    - `https://www.googleapis.com/auth/youtube` (untuk comment moderation)
    - `https://www.googleapis.com/auth/youtube.force-ssl` (untuk enhanced security)
    
    ### 📊 **Rate Limiting:**
    - **Prediction**: Unlimited (1000 comments per request max)
    - **Scraping**: 50 pages per request (~5000 comments)
    - **Moderation**: 500 comments per request untuk menghindari timeout
    - **Reporting**: Unlimited dengan intelligent duplicate detection
    
    ### 🗃️ **Database Integration:**
    - **Supabase**: Untuk menyimpan data report dan analytics
    - **Table Schema**: `reported-comment` dengan fields:
      - `comment_id` (text, primary key)
      - `reported_count` (integer)
      - `reporter_id` (text array)
    
    ### 🛠️ **Tech Stack:**
    - **FastAPI** - Web framework dengan async support
    - **BERT** (IndoBERTweet) - Semantic embedding untuk bahasa Indonesia
    - **GraphSAGE** - Graph neural network untuk spam detection
    - **YouTube Data API v3** - Comment moderation dan data extraction
    - **Supabase** - Real-time database untuk report system
    - **PyTorch** - Deep learning dengan CUDA acceleration
    
    ### � **API Workflow Examples:**
    
    #### 📥 **Comment Scraping + Report Data:**
    ```bash
    curl "http://localhost:8000/comment?id=dQw4w9WgXcQ"
    # Response berisi reported_count untuk setiap komentar
    ```
    
    #### 🚩 **Report Comment Workflow:**
    ```bash
    # 1. Report pertama
    curl -X POST "http://localhost:8000/report-comment?comment_id=UgxABC&reporter_channel_id=UCUser1" \\
         -H "Authorization: Bearer TOKEN"
    # Result: reported_count = 1, duplicate = false
    
    # 2. Report duplikat (channel sama)
    curl -X POST "http://localhost:8000/report-comment?comment_id=UgxABC&reporter_channel_id=UCUser1" \\
         -H "Authorization: Bearer TOKEN"
    # Result: reported_count = 1, duplicate = true (tidak increment)
    
    # 3. Report oleh channel berbeda
    curl -X POST "http://localhost:8000/report-comment?comment_id=UgxABC&reporter_channel_id=UCUser2" \\
         -H "Authorization: Bearer TOKEN"
    # Result: reported_count = 2, duplicate = false
    ```
    
    #### 🔍 **User Role Detection:**
    ```bash
    curl -X POST "http://localhost:8000/check-user-role?video_id=dQw4w9WgXcQ" \\
         -H "Authorization: Bearer TOKEN"
    # Result: role = "owner"|"moderator"|"viewer" + user_channel_id + details
    ```
    
    ### 📈 **Performance & Scalability:**
    - **GPU Acceleration**: CUDA support untuk AI processing
    - **Async Processing**: Non-blocking I/O untuk high concurrency
    - **Batch Operations**: Intelligent batching untuk bulk operations
    - **Connection Pooling**: Efficient database connections
    - **Caching**: LRU cache untuk channel info dan model loading
    
    ### 🔒 **Security Features:**
    - **OAuth 2.0**: Secure YouTube API authentication
    - **Rate Limiting**: Protection terhadap abuse
    - **Input Validation**: Comprehensive input sanitization
    - **Error Handling**: Graceful error handling dengan informative messages
    - **Safe Testing**: Role detection tanpa mengganggu komentar user lain
    
    ### �📞 **Support:**
    - **Email**: support@antijudol.com
    - **Documentation**: `/docs` atau `/redoc`
    - **GitHub**: Repository link
    - **Status Page**: `/health` untuk monitoring
    """,
    version="2.1.0",
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    },
)

# Load .env and configure CORS origins from env
load_dotenv()
ALLOWED_ORIGINS = os.getenv("FRONTEND_ORIGINS")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print("ALLOWED_ORIGINS =", ALLOWED_ORIGINS, type(ALLOWED_ORIGINS))


@app.get("/health", tags=["✅ Health Check"])
async def health_check():
    """
    Endpoint untuk health check yang dibutuhkan oleh Vertex AI.
    Mengembalikan status 200 OK jika server berjalan.
    """
    return JSONResponse(content={"status": "ok"})

@app.post(
    "/predict",
    summary="🤖 Prediksi Judol Komentar",
    description="""
    Menganalisis dan memprediksi tingkat judol dari komentar YouTube menggunakan AI/ML model.
    
    **🧠 Model yang Digunakan:**
    - **BERT** (IndoBERTweet) untuk semantic embedding
    - **GraphSAGE** untuk graph neural network analysis
    - **Behavioral features** dari metadata komentar
    
    **📊 Fitur Analysis:**
    - Deteksi spam/promotional content
    - Confidence score (0-1)
    - Graph-based relationship analysis
    - Multi-modal feature fusion
    
    **⚙️ Processing:**
    - Batch processing dengan GPU acceleration
    - Preprocessing otomatis (cleaning, normalization)
    - Edge detection antar komentar
    - Real-time prediction
    """,
    response_description="Hasil prediksi judol dengan confidence score untuk setiap komentar",
    response_model=PredictResponse,  # Tambahkan response model
    tags=["🤖 AI/ML Prediction"]
)
async def predict(request: PredictRequest):
    """
    **Prediksi judol komentar menggunakan AI/ML pipeline**
    
    **📝 Struktur Data Input:**
    Setiap komentar memerlukan field berikut:
    - `comment_id`: ID unik komentar YouTube
    - `comment`: Teks komentar yang akan dianalisis
    - `account_age_gap_days`: Selisih hari antara pembuatan channel dan upload video
    - `like_count`: Jumlah like pada komentar
    - `channel_id`: ID channel pemilik komentar
    - `video_id`: ID video tempat komentar
    - `comment_published_at`: Timestamp publikasi komentar
    
    **⚠️ Field Otomatis:**
    Model akan menghitung secara otomatis:
    - `num_digits`: Jumlah angka dalam komentar
    - `num_uppercase`: Jumlah huruf kapital 
    - `comment_length`: Panjang komentar
    - `num_emojis`: Jumlah emoji
    - `num_fancy_chars`: Jumlah karakter non-ASCII
    
    **📊 Response Format:**
    ```json
    {
        "data": [
            {
                "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                "prediction": 0,
                "confidence": 0.1956,
                "comment": "20:40 kyk ada penampakan manusia trus ilang gt"
            },
            {
                "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
                "prediction": 1,
                "confidence": 0.8044,
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!"
            }
        ]
    }
    ```
    
    **🏷️ Label Prediction:**
    - `0`: Normal/Clean comment
    - `1`: Spam/Promotional
    
    **💡 Tips:**
    - Confidence > 0.7 biasanya akurat
    - Gunakan batch untuk efisiensi
    - Model sudah di-train dengan data Indonesia
    
    **📝 Contoh cURL:**
    ```bash
    curl -X POST "http://localhost:8000/predict" \
         -H "Content-Type: application/json" \
         -d '{
           "data": [
             {
               "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
               "comment": "20:40 kyk ada penampakan manusia trus ilang gt",
               "account_age_gap_days": 365,
               "like_count": 5,
               "channel_id": "UCabc123",
               "video_id": "dQw4w9WgXcQ",
               "comment_published_at": "2025-01-01T10:00:00Z"
             },
             {
               "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
               "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!",
               "account_age_gap_days": 30,
               "like_count": 1,
               "channel_id": "UCdef456", 
               "video_id": "dQw4w9WgXcQ",
               "comment_published_at": "2025-01-01T10:05:00Z"
             }
           ]
         }'
    ```
    
    **🐍 Contoh Python:**
    ```python
    import requests
    
    url = "http://localhost:8000/predict"
    data = {
        "data": [
            {
                "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                "comment": "20:40 kyk ada penampakan manusia trus ilang gt",
                "account_age_gap_days": 365,
                "like_count": 5,
                "channel_id": "UCabc123",
                "video_id": "dQw4w9WgXcQ",
                "comment_published_at": "2025-01-01T10:00:00Z"
            },
            {
                "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!",
                "account_age_gap_days": 30,
                "like_count": 1,
                "channel_id": "UCdef456",
                "video_id": "dQw4w9WgXcQ",
                "comment_published_at": "2025-01-01T10:05:00Z"
            }
        ]
    }
    
    response = requests.post(url, json=data)
    result = response.json()
    ```
    """
    body = request.data
    result = preprocess_comment(body)
    return result

@app.get(
    "/comment",
    summary="📥 Scraping Komentar YouTube",
    description="""
    Mengextract semua komentar dari video YouTube berdasarkan video ID dengan metadata lengkap dan enrichment data report.
    
    ### 🔧 **Fitur Scraping:**
    - **Multi-threading** untuk performa optimal
    - **Comment + Replies** extraction lengkap
    - **Metadata lengkap** (author, timestamp, likes, dll)
    - **Rate limiting** untuk menghindari block YouTube
    - **Error handling** yang robust
    - **🆕 Report Enrichment** - Setiap komentar dilengkapi dengan `reported_count` dari Supabase
    
    ### 📊 **Data yang Dikumpulkan:**
    - **Basic Info**: Comment ID, Author info, Comment text
    - **Engagement**: Like count, Reply count, Timestamp
    - **Author Data**: Channel info, Account age, Country, Language
    - **Video Context**: Video metadata, Engagement metrics
    - **🆕 Report Data**: Jumlah report dari database (reported_count)
    
    ### 🆕 **Report Integration:**
    - **Real-time Sync**: Data report tersinkronisasi dengan Supabase
    - **Batch Processing**: Efisien untuk ribuan komentar dengan chunking (100 per batch)
    - **Fallback Safety**: Jika Supabase tidak dikonfigurasi, reported_count = 0
    - **Error Resilience**: Tetap berfungsi meski ada error saat mengambil report data
    
    ### ⚡ **Performance:**
    - Max 50 pages per request (±5000 comments)
    - 3 worker threads concurrent untuk scraping
    - Automatic retry mechanism untuk network issues
    - Memory-efficient processing untuk dataset besar
    - Chunked report enrichment (100 comment_ids per query)
    
    ### 📋 **Response Format:**
    Setiap komentar dalam response mengandung field tambahan:
    - `reported_count`: Jumlah total report untuk komentar ini (integer, default: 0)
    
    ### 🎯 **Use Cases:**
    - Content analysis & sentiment monitoring dengan data report
    - Spam detection & moderation dengan historical report data
    - Engagement analytics dengan report metrics
    - Research & data mining dengan report patterns
    
    ### 🔄 **Data Flow:**
    1. **Scrape Comments** - Extract dari YouTube API
    2. **Collect Comment IDs** - Kumpulkan semua comment_id unik
    3. **Query Reports** - Batch query ke Supabase untuk reported_count
    4. **Enrich Data** - Merge report data ke setiap komentar
    5. **Return Response** - Kirim data lengkap dengan reported_count
    """,
    response_description="Data komentar lengkap dengan metadata dan report count dari video YouTube",
    response_model=CommentResponse,
    tags=["📥 YouTube Scraping"]
)
async def get_comment(
    id: str = Query(
        ..., 
        description="YouTube video ID (11 karakter setelah ?v= di URL)",
        example="dQw4w9WgXcQ",
        min_length=11,
        max_length=11,
        regex="^[a-zA-Z0-9_-]{11}$"
    )
):
    """
    **Extract komentar dari video YouTube dengan metadata lengkap**
    
    **📝 Contoh cURL:**
    ```bash
    curl -X GET "http://localhost:8000/comment?id=dQw4w9WgXcQ"
    ```
    
    **🐍 Contoh Python:**
    ```python
    import requests
    
    url = "http://localhost:8000/comment"
    params = {"id": "dQw4w9WgXcQ"}
    
    response = requests.get(url, params=params)
    result = response.json()
    ```
    
    **📊 Contoh Response:**
    ```json
    {
        "status": "success",
        "message": "Berhasil mengambil 150 komentar",
        "video_id": "dQw4w9WgXcQ",
        "total_comments": 150,
        "data": [
            {
                "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
                "comment": "20:40 kyk ada penampakan manusia trus ilang gt",
                "like_count": 5,
                "username": "John Doe",
                "channel_id": "UCabc123",
                "channel_created_at": "2020-01-01T10:00:00Z",
                "channel_default_language": "id",
                "channel_country": "ID",
                "comment_published_at": "2025-01-01T10:00:00Z",
                "account_age_gap_days": 365,
                "comment_age_gap_days": 7,
                "video_title": "Video Tutorial YouTube",
                "video_id": "dQw4w9WgXcQ",
                "video_published_at": "2024-12-25T10:00:00Z",
                "comment_type": "parent",
                "parent_comment_id": "",
                "scraping_timestamp": "2025-01-01 10:00:00",
                "reported_count": 2
            },
            {
                "comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg",
                "comment": "Mau jalan-jalan tiap minggu? Cuanin dulu di Pu Lau Tujuh Tujuh Tujuh!",
                "like_count": 1,
                "username": "Spammer Bot",
                "channel_id": "UCdef456",
                "channel_created_at": "2024-12-01T10:00:00Z",
                "channel_default_language": "id",
                "channel_country": "ID",
                "comment_published_at": "2025-01-01T10:05:00Z",
                "account_age_gap_days": 24,
                "comment_age_gap_days": 7,
                "video_title": "Video Tutorial YouTube",
                "video_id": "dQw4w9WgXcQ",
                "video_published_at": "2024-12-25T10:00:00Z",
                "comment_type": "parent",
                "parent_comment_id": "",
                "scraping_timestamp": "2025-01-01 10:00:00",
                "reported_count": 5
            }
        ]
    }
    ```
    
    **💡 Perhatikan:**
    - Field `reported_count` menunjukkan jumlah report untuk setiap komentar
    - Nilai 0 berarti belum pernah di-report atau Supabase tidak dikonfigurasi
    - Nilai > 0 menunjukkan komentar tersebut sudah di-report sebanyak itu
    - Data real-time dari Supabase, selalu up-to-date
    """
    try:
        # Ambil komentar menggunakan fungsi dari comment.py
        comments = get_comments_comprehensive(
            video_id=id,
            max_workers=3,
            include_replies=True,
            max_pages=50  # Batasi untuk performa API
        )
        
        if not comments:
            return {
                "status": "error",
                "message": f"Tidak ada komentar ditemukan untuk video ID: {id}",
                "video_id": id,
                "total_comments": 0,
                "data": []
            }
        
        return {
            "status": "success",
            "message": f"Berhasil mengambil {len(comments)} komentar",
            "video_id": id,
            "total_comments": len(comments),
            "data": comments
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error mengambil komentar: {str(e)}",
            "video_id": id,
            "total_comments": 0,
            "data": []
        }

@app.post(
    "/comments/delete",
    summary="🗑️ Delete Komentar YouTube",
    description="""
    Menghapus komentar YouTube dengan mengubah status moderasi menjadi 'rejected'.
    
    **⚠️ REQUIREMENTS:**
    - **OAuth 2.0 Bearer token** dengan scope YouTube Data API
    - **Channel moderation permission** untuk video/channel
    - **Valid comment IDs** yang masih exist
    
    **🔧 Fitur:**
    - **Single/Batch delete** (max 500 comments)
    - **Intelligent batch processing** dengan rate limiting
    - **Progress tracking** untuk operasi besar
    - **Per-comment error handling**
    - **Automatic retry** untuk network issues
    
    **📊 Rate Limiting Strategy:**
    - 10 comments per batch
    - 1 detik delay antar batch
    - 0.2 detik delay antar comment
    - Exponential backoff untuk errors
    
    **🎯 Action:**
    Set `moderationStatus = rejected` pada YouTube API
    
    **⚡ Performance:**
    - Concurrent processing dalam batch
    - Memory-efficient untuk large datasets
    - Real-time progress updates
    """,
    response_description="Summary hasil delete dengan detail per comment",
    response_model=ModerationResponse,
    tags=["🗑️ Comment Moderation"]
)
async def delete_comments(
    request: ModerationRequest, 
    authorization: Optional[str] = Header(
        None,
        description="OAuth 2.0 Bearer token untuk YouTube Data API v3. Format: 'Bearer ya29.a0ARrdaM...'",
        example="Bearer ya29.a0ARrdaM9vK2XyZ1A2B3C4D5E6F7G8H9I0J1K2L3M4N5O6P7Q8R9S0T1U2V3W4X5Y6Z7A8B9C0D1E2F3G4H5I6J7K8L9M0N1O2P3Q4R5S6T7U8V9W0X1Y2Z3A4B5C6D7E8F9G0H1I2J3K4L5M6N7O8P9Q0R1S2T3U4V5W6X7Y8Z9A0B1C2D3E4F5G6H7I8J9K0L1M2N3O4P5Q6R7S8T9U0V1W2X3Y4Z5A6B7C8"
    )
):
    """
    **Delete komentar YouTube dengan mengubah status moderasi**
    
    **📝 Contoh cURL:**
    ```bash
    curl -X POST "http://localhost:8000/comments/delete" \
         -H "Content-Type: application/json" \
         -H "Authorization: Bearer ya29.a0ARrdaM9vK2XyZ..." \
         -d '{
           "comment_ids": ["UgxgAGqSP4xxVDRGttV4AaABAg", "Ugy_QLhpN6enV7RN4KN4AaABAg"]
         }'
    ```
    
    **🐍 Contoh Python:**
    ```python
    import requests
    
    url = "http://localhost:8000/comments/delete"
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer ya29.a0ARrdaM9vK2XyZ..."
    }
    data = {
        "comment_ids": ["UgxgAGqSP4xxVDRGttV4AaABAg", "Ugy_QLhpN6enV7RN4KN4AaABAg"]
    }
    
    response = requests.post(url, headers=headers, json=data)
    result = response.json()
    ```
    
    **📊 Contoh Response:**
    ```json
    {
        "status": "completed",
        "message": "2 comments berhasil diproses: 2 berhasil, 0 gagal",
        "summary": {
            "total_processed": 2,
            "successful": 2,
            "failed": 0,
            "success_rate": 100.0
        },
        "results": {
            "success": [
                {"comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg", "message": "Comment deleted successfully"},
                {"comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg", "message": "Comment deleted successfully"}
            ],
            "failed": []
        }
    }
    ```
    """
    try:
        if not request.comment_ids:
            return {
                "status": "error",
                "message": "comment_ids list tidak boleh kosong"
            }
        
        # Extract access token dari Authorization header
        if not authorization:
            return {
                "status": "error",
                "message": "Authorization header diperlukan. Format: 'Bearer your_access_token'"
            }
        
        if not authorization.startswith("Bearer "):
            return {
                "status": "error",
                "message": "Authorization header harus dalam format 'Bearer your_access_token'"
            }
        
        access_token = authorization.replace("Bearer ", "", 1).strip()
        
        if not access_token:
            return {
                "status": "error",
                "message": "Access token tidak ditemukan dalam Authorization header"
            }
        
        if len(request.comment_ids) > 500:
            return {
                "status": "error", 
                "message": "Maksimal 500 comments per request untuk menghindari timeout"
            }
        
        # Jika hanya 1 comment, proses langsung
        if len(request.comment_ids) == 1:
            comment_id = request.comment_ids[0]
            result = delete_single_comment(comment_id, access_token)
            
            # Format response untuk konsistensi
            if result.get("status") == "success":
                return {
                    "status": "completed",
                    "message": "1 comment berhasil di-delete",
                    "summary": {
                        "total_processed": 1,
                        "successful": 1,
                        "failed": 0,
                        "success_rate": 100.0
                    },
                    "results": {
                        "success": [{"comment_id": comment_id, "message": result.get("message")}],
                        "failed": []
                    }
                }
            else:
                return {
                    "status": "completed",
                    "message": "1 comment gagal di-delete",
                    "summary": {
                        "total_processed": 1,
                        "successful": 0,
                        "failed": 1,
                        "success_rate": 0.0
                    },
                    "results": {
                        "success": [],
                        "failed": [{"comment_id": comment_id, "error": result.get("message")}]
                    }
                }
        
        # Jika multiple comments, gunakan batch processing
        else:
            print(f"🔄 Processing {len(request.comment_ids)} comments...")
            result = delete_multiple_comments(
                comment_ids=request.comment_ids,
                access_token=access_token,
                batch_size=10,
                delay=1.0
            )
            return result
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error processing delete request: {str(e)}"
        }

@app.post(
    "/users/ban",
    summary="🚫 Ban Author + Delete Comment",
    description="""
    Delete komentar YouTube DAN ban author dari channel secara otomatis (aksi tegas).
    
    **🎯 Dual Action:**
    - **Delete comment** (moderationStatus = rejected)
    - **Ban author** (banAuthor = true) dari entire channel
    
    **⚠️ REQUIREMENTS:**
    - **OAuth 2.0 Bearer token** dengan scope YouTube Data API
    - **Channel owner permission** (lebih strict dari moderator)
    - **Valid comment IDs** yang masih exist
    
    **🔧 Fitur:**
    - **ALWAYS ban author** (tidak bisa di-disable)
    - **Single/Batch ban** (max 500 comments)
    - **Intelligent batch processing** dengan rate limiting
    - **Progress tracking** untuk operasi besar
    - **Per-comment error handling**
    
    **📊 Rate Limiting Strategy:**
    - 10 comments per batch
    - 1 detik delay antar batch
    - 0.2 detik delay antar comment
    - Extra careful dengan ban operations
    
    **🆚 vs /comments/delete:**
    - `/comments/delete`: Hanya delete comment
    - `/users/ban`: Delete comment + ban author (more strict)
    
    **⚡ Use Cases:**
    - Spam accounts yang persistent
    - Hate speech yang serius
    - Promotional bots
    - Repeat offenders
    """,
    response_description="Summary hasil delete + ban dengan detail per comment",
    response_model=ModerationResponse,
    tags=["🚫 User Moderation"]
)
async def ban_users(
    request: ModerationRequest,
    authorization: Optional[str] = Header(
        None,
        description="OAuth 2.0 Bearer token untuk YouTube Data API v3. Format: 'Bearer ya29.a0ARrdaM...'",
        example="Bearer ya29.a0ARrdaM9vK2XyZ1A2B3C4D5E6F7G8H9I0J1K2L3M4N5O6P7Q8R9S0T1U2V3W4X5Y6Z7A8B9C0D1E2F3G4H5I6J7K8L9M0N1O2P3Q4R5S6T7U8V9W0X1Y2Z3A4B5C6D7E8F9G0H1I2J3K4L5M6N7O8P9Q0R1S2T3U4V5W6X7Y8Z9A0B1C2D3E4F5G6H7I8J9K0L1M2N3O4P5Q6R7S8T9U0V1W2X3Y4Z5A6B7C8"
    )
):
    """
    **Delete komentar dan ban author dari channel (aksi permanen)**
    
    **📝 Contoh cURL:**
    ```bash
    curl -X POST "http://localhost:8000/users/ban" \
         -H "Content-Type: application/json" \
         -H "Authorization: Bearer ya29.a0ARrdaM9vK2XyZ..." \
         -d '{
           "comment_ids": ["UgxgAGqSP4xxVDRGttV4AaABAg", "Ugy_QLhpN6enV7RN4KN4AaABAg"]
         }'
    ```
    
    **🐍 Contoh Python:**
    ```python
    import requests
    
    url = "http://localhost:8000/users/ban"
    headers = {
        "Content-Type": "application/json", 
        "Authorization": "Bearer ya29.a0ARrdaM9vK2XyZ..."
    }
    data = {
        "comment_ids": ["UgxgAGqSP4xxVDRGttV4AaABAg", "Ugy_QLhpN6enV7RN4KN4AaABAg"]
    }
    
    response = requests.post(url, headers=headers, json=data)
    result = response.json()
    ```
    
    **📊 Contoh Response:**
    ```json
    {
        "status": "completed",
        "message": "2 comments berhasil delete + ban author",
        "summary": {
            "total_processed": 2,
            "successful": 2,
            "failed": 0,
            "success_rate": 100.0,
            "ban_author": true
        },
        "results": {
            "success": [
                {"comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg", "message": "Comment deleted and author banned", "ban_author": true},
                {"comment_id": "Ugy_QLhpN6enV7RN4KN4AaABAg", "message": "Comment deleted and author banned", "ban_author": true}
            ],
            "failed": []
        }
    }
    ```
    """
    try:
        if not request.comment_ids:
            return {
                "status": "error",
                "message": "comment_ids list tidak boleh kosong"
            }
        
        # Extract access token dari Authorization header
        if not authorization:
            return {
                "status": "error",
                "message": "Authorization header diperlukan. Format: 'Bearer your_access_token'"
            }
        
        if not authorization.startswith("Bearer "):
            return {
                "status": "error",
                "message": "Authorization header harus dalam format 'Bearer your_access_token'"
            }
        
        access_token = authorization.replace("Bearer ", "", 1).strip()
        
        if not access_token:
            return {
                "status": "error",
                "message": "Access token tidak ditemukan dalam Authorization header"
            }
        
        if len(request.comment_ids) > 500:
            return {
                "status": "error", 
                "message": "Maksimal 500 comments per request untuk menghindari timeout"
            }
        
        # Jika hanya 1 comment, proses langsung
        if len(request.comment_ids) == 1:
            comment_id = request.comment_ids[0]
            result = ban_single_comment_author(comment_id, access_token, True)
            
            # Format response untuk konsistensi
            if result.get("status") == "success":
                return {
                    "status": "completed",
                    "message": "1 comment berhasil delete + ban author",
                    "summary": {
                        "total_processed": 1,
                        "successful": 1,
                        "failed": 0,
                        "success_rate": 100.0,
                        "ban_author": True
                    },
                    "results": {
                        "success": [{
                            "comment_id": comment_id, 
                            "message": result.get("message"),
                            "ban_author": result.get("ban_author")
                        }],
                        "failed": []
                    }
                }
            else:
                return {
                    "status": "completed",
                    "message": "1 comment gagal delete + ban author",
                    "summary": {
                        "total_processed": 1,
                        "successful": 0,
                        "failed": 1,
                        "success_rate": 0.0,
                        "ban_author": True
                    },
                    "results": {
                        "success": [],
                        "failed": [{"comment_id": comment_id, "error": result.get("message")}]
                    }
                }
        
        # Jika multiple comments, gunakan batch processing
        else:
            print(f"🔄 Processing {len(request.comment_ids)} comments for delete + ban author...")
            result = ban_multiple_comment_authors(
                comment_ids=request.comment_ids,
                access_token=access_token,
                ban_author=True,
                batch_size=10,
                delay=1.0
            )
            return result
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error processing ban request: {str(e)}"
        }

@app.post(
    "/check-user-role",
    response_model=UserRoleResponse,
    summary="🔍 Check User Role",
    description="""
    **Mengecek role user dengan metode yang aman dan reliable menggunakan test comment**
    
    ### 🔍 **Cara Kerja Enhanced (V2):**
    1. **🏆 Ownership Check** - Cek apakah user adalah owner video dengan `channels.list mine=true`
    2. **📝 Create Test Comment** - Jika bukan owner, buat komentar test di video tersebut
    3. **🛡️ Moderation Test** - Test kemampuan moderasi dengan `setModerationStatus heldForReview`
    4. **🗑️ Role Detection & Cleanup:**
       - **✅ Berhasil moderasi** → User = Moderator → Delete test comment
       - **❌ Gagal moderasi** → User = Viewer → Delete test comment sendiri
    
    ### 👥 **Role Types:**
    - **🏆 Owner** - Pemilik channel video (full control)
    - **🛡️ Moderator** - Dapat moderasi comment tapi bukan owner (limited control)
    - **👁️ Viewer** - Penonton biasa tanpa permission moderasi (read-only)
    
    ### 📝 **Parameters:**
    - **video_id** (query) - ID video YouTube untuk mengecek role
    - **Authorization** (header) - Bearer token untuk YouTube API
    
    ### ✨ **Keunggulan Metode V2:**
    - **🛡️ Tidak mengganggu komentar user lain** - Menggunakan komentar test sendiri
    - **🧹 Auto cleanup** - Komentar test otomatis dihapus setelah pengecekan
    - **⚡ Lebih reliable** - Tidak ada race condition karena menggunakan komentar baru
    - **🔒 Safer approach** - Tidak mengubah status komentar orang lain
    - **📊 Detailed response** - Informasi lengkap tentang setiap step
    - **🆔 Channel ID return** - Mengembalikan user_channel_id untuk tracking
    
    ### 🔄 **Test Flow:**
    ```
    Owner Check → [Owner? → Return Owner]
                ↓ [Not Owner]
    Create Test Comment → [Success? → Continue | Fail → Error]
                        ↓ [Success]
    Test Moderation → [Can Moderate? → Moderator | Cannot → Viewer]
                    ↓ [Both Cases]
    Cleanup Test Comment → [Delete/Reject → Clean Finish]
    ```
    
    ### ⚠️ **Catatan Penting:**
    - **📝 Comment Permission**: Memerlukan permission untuk membuat dan menghapus komentar
    - **🧹 Auto Cleanup**: Test comment akan otomatis dibersihkan setelah pengecekan
    - **🏷️ Test Prefix**: Komentar test menggunakan prefix "[TEMP]" untuk identifikasi
    - **⏱️ Temporary**: Test comment hanya ada sebentar (< 5 detik)
    - **🔄 No Side Effects**: Tidak mempengaruhi komentar atau moderasi yang sudah ada
    
    ### 🔑 **Required Scopes:**
    - `https://www.googleapis.com/auth/youtube` (basic YouTube access)
    - `https://www.googleapis.com/auth/youtube.force-ssl` (enhanced security)
    
    ### 💡 **Contoh Penggunaan:**
    ```bash
    # Check role untuk video tertentu
    curl -X POST "http://localhost:8000/check-user-role?video_id=dQw4w9WgXcQ" \\
         -H "Authorization: Bearer ya29.a0ARrdaM_your_token"
    ```
    
    ### 📊 **Response Examples:**
    
    #### 🏆 **Owner Response:**
    ```json
    {
        "status": "success",
        "message": "User adalah owner video",
        "role": "owner",
        "user_channel_id": "UCownerChannel123",
        "details": {
            "ownership_check": {
                "status": "success",
                "is_owner": true,
                "user_channel_id": "UCownerChannel123",
                "video_channel_id": "UCownerChannel123"
            },
            "test_comment": null,
            "moderation_test": null,
            "cleanup": null
        }
    }
    ```
    
    #### 🛡️ **Moderator Response:**
    ```json
    {
        "status": "success",
        "message": "User adalah moderator",
        "role": "moderator",
        "user_channel_id": "UCmoderatorChannel456",
        "details": {
            "ownership_check": {
                "status": "success",
                "is_owner": false,
                "user_channel_id": "UCmoderatorChannel456",
                "video_channel_id": "UCownerChannel123"
            },
            "test_comment": {
                "status": "success",
                "comment_id": "UgxTempTest123",
                "comment_text": "[TEMP] Testing moderation capabilities"
            },
            "moderation_test": {
                "status": "success",
                "comment_id": "UgxTempTest123",
                "moderation_status": "heldForReview"
            },
            "cleanup": {
                "status": "success",
                "message": "Komentar UgxTempTest123 berhasil dihapus"
            }
        }
    }
    ```
    
    #### 👁️ **Viewer Response:**
    ```json
    {
        "status": "success",
        "message": "User adalah viewer biasa",
        "role": "viewer",
        "user_channel_id": "UCviewerChannel789",
        "details": {
            "ownership_check": {
                "status": "success",
                "is_owner": false,
                "user_channel_id": "UCviewerChannel789",
                "video_channel_id": "UCownerChannel123"
            },
            "test_comment": {
                "status": "success",
                "comment_id": "UgxTempTest456",
                "comment_text": "[TEMP] Testing moderation capabilities"
            },
            "moderation_test": {
                "status": "error",
                "message": "Tidak memiliki permission untuk moderasi comment"
            },
            "cleanup": {
                "status": "success",
                "message": "Komentar UgxTempTest456 berhasil dihapus"
            }
        }
    }
    ```
    """,
    tags=["🛡️ User Role Check"]
)
async def check_user_role_endpoint(
    video_id: str = Query(..., description="ID video YouTube untuk mengecek role", example="dQw4w9WgXcQ"),
    authorization: str = Header(None, description="Bearer token untuk YouTube API")
):
    """
    Endpoint untuk mengecek role user dengan metode yang lebih aman (V2)
    """
    try:
        # Extract Bearer token
        if not authorization or not authorization.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={
                    "status": "error",
                    "message": "Authorization header dengan Bearer token diperlukan",
                    "role": "unknown"
                }
            )
        
        access_token = authorization.replace("Bearer ", "")
        
        # Check user role dengan metode V2
        result = check_user_role(
            video_id=video_id,
            access_token=access_token
        )
        
        return result
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "message": f"Error checking user role: {str(e)}",
                "role": "unknown"
            }
        )

@app.post(
    "/report-comments",
    response_model=BatchReportResponse,
    summary="🚩 Batch Report YouTube Comments",
    description="""
    **Sistem batch report untuk multiple komentar YouTube sekaligus dengan anti-duplikasi**
    
    ### 🎯 **Batch Processing System:**
    - **🚩 Mass Report** - Report banyak komentar sekaligus dengan satu channel pelapor
    - **📊 Batch Analytics** - Summary statistik sukses/duplikat/gagal per batch
    - **⚡ Efficient Processing** - Process multiple comments dalam satu request
    - **�️ Anti-Duplicate** - Tetap cek duplikasi per comment per channel
    
    ### � **Request Body:**
    ```json
    {
        "comment_ids": [
            "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
            "UgwHQsJJk2N5AApqeJl4AaABAg",
            "UgxgAGqSP4xxVDRGttV4AaABAg"
        ],
        "reporter_channel_id": "UCabc123"
    }
    ```
    
    ### 📊 **Response Categories:**
    
    #### ✅ **Success** - Report baru berhasil dicatat:
    ```json
    {
        "comment_id": "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
        "message": "Report berhasil dicatat",
        "reported_count": 1,
        "action": "inserted"
    }
    ```
    
    #### 🔁 **Duplicates** - Channel sudah pernah report:
    ```json
    {
        "comment_id": "UgxgAGqSP4xxVDRGttV4AaABAg",
        "message": "Channel sudah pernah report komentar ini",
        "reported_count": 5
    }
    ```
    
    #### ❌ **Failed** - Error processing:
    ```json
    {
        "comment_id": "UgwInvalidComment",
        "error": "Komentar tidak ditemukan",
        "youtube_error": "Comment not found",
        "database_error": null
    }
    ```
    
    ### 📈 **Batch Summary:**
    ```json
    {
        "status": "completed",
        "message": "Batch report selesai: 2 sukses, 1 duplikat, 0 gagal",
        "reporter_channel_id": "UCabc123",
        "summary": {
            "total_processed": 3,
            "successful": 2,
            "duplicates": 1,
            "failed": 0,
            "success_rate": 100.0
        }
    }
    ```
    
    ### 🔄 **Workflow per Comment:**
    ```
    For each comment_id in batch:
    1. Mark as Spam di YouTube API
    2. Check existing report in Supabase
    3. If duplicate → Skip increment, add to duplicates
    4. If new → Insert/update report count
    5. Categorize result (success/duplicate/failed)
    ```
    
    ### ⚡ **Performance:**
    - **Max 100 comments** per batch request
    - **Sequential processing** untuk stability
    - **Per-comment error handling** - satu gagal tidak menggagalkan batch
    - **Detailed reporting** per comment dan summary
    
    ### 🔧 **Usage Examples:**
    
    #### � **cURL Example:**
    ```bash
    curl -X POST "http://localhost:8000/report-comments" \\
         -H "Content-Type: application/json" \\
         -H "Authorization: Bearer ya29.a0ARrdaM_your_token" \\
         -d '{
           "comment_ids": [
             "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
             "UgwHQsJJk2N5AApqeJl4AaABAg"
           ],
           "reporter_channel_id": "UCabc123"
         }'
    ```
    
    #### � **Python Example:**
    ```python
    import requests
    
    url = "http://localhost:8000/report-comments"
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer ya29.a0ARrdaM_your_token"
    }
    data = {
        "comment_ids": [
            "UgxKREZmQ3l6a0FBaVF4ODF4eHh4",
            "UgwHQsJJk2N5AApqeJl4AaABAg",
            "UgxgAGqSP4xxVDRGttV4AaABAg"
        ],
        "reporter_channel_id": "UCabc123"
    }
    
    response = requests.post(url, headers=headers, json=data)
    result = response.json()
    
    print(f"Total processed: {result['summary']['total_processed']}")
    print(f"Success: {result['summary']['successful']}")
    print(f"Duplicates: {result['summary']['duplicates']}")
    print(f"Failed: {result['summary']['failed']}")
    ```
    
    #### 🌐 **JavaScript/Frontend Example:**
    ```javascript
    const reportComments = async (commentIds, reporterChannelId, accessToken) => {
        const response = await fetch('http://localhost:8000/report-comments', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify({
                comment_ids: commentIds,
                reporter_channel_id: reporterChannelId
            })
        });
        
        const result = await response.json();
        return result;
    };
    
    // Usage
    const commentIds = ["UgxKREZmQ3l6a0FBaVF4ODF4eHh4", "UgwHQsJJk2N5AApqeJl4AaABAg"];
    const result = await reportComments(commentIds, "UCabc123", "ya29.a0ARrdaM_token");
    ```
    
    ### 🎯 **Frontend Integration:**
    - **Batch Selection**: User dapat select multiple comments di UI
    - **Progress Indicator**: Show progress saat batch processing
    - **Result Categorization**: Tampilkan hasil per kategori (sukses/duplikat/gagal)
    - **Error Handling**: Handle individual comment errors gracefully
    
    ### 🔑 **Required:**
    - **Authorization**: Bearer token dengan YouTube API access
    - **Valid comment_ids**: Array ID komentar YouTube yang masih exist
    - **reporter_channel_id**: Channel ID pelapor yang valid
    
    ### ⚠️ **Limitations:**
    - **Max 100 comments** per batch untuk menghindari timeout
    - **Sequential processing** - tidak parallel untuk stability
    - **Rate limiting** dari YouTube API masih berlaku
    
    ### 🔄 **Integration dengan Scraping:**
    Setelah batch report, data `reported_count` akan otomatis terupdate pada endpoint `/comment` saat scraping ulang.
    """,
    tags=["🚩 Reporting"],
)
async def batch_report_comments_endpoint(
    request: BatchReportRequest,
    authorization: str = Header(None, description="Bearer token OAuth 2.0 YouTube API")
):
    """
    **Batch report multiple comments sekaligus dengan satu channel pelapor**
    
    Endpoint ini memungkinkan frontend untuk report banyak komentar sekaligus dengan:
    - Anti-duplikasi per comment per channel
    - Detailed response per comment dan batch summary
    - Error handling per comment (satu gagal tidak menggagalkan batch)
    - YouTube API integration untuk mark as spam
    - Supabase integration untuk tracking report count
    """
    if not authorization or not authorization.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"status": "error", "message": "Bearer token diperlukan"})
    
    access_token = authorization.replace("Bearer ", "")
    
    result = batch_report_comments(
        comment_ids=request.comment_ids,
        access_token=access_token, 
        reporter_channel_id=request.reporter_channel_id
    )
    
    return result

@app.post(
    "/report-comment",
    response_model=ReportResponse,
    summary="🚩 Report Single YouTube Comment",
    description="""
    **Report single komentar YouTube dengan query parameters (untuk backward compatibility)**
    
    ### 🔄 **Alternatif Endpoint:**
    - **Single Report**: `/report-comment` - Report satu komentar dengan query params
    - **Batch Report**: `/report-comments` - Report multiple komentar dengan request body
    
    ### 📝 **Query Parameters:**
    - `comment_id`: ID komentar YouTube yang akan di-report
    - `reporter_channel_id`: Channel ID pelapor
    
    ### 🔧 **Usage Example:**
    ```bash
    curl -X POST "http://localhost:8000/report-comment?comment_id=UgxABC123&reporter_channel_id=UCUser1" \\
         -H "Authorization: Bearer ya29.a0ARrdaM_your_token"
    ```
    
    ### 💡 **Recommendation:**
    Untuk report multiple comments, gunakan `/report-comments` dengan request body untuk efisiensi yang lebih baik.
    """,
    tags=["🚩 Reporting"],
)
async def report_single_comment_endpoint(
    comment_id: str = Query(..., description="ID komentar YouTube yang akan di-report"),
    reporter_channel_id: str = Query(..., description="Channel ID YouTube pelapor"),
    authorization: str = Header(None, description="Bearer token OAuth 2.0 YouTube API")
):
    """Report single comment dengan query parameters untuk backward compatibility"""
    if not authorization or not authorization.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"status": "error", "message": "Bearer token diperlukan"})
    access_token = authorization.replace("Bearer ", "")
    result = report_comment_workflow(comment_id=comment_id, access_token=access_token, reporter_channel_id=reporter_channel_id)
    return result