"""Report Service

Menyediakan fungsi untuk melakukan report komentar YouTube:
1. Mark as spam via YouTube Data API v3 (comments.markAsSpam)
2. Simpan / increment jumlah report di tabel Supabase `reported-comment`

Struktur tabel Supabase (schema publik):
  reported-comment
    - comment_id (text / varchar, primary key)
    - reported_count (smallint / int2)
    - reporter_id (text[] / array of channel id pelapor)

Jika nama tabel sebenarnya tanpa dash, ubah TABLE_NAME constant.
"""
from typing import Dict, Any, List
import requests
import os
from dotenv import load_dotenv
from services.supabase_client import get_supabase, SupabaseNotConfigured

load_dotenv()

YOUTUBE_MARK_AS_SPAM_URL = "https://youtube.googleapis.com/youtube/v3/comments/markAsSpam"
TABLE_NAME = "reported-comment"  # Ubah jika diperlukan misal: reported_comment


def mark_comment_as_spam(comment_id: str, access_token: str) -> Dict[str, Any]:
    """Panggil YouTube API untuk mark komentar sebagai spam.
    https://developers.google.com/youtube/v3/docs/comments/markAsSpam
    """
    if not access_token:
        return {"status": "error", "message": "Access token tidak ditemukan"}
    params = {"id": comment_id}
    headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
    try:
        resp = requests.post(YOUTUBE_MARK_AS_SPAM_URL, params=params, headers=headers)
        if resp.status_code == 204:  # sukses (no content)
            return {"status": "success", "message": f"Komentar {comment_id} berhasil di-mark as spam"}
        elif resp.status_code == 401:
            return {"status": "error", "message": "Access token invalid atau expired"}
        elif resp.status_code == 403:
            return {"status": "error", "message": "Tidak punya permission mark as spam"}
        elif resp.status_code == 404:
            return {"status": "error", "message": "Komentar tidak ditemukan"}
        else:
            return {"status": "error", "message": f"YouTube API error {resp.status_code}: {resp.text}"}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "message": f"Network error: {e}"}
    except Exception as e:  # pragma: no cover
        return {"status": "error", "message": f"Unexpected error: {e}"}


def increment_report_count(comment_id: str) -> Dict[str, Any]:
    """(Deprecated) Fungsi lama tanpa reporter list."""
    return {"status": "error", "message": "Fungsi deprecated. Gunakan record_report."}


def record_report(comment_id: str, reporter_channel_id: str) -> Dict[str, Any]:
    """Mencatat report dengan memastikan satu channel hanya bisa report sekali.
    Logic:
      - Jika row belum ada -> insert {reported_count:1, reporter_id:[channel]}
      - Jika sudah ada & channel sudah ada di reporter_id -> duplicate (no increment)
      - Jika sudah ada & channel belum ada -> append dan increment
    """
    if not reporter_channel_id:
        return {"status": "error", "message": "reporter_channel_id wajib diisi"}
    try:
        sb = get_supabase()
    except SupabaseNotConfigured as e:
        return {"status": "error", "message": str(e)}
    try:
        existing = sb.table(TABLE_NAME).select("comment_id,reported_count,reporter_id").eq("comment_id", comment_id).execute()
        if existing.data:
            row = existing.data[0]
            current_count = int(row.get("reported_count") or 0)
            reporters: List[str] = row.get("reporter_id") or []
            if reporter_channel_id in reporters:
                return {
                    "status": "success",
                    "action": "duplicate",
                    "comment_id": comment_id,
                    "reported_count": current_count,
                    "reporter_id": reporters,
                    "duplicate": True,
                    "message": "Channel sudah pernah report komentar ini"
                }
            # Append & increment
            reporters.append(reporter_channel_id)
            new_count = current_count + 1
            upd = sb.table(TABLE_NAME).update({
                "reported_count": new_count,
                "reporter_id": reporters
            }).eq("comment_id", comment_id).execute()
            return {
                "status": "success",
                "action": "updated",
                "comment_id": comment_id,
                "reported_count": new_count,
                "reporter_id": reporters,
                "raw": upd.data,
                "duplicate": False
            }
        else:
            # Insert baru
            reporters = [reporter_channel_id]
            ins = sb.table(TABLE_NAME).insert({
                "comment_id": comment_id,
                "reported_count": 1,
                "reporter_id": reporters
            }).execute()
            return {
                "status": "success",
                "action": "inserted",
                "comment_id": comment_id,
                "reported_count": 1,
                "reporter_id": reporters,
                "raw": ins.data,
                "duplicate": False
            }
    except Exception as e:  # pragma: no cover
        return {"status": "error", "message": f"Supabase error: {e}"}


def report_comment(comment_id: str, access_token: str, reporter_channel_id: str) -> Dict[str, Any]:
    """Workflow utama report dengan identitas pelapor:
    1. Mark as spam di YouTube (attempt) – tidak menggagalkan proses db bila gagal kecuali token invalid
    2. Catat report di Supabase dengan mencegah duplikasi per channel
    """
    if not reporter_channel_id:
        return {"status": "error", "message": "reporter_channel_id wajib diisi", "comment_id": comment_id}
    spam_result = mark_comment_as_spam(comment_id, access_token)
    db_result = record_report(comment_id, reporter_channel_id)
    # Status keseluruhan
    if db_result.get("status") != "success":
        overall = "error"
    else:
        # Jika duplicate, overall tetap success (karena tujuan utama: memastikan tercatat & tidak dobel)
        overall = "success" if spam_result.get("status") == "success" or db_result.get("status") == "success" else "error"
    return {
        "status": overall,
        "comment_id": comment_id,
        "reporter_channel_id": reporter_channel_id,
        "duplicate": db_result.get("action") == "duplicate",
        "youtube": spam_result,
        "database": db_result
    }


def batch_report_comments(comment_ids: List[str], access_token: str, reporter_channel_id: str) -> Dict[str, Any]:
    """Report multiple comments sekaligus untuk satu channel pelapor.
    
    Args:
        comment_ids: List ID komentar yang akan di-report
        access_token: Bearer token YouTube API
        reporter_channel_id: Channel ID pelapor
    
    Returns:
        Dict dengan summary results dan detail per comment
    """
    if not comment_ids:
        return {
            "status": "error",
            "message": "comment_ids tidak boleh kosong",
            "reporter_channel_id": reporter_channel_id
        }
    
    if not reporter_channel_id:
        return {
            "status": "error", 
            "message": "reporter_channel_id wajib diisi",
            "comment_ids": comment_ids
        }
    
    if len(comment_ids) > 100:  # Batasi untuk menghindari timeout
        return {
            "status": "error",
            "message": "Maksimal 100 comments per batch request",
            "reporter_channel_id": reporter_channel_id
        }
    
    results = {
        "success": [],
        "failed": [],
        "duplicates": [],
        "total": len(comment_ids)
    }
    
    # Process setiap comment satu per satu
    for comment_id in comment_ids:
        try:
            result = report_comment(comment_id, access_token, reporter_channel_id)
            
            if result.get("status") == "success":
                if result.get("duplicate"):
                    results["duplicates"].append({
                        "comment_id": comment_id,
                        "message": "Channel sudah pernah report komentar ini",
                        "reported_count": result.get("database", {}).get("reported_count", 0)
                    })
                else:
                    results["success"].append({
                        "comment_id": comment_id,
                        "message": "Report berhasil dicatat",
                        "reported_count": result.get("database", {}).get("reported_count", 0),
                        "action": result.get("database", {}).get("action", "unknown")
                    })
            else:
                results["failed"].append({
                    "comment_id": comment_id,
                    "error": result.get("message", "Unknown error"),
                    "youtube_error": result.get("youtube", {}).get("message"),
                    "database_error": result.get("database", {}).get("message")
                })
                
        except Exception as e:
            results["failed"].append({
                "comment_id": comment_id,
                "error": f"Unexpected error: {str(e)}"
            })
    
    # Summary statistik
    success_count = len(results["success"])
    duplicate_count = len(results["duplicates"])
    failed_count = len(results["failed"])
    success_rate = ((success_count + duplicate_count) / results["total"]) * 100 if results["total"] > 0 else 0
    
    overall_status = "completed"
    if failed_count == results["total"]:
        overall_status = "failed"
    elif success_count + duplicate_count == results["total"]:
        overall_status = "success"
    
    return {
        "status": overall_status,
        "message": f"Batch report selesai: {success_count} sukses, {duplicate_count} duplikat, {failed_count} gagal",
        "reporter_channel_id": reporter_channel_id,
        "summary": {
            "total_processed": results["total"],
            "successful": success_count,
            "duplicates": duplicate_count,
            "failed": failed_count,
            "success_rate": round(success_rate, 2)
        },
        "results": results
    }
