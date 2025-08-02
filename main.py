from fastapi import FastAPI, Request
from preprocess import preprocess_comment
from comment import get_comments_comprehensive  # Import fungsi dari comment.py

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