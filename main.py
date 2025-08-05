from fastapi import FastAPI, Request, Header, Query
from pydantic import BaseModel
from typing import List, Optional
from services.preprocess import preprocess_comment
from services.comment import get_comments_comprehensive  # Import fungsi dari comment.py
from services.moderation import delete_single_comment, delete_multiple_comments, ban_single_comment_author, ban_multiple_comment_authors

# Pydantic model untuk request body
class ModerationRequest(BaseModel):
    comment_ids: List[str]

app = FastAPI()

@app.post("/predict")
async def predict(request: Request):
    body = await request.json()
    comments = body.get("data", [])
    result = preprocess_comment(comments)
    return result

@app.get("/comment")
async def get_comment(id: str):
    """
    Endpoint untuk mengambil komentar YouTube berdasarkan video ID
    Parameter:
    - id: YouTube video ID (string)
    
    Returns:
    - JSON dengan data komentar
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
            "data": []
        }

@app.post("/comments/delete")
async def delete_comments(
    request: ModerationRequest, 
    authorization: Optional[str] = Header(None)
):
    """
    Endpoint untuk me-delete komentar YouTube (single atau multiple)
    
    Headers:
    Authorization: Bearer your_oauth2_access_token
    
    Body JSON:
    {
        "comment_ids": ["comment_id_1", "comment_id_2", "comment_id_3", ...]
    }
    
    Bisa mengirim 1 comment ID atau banyak comment IDs sekaligus.
    Menggunakan OAuth 2.0 Bearer token di header untuk authorization.
    
    Returns:
    - JSON dengan hasil delete untuk semua comments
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

@app.post("/users/ban")
async def ban_users(
    request: ModerationRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Endpoint untuk delete komentar dan ban author YouTube (single atau multiple)
    
    Headers:
    Authorization: Bearer your_oauth2_access_token
    
    Body JSON:
    {
        "comment_ids": ["comment_id_1", "comment_id_2", "comment_id_3", ...]
    }
    
    Bisa mengirim 1 comment ID atau banyak comment IDs sekaligus.
    Menggunakan OAuth 2.0 Bearer token di header untuk authorization.
    
    Endpoint ini SELALU delete comment DAN ban author (banAuthor=true).
    
    Returns:
    - JSON dengan hasil delete/ban untuk semua comments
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