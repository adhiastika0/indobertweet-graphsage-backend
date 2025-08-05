"""
YouTube Comment Moderation Service
Membungkus API YouTube untuk delete komentar dengan status 'rejected'
"""

import requests
import os
import time
from dotenv import load_dotenv
from typing import List

# Load environment variables
load_dotenv()

def delete_single_comment(comment_id: str, access_token: str) -> dict:
    """
    Delete satu komentar menggunakan YouTube API dengan Bearer token
    
    Args:
        comment_id (str): ID komentar yang akan di-delete
        access_token (str): OAuth 2.0 access token untuk authorization
    
    Returns:
        dict: Response hasil delete
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan",
            "comment_id": comment_id
        }
    
    # URL endpoint YouTube API v3
    url = "https://youtube.googleapis.com/youtube/v3/comments/setModerationStatus"
    
    # Headers dengan Bearer token
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    # Parameter untuk API call
    params = {
        "id": comment_id,
        "moderationStatus": "rejected"
    }
    
    try:
        # Kirim POST request ke YouTube API
        response = requests.post(url, headers=headers, params=params)
        
        if response.status_code == 200 or response.status_code == 204:
            # Success - YouTube API mengembalikan 200/204 untuk success
            return {
                "status": "success",
                "message": f"Comment {comment_id} berhasil di-delete",
                "comment_id": comment_id
            }
        elif response.status_code == 401:
            return {
                "status": "error",
                "message": "Access token tidak valid atau sudah expired",
                "comment_id": comment_id
            }
        elif response.status_code == 403:
            return {
                "status": "error",
                "message": "Access token tidak memiliki permission untuk delete",
                "comment_id": comment_id
            }
        elif response.status_code == 404:
            return {
                "status": "error",
                "message": f"Comment tidak ditemukan",
                "comment_id": comment_id
            }
        else:
            return {
                "status": "error",
                "message": f"YouTube API error: {response.status_code}",
                "comment_id": comment_id
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}",
            "comment_id": comment_id
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}",
            "comment_id": comment_id
        }

def delete_multiple_comments(comment_ids: List[str], access_token: str, batch_size: int = 10, delay: float = 1.0) -> dict:
    """
    Delete multiple komentar dengan batch processing menggunakan Bearer token
    
    Args:
        comment_ids (List[str]): List ID komentar yang akan di-delete
        access_token (str): OAuth 2.0 access token untuk authorization
        batch_size (int): Ukuran batch untuk processing (default: 10)
        delay (float): Delay antar batch dalam detik (default: 1.0)
    
    Returns:
        dict: Summary hasil delete untuk semua comments
    """
    if not comment_ids:
        return {
            "status": "error",
            "message": "Tidak ada comment ID yang diberikan"
        }
    
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    print(f"🔄 Memulai delete untuk {len(comment_ids)} komentar...")
    
    results = {
        "success": [],
        "failed": [],
        "total": len(comment_ids)
    }
    
    # Process comments dalam batch untuk efisiensi
    batch_count = 0
    total_batches = (len(comment_ids) + batch_size - 1) // batch_size
    
    for i in range(0, len(comment_ids), batch_size):
        batch = comment_ids[i:i + batch_size]
        batch_count += 1
        
        print(f"� Processing batch {batch_count}/{total_batches} ({len(batch)} comments)")
        
        # Process setiap comment dalam batch
        for j, comment_id in enumerate(batch):
            result = delete_single_comment(comment_id, access_token)
            
            if result.get("status") == "success":
                results["success"].append({
                    "comment_id": comment_id,
                    "message": result.get("message")
                })
            else:
                results["failed"].append({
                    "comment_id": comment_id,
                    "error": result.get("message")
                })
            
            # Small delay antar request dalam batch
            if j < len(batch) - 1:
                time.sleep(0.2)
        
        # Delay antar batch untuk menghindari rate limit
        if batch_count < total_batches:
            print(f"⏳ Menunggu {delay} detik sebelum batch selanjutnya...")
            time.sleep(delay)
        
        # Progress update
        processed = min(i + batch_size, len(comment_ids))
        success_count = len(results["success"])
        failed_count = len(results["failed"])
        progress = (processed / len(comment_ids)) * 100
        print(f"📊 Progress: {processed}/{len(comment_ids)} ({progress:.1f}%) - Success: {success_count}, Failed: {failed_count}")
    
    # Summary hasil
    success_count = len(results["success"])
    failed_count = len(results["failed"])
    success_rate = (success_count / results["total"]) * 100 if results["total"] > 0 else 0
    
    summary = {
        "status": "completed",
        "message": f"Delete selesai. Success: {success_count}, Failed: {failed_count}",
        "summary": {
            "total_processed": results["total"],
            "successful": success_count,
            "failed": failed_count,
            "success_rate": round(success_rate, 2)
        },
        "results": results
    }
    
    print(f"✅ Delete selesai: {success_count}/{len(comment_ids)} berhasil di-delete")
    return summary

def ban_single_comment_author(comment_id: str, access_token: str, ban_author: bool = True) -> dict:
    """
    Ban author dari komentar menggunakan YouTube API dengan Bearer token
    
    Args:
        comment_id (str): ID komentar yang akan di-delete dan author-nya di-ban
        access_token (str): OAuth 2.0 access token untuk authorization
        ban_author (bool): True untuk ban author, False untuk hanya delete comment
    
    Returns:
        dict: Response hasil delete dan ban
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan",
            "comment_id": comment_id
        }
    
    # URL endpoint YouTube API v3
    url = "https://youtube.googleapis.com/youtube/v3/comments/setModerationStatus"
    
    # Headers dengan Bearer token
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    # Parameter untuk API call
    params = {
        "id": comment_id,
        "moderationStatus": "rejected"
    }
    
    # Jika ban_author=True, tambahkan parameter banAuthor
    if ban_author:
        params["banAuthor"] = "true"
    
    try:
        # Kirim POST request ke YouTube API
        response = requests.post(url, headers=headers, params=params)
        
        if response.status_code == 200 or response.status_code == 204:
            # Success - YouTube API mengembalikan 200/204 untuk success
            action_text = "di-delete dan author di-ban" if ban_author else "di-delete"
            return {
                "status": "success",
                "message": f"Comment {comment_id} berhasil {action_text}",
                "comment_id": comment_id,
                "ban_author": ban_author
            }
        elif response.status_code == 401:
            return {
                "status": "error",
                "message": "Access token tidak valid atau sudah expired",
                "comment_id": comment_id
            }
        elif response.status_code == 403:
            return {
                "status": "error",
                "message": "Access token tidak memiliki permission untuk delete/ban",
                "comment_id": comment_id
            }
        elif response.status_code == 404:
            return {
                "status": "error",
                "message": f"Comment tidak ditemukan",
                "comment_id": comment_id
            }
        else:
            return {
                "status": "error",
                "message": f"YouTube API error: {response.status_code}",
                "comment_id": comment_id
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}",
            "comment_id": comment_id
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}",
            "comment_id": comment_id
        }

def ban_multiple_comment_authors(comment_ids: List[str], access_token: str, ban_author: bool = True, batch_size: int = 10, delay: float = 1.0) -> dict:
    """
    Ban multiple comment authors dengan batch processing menggunakan Bearer token
    
    Args:
        comment_ids (List[str]): List ID komentar yang akan di-delete dan author-nya di-ban
        access_token (str): OAuth 2.0 access token untuk authorization
        ban_author (bool): True untuk ban author, False untuk hanya delete comment
        batch_size (int): Ukuran batch untuk processing (default: 10)
        delay (float): Delay antar batch dalam detik (default: 1.0)
    
    Returns:
        dict: Summary hasil delete dan ban untuk semua comments
    """
    if not comment_ids:
        return {
            "status": "error",
            "message": "Tidak ada comment ID yang diberikan"
        }
    
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    action_text = "delete + ban author" if ban_author else "delete"
    print(f"🔄 Memulai {action_text} untuk {len(comment_ids)} komentar...")
    
    results = {
        "success": [],
        "failed": [],
        "total": len(comment_ids)
    }
    
    # Process comments dalam batch untuk efisiensi
    batch_count = 0
    total_batches = (len(comment_ids) + batch_size - 1) // batch_size
    
    for i in range(0, len(comment_ids), batch_size):
        batch = comment_ids[i:i + batch_size]
        batch_count += 1
        
        print(f"📦 Processing batch {batch_count}/{total_batches} ({len(batch)} comments)")
        
        # Process setiap comment dalam batch
        for j, comment_id in enumerate(batch):
            result = ban_single_comment_author(comment_id, access_token, ban_author)
            
            if result.get("status") == "success":
                results["success"].append({
                    "comment_id": comment_id,
                    "message": result.get("message"),
                    "ban_author": result.get("ban_author")
                })
            else:
                results["failed"].append({
                    "comment_id": comment_id,
                    "error": result.get("message")
                })
            
            # Small delay antar request dalam batch
            if j < len(batch) - 1:
                time.sleep(0.2)
        
        # Delay antar batch untuk menghindari rate limit
        if batch_count < total_batches:
            print(f"⏳ Menunggu {delay} detik sebelum batch selanjutnya...")
            time.sleep(delay)
        
        # Progress update
        processed = min(i + batch_size, len(comment_ids))
        success_count = len(results["success"])
        failed_count = len(results["failed"])
        progress = (processed / len(comment_ids)) * 100
        print(f"📊 Progress: {processed}/{len(comment_ids)} ({progress:.1f}%) - Success: {success_count}, Failed: {failed_count}")
    
    # Summary hasil
    success_count = len(results["success"])
    failed_count = len(results["failed"])
    success_rate = (success_count / results["total"]) * 100 if results["total"] > 0 else 0
    
    summary = {
        "status": "completed",
        "message": f"{action_text.capitalize()} selesai. Success: {success_count}, Failed: {failed_count}",
        "summary": {
            "total_processed": results["total"],
            "successful": success_count,
            "failed": failed_count,
            "success_rate": round(success_rate, 2),
            "ban_author": ban_author
        },
        "results": results
    }
    
    print(f"✅ {action_text.capitalize()} selesai: {success_count}/{len(comment_ids)} berhasil")
    return summary

