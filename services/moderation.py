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

def check_channel_ownership(video_id: str, access_token: str) -> dict:
    """
    Mengecek apakah user adalah owner dari video menggunakan channels.list dengan parameter mine=true
    
    Args:
        video_id (str): ID video yang akan dicek
        access_token (str): OAuth 2.0 access token
    
    Returns:
        dict: Response hasil pengecekan ownership
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    try:
        # Step 1: Get video details untuk mendapatkan channel_id
        video_url = "https://youtube.googleapis.com/youtube/v3/videos"
        video_headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        video_params = {
            "part": "snippet",
            "id": video_id
        }
        
        video_response = requests.get(video_url, headers=video_headers, params=video_params)
        
        if video_response.status_code != 200:
            return {
                "status": "error",
                "message": f"Gagal mendapatkan info video: {video_response.status_code}",
                "is_owner": False
            }
        
        video_data = video_response.json()
        if not video_data.get("items"):
            return {
                "status": "error",
                "message": "Video tidak ditemukan",
                "is_owner": False
            }
        
        video_channel_id = video_data["items"][0]["snippet"]["channelId"]
        
        # Step 2: Get user's channel dengan mine=true
        channel_url = "https://youtube.googleapis.com/youtube/v3/channels"
        channel_params = {
            "part": "id",
            "mine": "true"
        }
        
        channel_response = requests.get(channel_url, headers=video_headers, params=channel_params)
        
        if channel_response.status_code != 200:
            return {
                "status": "error",
                "message": f"Gagal mendapatkan info channel user: {channel_response.status_code}",
                "is_owner": False
            }
        
        channel_data = channel_response.json()
        if not channel_data.get("items"):
            return {
                "status": "error",
                "message": "User tidak memiliki channel",
                "is_owner": False
            }
        user_channel_id = channel_data["items"][0]["id"]
        
        # Step 3: Compare channel IDs
        is_owner = user_channel_id == video_channel_id
        
        return {
            "status": "success",
            "message": "Owner" if is_owner else "Bukan owner",
            "is_owner": is_owner,
            "user_channel_id": user_channel_id,
            "video_channel_id": video_channel_id
        }
        
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}",
            "is_owner": False
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}",
            "is_owner": False
        }

def set_comment_moderation_status(comment_id: str, moderation_status: str, access_token: str) -> dict:
    """
    Set moderation status untuk comment (heldForReview, published, rejected)
    
    Args:
        comment_id (str): ID komentar
        moderation_status (str): Status moderasi (heldForReview, published, rejected)
        access_token (str): OAuth 2.0 access token
    
    Returns:
        dict: Response hasil set moderation status
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    valid_statuses = ["heldForReview", "published", "rejected"]
    if moderation_status not in valid_statuses:
        return {
            "status": "error",
            "message": f"Status tidak valid. Harus salah satu dari: {valid_statuses}"
        }
    
    url = "https://youtube.googleapis.com/youtube/v3/comments/setModerationStatus"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    params = {
        "id": comment_id,
        "moderationStatus": moderation_status
    }
    
    try:
        response = requests.post(url, headers=headers, params=params)
        
        if response.status_code == 200 or response.status_code == 204:
            return {
                "status": "success",
                "message": f"Comment {comment_id} berhasil di-set ke {moderation_status}",
                "comment_id": comment_id,
                "moderation_status": moderation_status
            }
        elif response.status_code == 401:
            return {
                "status": "error",
                "message": "Access token tidak valid atau sudah expired"
            }
        elif response.status_code == 403:
            return {
                "status": "error",
                "message": "Tidak memiliki permission untuk moderasi comment"
            }
        elif response.status_code == 404:
            return {
                "status": "error",
                "message": "Comment tidak ditemukan"
            }
        else:
            return {
                "status": "error",
                "message": f"YouTube API error: {response.status_code}"
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }

    """
    Mengecek role user: owner, moderator, atau viewer biasa
    
    Args:
        video_id (str): ID video
        comment_id (str): ID comment untuk test moderasi
        access_token (str): OAuth 2.0 access token
    
    Returns:
        dict: Response hasil pengecekan role user
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan",
            "role": "unknown"
        }
    
    # Step 1: Cek apakah user adalah owner video
    ownership_result = check_channel_ownership(video_id, access_token)
    
    if ownership_result.get("status") == "success" and ownership_result.get("is_owner"):
        return {
            "status": "success",
            "message": "User adalah owner video",
            "role": "owner",
            "details": {
                "ownership_check": ownership_result,
                "moderation_test": None
            }
        }
    
    # Step 2: Jika bukan owner, test moderasi capability
    # Test dengan set ke heldForReview
    moderation_test = set_comment_moderation_status(comment_id, "heldForReview", access_token)
    
    if moderation_test.get("status") == "success":
        # Berhasil set heldForReview, berarti adalah moderator
        # Beri jeda singkat agar status di backend YouTube terupdate
        time.sleep(1)
        
        # Kembalikan ke published agar comment terlihat lagi
        restore_result = set_comment_moderation_status(comment_id, "published", access_token)
        
        return {
            "status": "success",
            "message": "User adalah moderator",
            "role": "moderator",
            "details": {
                "ownership_check": ownership_result,
                "moderation_test": moderation_test,
                "restore_result": restore_result
            }
        }
    else:
        # Gagal moderasi, berarti viewer biasa
        return {
            "status": "success",
            "message": "User adalah viewer biasa",
            "role": "viewer",
            "details": {
                "ownership_check": ownership_result,
                "moderation_test": moderation_test
            }
        }

def insert_test_comment(video_id: str, access_token: str, test_text: str = "[TEMP] Testing moderation capabilities") -> dict:
    """
    Insert komentar test untuk mengecek kemampuan moderasi
    
    Args:
        video_id (str): ID video tempat insert komentar
        access_token (str): OAuth 2.0 access token
        test_text (str): Text komentar test
    
    Returns:
        dict: Response hasil insert komentar dengan comment_id
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    url = "https://youtube.googleapis.com/youtube/v3/commentThreads"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {
                "snippet": {
                    "textOriginal": test_text
                }
            }
        }
    }
    
    try:
        response = requests.post(url, headers=headers, json=data, params={"part": "snippet"})
        
        if response.status_code == 200:
            response_data = response.json()
            comment_id = response_data["snippet"]["topLevelComment"]["id"]
            
            return {
                "status": "success",
                "message": "Komentar test berhasil dibuat",
                "comment_id": comment_id,
                "comment_text": test_text
            }
        elif response.status_code == 401:
            return {
                "status": "error",
                "message": "Access token tidak valid atau sudah expired"
            }
        elif response.status_code == 403:
            return {
                "status": "error", 
                "message": "Tidak memiliki permission untuk comment atau komentar dinonaktifkan"
            }
        elif response.status_code == 404:
            return {
                "status": "error",
                "message": "Video tidak ditemukan"
            }
        else:
            return {
                "status": "error",
                "message": f"YouTube API error: {response.status_code} - {response.text}"
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }

def delete_comment(comment_id: str, access_token: str) -> dict:
    """
    Delete komentar menggunakan YouTube API
    
    Args:
        comment_id (str): ID komentar yang akan dihapus
        access_token (str): OAuth 2.0 access token
    
    Returns:
        dict: Response hasil delete
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan"
        }
    
    url = "https://youtube.googleapis.com/youtube/v3/comments"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    params = {
        "id": comment_id
    }
    
    try:
        response = requests.delete(url, headers=headers, params=params)
        
        if response.status_code == 204:
            return {
                "status": "success",
                "message": f"Komentar {comment_id} berhasil dihapus"
            }
        elif response.status_code == 401:
            return {
                "status": "error",
                "message": "Access token tidak valid atau sudah expired"
            }
        elif response.status_code == 403:
            return {
                "status": "error",
                "message": "Tidak memiliki permission untuk delete komentar"
            }
        elif response.status_code == 404:
            return {
                "status": "error",
                "message": "Komentar tidak ditemukan"
            }
        else:
            return {
                "status": "error",
                "message": f"YouTube API error: {response.status_code} - {response.text}"
            }
            
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"Network error: {str(e)}"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }

def check_user_role(video_id: str, access_token: str) -> dict:
    """
    Mengecek role user dengan metode yang lebih aman: 
    1. Cek ownership dengan channels.list mine=true
    2. Jika bukan owner, buat komentar test
    3. Test moderasi dengan heldForReview
    4. Jika berhasil moderasi -> reject comment (moderator)
    5. Jika gagal moderasi -> delete comment sendiri (viewer)
    
    Args:
        video_id (str): ID video
        access_token (str): OAuth 2.0 access token
    
    Returns:
        dict: Response hasil pengecekan role user
    """
    if not access_token:
        return {
            "status": "error",
            "message": "Access token tidak ditemukan",
            "role": "unknown",
            "user_channel_id": None
        }
    
    # Step 1: Cek apakah user adalah owner video
    ownership_result = check_channel_ownership(video_id, access_token)
    user_channel_id = ownership_result.get("user_channel_id") if isinstance(ownership_result, dict) else None
    
    if ownership_result.get("status") == "success" and ownership_result.get("is_owner"):
        return {
            "status": "success",
            "message": "User adalah owner video",
            "role": "owner",
            "user_channel_id": user_channel_id,
            "details": {
                "ownership_check": ownership_result,
                "test_comment": None,
                "moderation_test": None,
                "cleanup": None
            }
        }
    
    # Step 2: Jika bukan owner, buat komentar test
    test_comment_result = insert_test_comment(video_id, access_token)
    
    if test_comment_result.get("status") != "success":
        return {
            "status": "error",
            "message": f"Gagal membuat komentar test: {test_comment_result.get('message')}",
            "role": "unknown",
            "user_channel_id": user_channel_id,
            "details": {
                "ownership_check": ownership_result,
                "test_comment": test_comment_result,
                "moderation_test": None,
                "cleanup": None
            }
        }
    
    test_comment_id = test_comment_result.get("comment_id")
    
    # Step 3: Test moderasi capability dengan heldForReview
    moderation_test = set_comment_moderation_status(test_comment_id, "heldForReview", access_token)
    
    if moderation_test.get("status") == "success":
        # Berhasil moderasi, berarti adalah moderator
        # Beri jeda singkat untuk memastikan status terupdate
        time.sleep(1)
        
        # Delete komentar test (karena sudah tidak diperlukan)
        cleanup_result = delete_comment(test_comment_id, access_token)
        
        return {
            "status": "success",
            "message": "User adalah moderator",
            "role": "moderator",
            "user_channel_id": user_channel_id,
            "details": {
                "ownership_check": ownership_result,
                "test_comment": test_comment_result,
                "moderation_test": moderation_test,
                "cleanup": cleanup_result
            }
        }
    else:
        # Gagal moderasi, berarti viewer biasa
        # Hapus komentar test yang dibuat sendiri
        cleanup_result = delete_comment(test_comment_id, access_token)
        
        return {
            "status": "success",
            "message": "User adalah viewer biasa",
            "role": "viewer",
            "user_channel_id": user_channel_id,
            "details": {
                "ownership_check": ownership_result,
                "test_comment": test_comment_result,
                "moderation_test": moderation_test,
                "cleanup": cleanup_result
            }
        }

