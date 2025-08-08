from fastapi import FastAPI, Request, Header, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from services.preprocess import preprocess_comment
from services.comment import get_comments_comprehensive  # Import fungsi dari comment.py
from services.moderation import delete_single_comment, delete_multiple_comments, ban_single_comment_author, ban_multiple_comment_authors, check_user_role
from services.report import report_comment as report_comment_workflow
from fastapi.responses import JSONResponse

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
                "scraping_timestamp": "2025-01-01 10:00:00"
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
                "scraping_timestamp": "2025-01-01 10:00:00"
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
    reporter_channel_id: Optional[str] = Field(None, description="Channel ID user (dari token OAuth)", example="UCabc123")
    details: dict = Field(..., description="Detail hasil pengecekan", example={
        "ownership_check": {
            "status": "success",
            "is_owner": True,
            "user_channel_id": "UCabc123",
            "video_channel_id": "UCabc123"
        },
        "moderation_test": None
    })

app = FastAPI(
    title="🛡️ Antijudol API - YouTube Comment Moderation",
    description="""
    ## YouTube Comment Moderation & Analysis API
    
    API komprehensif untuk moderasi dan analisis komentar YouTube menggunakan AI/ML dan graph neural networks.
    
    ### 🚀 **Fitur Utama:**
    - **🤖 AI judol Detection** - Prediksi promosi judol menggunakan BERT + GraphSAGE
    - **📥 YouTube Scraping** - Ekstraksi komentar dari video YouTube
    - **🗑️ Comment Moderation** - Delete komentar yang tidak pantas
    - **🚫 User Banning** - Ban author yang melanggar aturan
    
    ### 🔑 **Authentication:**
    Endpoint moderation memerlukan **OAuth 2.0 Bearer token** di header Authorization.
    
    **Format:** `Authorization: Bearer ya29.a0ARrdaM_your_token`
    
    ### 📊 **Rate Limiting:**
    - Maksimal 500 comments per request moderation
    - Batch processing otomatis dengan delay anti-rate-limit
    - Progress tracking untuk operasi besar
    
    ### 🛠️ **Tech Stack:**
    - **FastAPI** - Web framework
    - **BERT** - Semantic embedding
    - **GraphSAGE** - Graph neural network
    - **YouTube Data API v3** - Comment moderation
    - **PyTorch** - Deep learning
    
    ### 📞 **Support:**
    - Email: support@antijudol.com
    - Documentation: `/docs` atau `/redoc`
    """,
    version="2.1.0",
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    },
)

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
    Mengextract semua komentar dari video YouTube berdasarkan video ID dengan metadata lengkap.
    
    **🔧 Fitur Scraping:**
    - **Multi-threading** untuk performa optimal
    - **Comment + Replies** extraction
    - **Metadata lengkap** (author, timestamp, likes, dll)
    - **Rate limiting** untuk menghindari block YouTube
    - **Error handling** yang robust
    
    **📊 Data yang Dikumpulkan:**
    - Comment ID, Author info, Comment text
    - Like count, Reply count, Timestamp
    - Author channel info, Account age
    - Video metadata, Engagement metrics
    
    **⚡ Performance:**
    - Max 50 pages per request (±5000 comments)
    - 3 worker threads concurrent
    - Automatic retry mechanism
    - Memory-efficient processing
    
    **🎯 Use Cases:**
    - Content analysis & sentiment monitoring
    - Spam detection & moderation
    - Engagement analytics
    - Research & data mining
    """,
    response_description="Data komentar lengkap dengan metadata dari video YouTube",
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
                "scraping_timestamp": "2025-01-01 10:00:00"
            }
        ]
    }
    ```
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
    **Mengecek role user dengan metode yang lebih aman dan reliable**
    
    ### 🔍 **Cara Kerja Improved:**
    1. **Ownership Check** - Cek apakah user adalah owner video dengan `channels.list mine=true`
    2. **Create Test Comment** - Jika bukan owner, buat komentar test di video tersebut
    3. **Moderation Test** - Test kemampuan moderasi dengan `setModerationStatus heldForReview`
    4. **Role Detection & Cleanup:**
       - **✅ Berhasil moderasi** → User = Moderator → Delete test comment
       - **❌ Gagal moderasi** → User = Viewer → Delete test comment sendiri
    
    ### 👥 **Role Types:**
    - **🏆 Owner** - Pemilik channel video
    - **🛡️ Moderator** - Dapat moderasi comment tapi bukan owner
    - **👁️ Viewer** - Penonton biasa tanpa permission moderasi
    
    ### 📝 **Parameters:**
    - **video_id** (query) - ID video YouTube untuk mengecek role
    - **Authorization** (header) - Bearer token untuk YouTube API
    
    ### ✨ **Keunggulan:**
    - **Tidak mengganggu komentar user lain** - Menggunakan komentar test sendiri
    - **Auto cleanup** - Komentar test otomatis dihapus/direject setelah test
    - **Lebih reliable** - Tidak ada race condition karena menggunakan komentar baru
    - **Safer approach** - Tidak mengubah status komentar orang lain
    
    ### ⚠️ **Catatan Penting:**
    - Memerlukan permission untuk membuat dan menghapus komentar
    - Test comment akan otomatis dibersihkan setelah pengecekan
    - Komentar test menggunakan prefix "[TEMP]" untuk identifikasi
    
    ### 🔑 **Required Scopes:**
    - `https://www.googleapis.com/auth/youtube`
    - `https://www.googleapis.com/auth/youtube.force-ssl`
    
    ### 💡 **Contoh Penggunaan:**
    ```
    POST /check-user-role?video_id=dQw4w9WgXcQ
    Authorization: Bearer ya29.a0ARrdaM_your_token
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
    "/report-comment",
    summary="🚩 Report YouTube Comment",
    description="Report komentar YouTube: mark as spam + increment counter + catat channel pelapor (1x per channel)",
    tags=["🚩 Reporting"],
)
async def report_comment_endpoint(
    comment_id: str = Query(..., description="ID komentar YouTube yang akan di-report"),
    reporter_channel_id: str = Query(..., description="Channel ID YouTube pelapor (harus unik per komentar)"),
    authorization: str = Header(None, description="Bearer token OAuth 2.0 YouTube API")
):
    if not authorization or not authorization.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"status": "error", "message": "Bearer token diperlukan"})
    access_token = authorization.replace("Bearer ", "")
    result = report_comment_workflow(comment_id=comment_id, access_token=access_token, reporter_channel_id=reporter_channel_id)
    return result