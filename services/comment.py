# -*- coding: utf-8 -*-
"""
YouTube Comment Scraper - Enhanced Version
Mengambil lebih banyak komentar dengan menangani replies dan error handling yang lebih baik
Ditambahkan: comment_id dan scraping_timestamp
"""

import csv
import datetime
from googleapiclient.discovery import build
from tqdm import tqdm
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from functools import lru_cache
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Ambil API key dari environment variable
API_KEY = os.getenv('YOUTUBE_API_KEY')

# Thread-safe YouTube client
thread_local = threading.local()

def get_youtube_client():
    if not hasattr(thread_local, 'youtube'):
        thread_local.youtube = build('youtube', 'v3', developerKey=API_KEY)
    return thread_local.youtube

def get_scraping_timestamp():
    """Mendapatkan timestamp saat scraping dilakukan"""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# Cache untuk channel info
@lru_cache(maxsize=1000)
def get_channel_info_cached(channel_id):
    """Cache channel info untuk menghindari API call berulang"""
    try:
        youtube = get_youtube_client()
        response = youtube.channels().list(
            part="snippet",
            id=channel_id
        ).execute()

        if response['items']:
            snippet = response['items'][0]['snippet']
            published_at = snippet['publishedAt']
            title = snippet['title']

            # Ambil default language dari snippet
            default_language = snippet.get('defaultLanguage', '')

            # Ambil country dari snippet
            country = snippet.get('country', '')

            return {
                'username': title,
                'channel_created_at': published_at,
                'default_language': default_language,
                'country': country
            }
    except Exception as e:
        print(f"❌ Gagal mengambil info channel {channel_id}: {e}")
    return {
        'username': '',
        'channel_created_at': '',
        'default_language': '',
        'country': ''
    }

def get_video_info(video_id):
    """Mengambil info video dan statistik"""
    try:
        youtube = get_youtube_client()
        response = youtube.videos().list(
            part="snippet,statistics",
            id=video_id
        ).execute()

        if response['items']:
            snippet = response['items'][0]['snippet']
            statistics = response['items'][0]['statistics']
            title = snippet['title']
            published_at = snippet['publishedAt']
            comment_count = statistics.get('commentCount', 0)
            return title, published_at, int(comment_count)
    except Exception as e:
        print(f"❌ Gagal mengambil info video {video_id}: {e}")
    return '', '', 0

def get_comment_replies(comment_id, max_replies=50):
    """Mengambil balasan komentar"""
    replies = []
    try:
        youtube = get_youtube_client()
        response = youtube.comments().list(
            part="snippet",
            parentId=comment_id,
            maxResults=max_replies,
            textFormat="plainText"
        ).execute()

        for item in response['items']:
            replies.append(item)

        # Jika ada lebih banyak replies
        while 'nextPageToken' in response and len(replies) < max_replies:
            response = youtube.comments().list(
                part="snippet",
                parentId=comment_id,
                pageToken=response['nextPageToken'],
                maxResults=max_replies - len(replies),
                textFormat="plainText"
            ).execute()

            replies.extend(response['items'])
            time.sleep(0.1)  # Delay untuk menghindari rate limit

    except Exception as e:
        print(f"⚠️ Gagal mengambil replies untuk {comment_id}: {e}")

    return replies

def process_comment_batch(comments_batch, video_info, include_replies=True):
    """Memproses batch komentar secara paralel dengan opsi replies"""
    video_title = video_info['title']
    video_published_at_str = video_info['published_at']
    video_id = video_info['video_id']
    scraping_time = get_scraping_timestamp()

    try:
        video_published_at = datetime.datetime.strptime(video_published_at_str, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError:
        video_published_at = datetime.datetime.strptime(video_published_at_str, "%Y-%m-%dT%H:%M:%SZ")

    processed_comments = []

    for item in comments_batch:
        snippet = item['snippet']['topLevelComment']['snippet']
        comment = snippet['textDisplay']
        comment_published_at = snippet['publishedAt']
        comment_id = item['snippet']['topLevelComment']['id']
        like_count = snippet.get('likeCount', 0)

        # Handle channel ID yang mungkin tidak ada
        channel_id = ''
        if 'authorChannelId' in snippet and snippet['authorChannelId']:
            channel_id = snippet['authorChannelId']['value']

        if channel_id:
            channel_info = get_channel_info_cached(channel_id)
        else:
            channel_info = {
                'username': snippet.get('authorDisplayName', ''),
                'channel_created_at': '',
                'default_language': '',
                'country': ''
            }

        created_at_str = channel_info['channel_created_at']
        account_age_gap_days = ''
        comment_age_gap_days = ''

        # Hitung gap antara pembuatan akun dan upload video
        if created_at_str:
            try:
                created_at = datetime.datetime.strptime(created_at_str, "%Y-%m-%dT%H:%M:%S.%fZ")
            except ValueError:
                try:
                    created_at = datetime.datetime.strptime(created_at_str, "%Y-%m-%dT%H:%M:%SZ")
                except ValueError:
                    created_at = None

            if created_at:
                account_age_gap_days = (video_published_at - created_at).days

        # Hitung gap antara upload video dan komentar
        if comment_published_at:
            try:
                comment_dt = datetime.datetime.strptime(comment_published_at, "%Y-%m-%dT%H:%M:%S.%fZ")
            except ValueError:
                try:
                    comment_dt = datetime.datetime.strptime(comment_published_at, "%Y-%m-%dT%H:%M:%SZ")
                except ValueError:
                    comment_dt = None

            if comment_dt:
                comment_age_gap_days = (comment_dt - video_published_at).days

        # Tambahkan komentar utama
        processed_comments.append({
            'comment_id': comment_id,
            'comment': comment,
            'like_count': like_count,
            'username': channel_info['username'],
            'channel_id': channel_id,
            'channel_created_at': created_at_str,
            'channel_default_language': channel_info['default_language'],
            'channel_country': channel_info['country'],
            'comment_published_at': comment_published_at,
            'account_age_gap_days': account_age_gap_days,
            'comment_age_gap_days': comment_age_gap_days,
            'video_title': video_title,
            'video_id': video_id,
            'video_published_at': video_published_at_str,
            'comment_type': 'parent',
            'parent_comment_id': '',
            'scraping_timestamp': scraping_time
        })

        # Ambil replies jika diminta dan ada
        if include_replies and item['snippet'].get('totalReplyCount', 0) > 0:
            try:
                replies = get_comment_replies(comment_id, max_replies=100)

                for reply in replies:
                    reply_snippet = reply['snippet']
                    reply_comment = reply_snippet['textDisplay']
                    reply_published_at = reply_snippet['publishedAt']
                    reply_comment_id = reply['id']
                    reply_like_count = reply_snippet.get('likeCount', 0)

                    # Handle reply channel ID
                    reply_channel_id = ''
                    if 'authorChannelId' in reply_snippet and reply_snippet['authorChannelId']:
                        reply_channel_id = reply_snippet['authorChannelId']['value']

                    if reply_channel_id:
                        reply_channel_info = get_channel_info_cached(reply_channel_id)
                    else:
                        reply_channel_info = {
                            'username': reply_snippet.get('authorDisplayName', ''),
                            'channel_created_at': '',
                            'default_language': '',
                            'country': ''
                        }

                    # Hitung gap untuk reply
                    reply_account_age_gap_days = ''
                    reply_comment_age_gap_days = ''

                    if reply_channel_info['channel_created_at']:
                        try:
                            reply_created_at = datetime.datetime.strptime(reply_channel_info['channel_created_at'], "%Y-%m-%dT%H:%M:%S.%fZ")
                        except ValueError:
                            try:
                                reply_created_at = datetime.datetime.strptime(reply_channel_info['channel_created_at'], "%Y-%m-%dT%H:%M:%SZ")
                            except ValueError:
                                reply_created_at = None

                        if reply_created_at:
                            reply_account_age_gap_days = (video_published_at - reply_created_at).days

                    if reply_published_at:
                        try:
                            reply_dt = datetime.datetime.strptime(reply_published_at, "%Y-%m-%dT%H:%M:%S.%fZ")
                        except ValueError:
                            try:
                                reply_dt = datetime.datetime.strptime(reply_published_at, "%Y-%m-%dT%H:%M:%SZ")
                            except ValueError:
                                reply_dt = None

                        if reply_dt:
                            reply_comment_age_gap_days = (reply_dt - video_published_at).days

                    processed_comments.append({
                        'comment_id': reply_comment_id,
                        'comment': reply_comment,
                        'like_count': reply_like_count,
                        'username': reply_channel_info['username'],
                        'channel_id': reply_channel_id,
                        'channel_created_at': reply_channel_info['channel_created_at'],
                        'channel_default_language': reply_channel_info['default_language'],
                        'channel_country': reply_channel_info['country'],
                        'comment_published_at': reply_published_at,
                        'account_age_gap_days': reply_account_age_gap_days,
                        'comment_age_gap_days': reply_comment_age_gap_days,
                        'video_title': video_title,
                        'video_id': video_id,
                        'video_published_at': video_published_at_str,
                        'comment_type': 'reply',
                        'parent_comment_id': comment_id,
                        'scraping_timestamp': scraping_time
                    })

            except Exception as e:
                print(f"⚠️ Error mengambil replies: {e}")

    return processed_comments

def get_comments_comprehensive(video_id, max_workers=5, include_replies=True, max_pages=None):
    """Versi komprehensif untuk mengambil semua komentar termasuk replies"""
    print(f"🎬 Mengambil info video: {video_id}")

    # Ambil info video terlebih dahulu
    video_title, video_published_at_str, total_comments = get_video_info(video_id)
    if not video_title:
        print(f"⚠️ Video ID tidak valid: {video_id}")
        return []

    print(f"📊 Total komentar menurut YouTube: {total_comments}")

    # Buat dictionary untuk video info
    video_info = {
        'title': video_title,
        'published_at': video_published_at_str,
        'video_id': video_id
    }

    all_comments = []

    try:
        youtube = get_youtube_client()
        request = youtube.commentThreads().list(
            part="snippet,replies",
            videoId=video_id,
            maxResults=100,
            textFormat="plainText",
            order="time"  # Urutkan berdasarkan waktu untuk konsistensi
        )
        response = request.execute()

        print("⏳ Mengambil semua komentar dengan processing paralel...")

        # Kumpulkan semua komentar
        all_comment_items = []
        page_count = 0
        max_pages = max_pages or 200  # Default maksimal 200 halaman

        while response and page_count < max_pages:
            all_comment_items.extend(response['items'])
            page_count += 1

            # Progress update
            if page_count % 10 == 0:
                print(f"📄 Halaman {page_count}: {len(all_comment_items)} komentar terkumpul")

            if 'nextPageToken' in response:
                try:
                    response = youtube.commentThreads().list(
                        part="snippet,replies",
                        videoId=video_id,
                        pageToken=response['nextPageToken'],
                        maxResults=100,
                        textFormat="plainText",
                        order="time"
                    ).execute()
                    time.sleep(0.1)  # Delay untuk menghindari rate limit
                except Exception as e:
                    print(f"⚠️ Error pada halaman {page_count}: {e}")
                    break
            else:
                break

        print(f"📊 Total thread komentar ditemukan: {len(all_comment_items)}")

        # Proses komentar dalam batch secara paralel
        batch_size = 10  # Ukuran batch lebih kecil untuk stability
        batches = [all_comment_items[i:i + batch_size] for i in range(0, len(all_comment_items), batch_size)]

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_batch = {
                executor.submit(process_comment_batch, batch, video_info, include_replies): i
                for i, batch in enumerate(batches)
            }

            print(f"🔄 Memproses {len(batches)} batch komentar...")
            completed = 0
            for future in as_completed(future_to_batch):
                try:
                    batch_results = future.result()
                    all_comments.extend(batch_results)
                    completed += 1
                    if completed % 10 == 0 or completed == len(batches):
                        progress = (completed / len(batches)) * 100
                        print(f"📊 Progress: {completed}/{len(batches)} ({progress:.1f}%) - Total komentar: {len(all_comments)}")
                except Exception as e:
                    print(f"❌ Error processing batch: {e}")
                    completed += 1

    except Exception as e:
        print(f"❌ Gagal mengambil komentar dari {video_id}: {e}")

    print(f"✅ Selesai! Berhasil mengambil {len(all_comments)} komentar dari {total_comments} total")

    # Enrich dengan reported_count dari Supabase
    def enrich_report_counts(comments):
        try:
            if not comments:
                return comments
            # Lazy import supaya file ini tetap bisa jalan tanpa supabase
            from services.supabase_client import get_supabase, SupabaseNotConfigured
            try:
                sb = get_supabase()
            except SupabaseNotConfigured:
                # Supabase tidak terkonfigurasi, set default 0
                for c in comments:
                    c['reported_count'] = 0
                return comments
            # Kumpulkan comment_id unik
            ids = list({c.get('comment_id') for c in comments if c.get('comment_id')})
            if not ids:
                for c in comments:
                    c['reported_count'] = 0
                return comments
            # Chunking untuk in_ query (Supabase batas panjang request)
            CHUNK_SIZE = 100
            mapping = {}
            for i in range(0, len(ids), CHUNK_SIZE):
                chunk = ids[i:i+CHUNK_SIZE]
                try:
                    resp = sb.table('reported-comment').select('comment_id,reported_count').in_('comment_id', chunk).execute()
                    for row in getattr(resp, 'data', []) or []:
                        mapping[row.get('comment_id')] = row.get('reported_count', 0)
                except Exception as e:  # pragma: no cover
                    print(f"⚠️ Gagal mengambil report chunk {i//CHUNK_SIZE}: {e}")
            # Assign ke setiap comment
            for c in comments:
                c['reported_count'] = mapping.get(c.get('comment_id'), 0)
            return comments
        except Exception as e:  # pragma: no cover
            print(f"⚠️ Enrichment reported_count gagal: {e}")
            for c in comments:
                c['reported_count'] = 0
            return comments

    all_comments = enrich_report_counts(all_comments)
    return all_comments

def save_to_csv(comments, filename='youtube_comments.csv'):
    """Simpan ke CSV dengan field yang lebih lengkap termasuk comment_id dan scraping_timestamp"""
    keys = [
        'comment_id',
        'comment',
        'like_count',
        'username',
        'channel_id',
        'channel_created_at',
        'channel_default_language',
        'channel_country',
        'comment_published_at',
        'account_age_gap_days',
        'comment_age_gap_days',
        'video_title',
        'video_id',
        'video_published_at',
        'comment_type',
        'parent_comment_id',
        'scraping_timestamp',
        'reported_count'  # kolom baru
    ]

    with open(filename, 'w', newline='', encoding='utf-8', buffering=8192) as output_file:
        dict_writer = csv.DictWriter(output_file, fieldnames=keys)
        dict_writer.writeheader()
        dict_writer.writerows(comments)
    print(f"📄 Semua data disimpan ke: {filename}")

def print_sample_data(comments, num_samples=3):
    """Menampilkan beberapa contoh data untuk verifikasi"""
    if comments:
        print(f"\n📋 Contoh {min(num_samples, len(comments))} data yang berhasil diambil:")
        print("-" * 80)
        for i, comment in enumerate(comments[:num_samples]):
            print(f"Data ke-{i+1}:")
            print(f"  Comment ID: {comment.get('comment_id', 'N/A')}")
            print(f"  Username: {comment.get('username', 'N/A')}")
            print(f"  Comment Type: {comment.get('comment_type', 'N/A')}")
            print(f"  Comment: {comment.get('comment', 'N/A')[:100]}...")
            print(f"  Scraping Time: {comment.get('scraping_timestamp', 'N/A')}")
            print("-" * 80)

if __name__ == "__main__":
    # Daftar video ID
    video_ids = [
        'baTRfdEEvzU',
        '7oXwbOvktYI',
        'E5VBTo4He7A',
        'ER9--NPlAWs',
        'fCbM3C2laOk',
        'pW3ktIo5aR4',
        'vnkAiwGxbk0',
        'gZu4DUHEnnA',
    ]

    # Filter video ID yang valid
    valid_video_ids = [vid for vid in video_ids if vid.strip()]

    print(f"🚀 Memulai scraping {len(valid_video_ids)} video dengan mode komprehensif...")
    print(f"📅 Waktu mulai scraping: {get_scraping_timestamp()}")
    start_time = time.time()

    all_comments = []
    for video_id in valid_video_ids:
        print(f"\n{'='*50}")
        print(f"Memproses video: {video_id}")
        print(f"{'='*50}")

        comments = get_comments_comprehensive(
            video_id,
            max_workers=3,
            include_replies=True,  # Set False jika tidak ingin replies
            max_pages=100  # Tingkatkan jika perlu
        )
        all_comments.extend(comments)

    end_time = time.time()
    print(f"\n⏰ Total waktu: {end_time - start_time:.2f} detik")
    print(f"📊 Total komentar: {len(all_comments)}")

    # Breakdown berdasarkan tipe
    parent_comments = [c for c in all_comments if c.get('comment_type') == 'parent']
    reply_comments = [c for c in all_comments if c.get('comment_type') == 'reply']

    print(f"📊 Komentar utama: {len(parent_comments)}")
    print(f"📊 Balasan komentar: {len(reply_comments)}")

    # Tampilkan contoh data
    print_sample_data(all_comments)

    # Simpan hasil
    if all_comments:
        # Buat nama file dengan timestamp
        timestamp_for_filename = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f'youtube_comments_{timestamp_for_filename}.csv'
        save_to_csv(all_comments, filename)

        print(f"\n✅ Scraping selesai!")
        print(f"📄 File tersimpan: {filename}")
        print(f"📊 Total records: {len(all_comments)}")
        print(f"🆔 Setiap komentar memiliki ID unik dan timestamp scraping")
    else:
        print("⚠️ Tidak ada komentar yang berhasil diambil")