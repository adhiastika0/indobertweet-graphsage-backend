from xml.parsers.expat import model
from sklearn.utils import resample
import pandas as pd
import re
import unicodedata
from torch import device
from transformers import AutoTokenizer, AutoModel
import numpy as np
import emoji
from typing import Optional
import torch
import random
from torch.utils.data import DataLoader, TensorDataset
from tqdm import tqdm
from sklearn.preprocessing import MinMaxScaler
import torch.nn as nn
import joblib
from sklearn.metrics.pairwise import cosine_similarity
from torch_geometric.data import Data
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv
from torch.nn import Linear
from torch_geometric.loader import NeighborLoader
from sklearn.metrics import classification_report, confusion_matrix

def preprocess_comment(instances: list) -> np.ndarray:
    import torch

    # Cek apakah CUDA tersedia
    print(f"CUDA available: {torch.cuda.is_available()}")

    # Cek jumlah GPU
    print(f"Number of GPUs: {torch.cuda.device_count()}")

    # Cek GPU yang sedang aktif
    if torch.cuda.is_available():
        print(f"Current GPU: {torch.cuda.current_device()}")
        print(f"GPU name: {torch.cuda.get_device_name()}")
        print(f"GPU memory allocated: {torch.cuda.memory_allocated() / 1024**3:.2f} GB")
        print(f"GPU memory cached: {torch.cuda.memory_reserved() / 1024**3:.2f} GB")
        
        # Informasi semua GPU
        for i in range(torch.cuda.device_count()):
            print(f"GPU {i}: {torch.cuda.get_device_name(i)}")
    # Ubah list of dict menjadi DataFrame
    new_df = pd.DataFrame(instances)

    # --- Fungsi mendeteksi apakah karakter termasuk emoji ---
    def is_emoji(c):
        codepoint = ord(c)
        return (
            0x1F600 <= codepoint <= 0x1F64F or  # emoticons
            0x1F300 <= codepoint <= 0x1F5FF or  # symbols & pictographs
            0x1F680 <= codepoint <= 0x1F6FF or  # transport & map
            0x2600  <= codepoint <= 0x26FF or   # misc symbols
            0x2700  <= codepoint <= 0x27BF or   # dingbats
            0x1F900 <= codepoint <= 0x1F9FF     # supplemental symbols
        )
    
    # --- Tambahkan fitur behavioral dari kolom 'comment' ---
    def extract_behavior_features(text):
        if pd.isna(text):
            return pd.Series([0, 0, 0, 0, 0])

        # Jumlah angka
        num_digits = sum(char.isdigit() for char in text)

        # Jumlah huruf kapital
        num_uppercase = sum(char.isupper() for char in text)

        # Panjang komentar
        comment_length = len(text)

        # Jumlah emoji
        num_emojis = sum(is_emoji(c) for c in text)

        # Jumlah karakter fancy (non-ASCII)
        num_fancy_chars = sum(ord(c) > 127 for c in text)

        return pd.Series([
            num_digits,
            num_uppercase,
            comment_length,
            num_emojis,
            num_fancy_chars
        ])

    # Terapkan fungsi ke seluruh komentar
    new_df[['num_digits', 'num_uppercase', 'comment_length', 'num_emojis', 'num_fancy_chars']] = new_df['comment'].apply(extract_behavior_features)

    def preprocess_comment(text):
        if pd.isna(text):
            return ''

        # 1. Hapus tag username seperti @@Tuaxxiya, @@admin123, @@user.name (termasuk simbol @@)
        text = re.sub(r'@\S+', '', text)

        # 2. Normalisasi Unicode (hilangkan font unik, emoji, dsb.)
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("utf-8", "ignore")

        # 3. Hilangkan simbol, emoji, tanda khusus (hanya sisakan huruf, angka, dan spasi)
        text = re.sub(r'[^\w\s]', '', text)

        # 4. Hapus angka
        # text = re.sub(r'\d+', '', text)

        # 5. Ubah jadi huruf kecil
        text = text.lower()

        # 6. Hapus spasi berlebih
        text = re.sub(r'\s+', ' ', text).strip()

        return text
    
    new_df['cleaned_comment'] = new_df['comment'].apply(preprocess_comment)

    tokenizer = AutoTokenizer.from_pretrained("indolem/indobertweet-base-uncased")
    model = AutoModel.from_pretrained("model-bert") 

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    # Param batch
    batch_size = 16

    # Siapkan semua teks
    texts = new_df['cleaned_comment'].fillna("").astype(str).tolist()

    # Tokenisasi sekaligus untuk semua
    tokenized = tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=128,
        return_tensors="pt"
    )

    # Buat DataLoader
    input_ids = tokenized['input_ids']
    attention_mask = tokenized['attention_mask']
    dataset = TensorDataset(input_ids, attention_mask)
    loader = DataLoader(dataset, batch_size=batch_size)

    # Proses per batch
    embeddings = []

    model.eval()
    with torch.no_grad():
        for batch in tqdm(loader, desc="Batch encoding"):
            input_ids_batch, attention_mask_batch = batch
            input_ids_batch = input_ids_batch.to(device)
            attention_mask_batch = attention_mask_batch.to(device)

            outputs = model(input_ids=input_ids_batch, attention_mask=attention_mask_batch)
            batch_embeddings = outputs.last_hidden_state.mean(dim=1)  # Mean pooling
            embeddings.extend(batch_embeddings.cpu().numpy())

    # Simpan ke DataFrame
    new_df['semantic_embedding'] = embeddings

    # === 1. Tentukan kolom numerik yang akan digunakan ===
    numeric_cols = ['account_age_gap_days', 'like_count', 'num_digits', 
                    'num_uppercase', 'comment_length', 'num_emojis', 'num_fancy_chars']

    # Load scaler yang sudah disimpan
    scaler_loaded = joblib.load('scaler_minmax.pkl')

    # === 3. Transform semua split dengan scaler yang sama ===
    new_scaled = scaler_loaded.transform(new_df[numeric_cols])

    # === 4. Konversi ke tensor ===
    new_tensor = torch.tensor(new_scaled, dtype=torch.float32)

    # Dense layer
    behavioral_dims = 32
    dense = nn.Sequential(
        nn.Linear(len(numeric_cols), behavioral_dims),
        nn.ReLU()
    )

    # Proses masing-masing tensor
    with torch.no_grad():
        new_numeric_embedding = dense(new_tensor)

    # Simpan kembali ke dataframe
    new_df['numeric_embedding'] = [x.numpy() for x in new_numeric_embedding]

    # Ubah tensor ke numpy
    embedding_array = new_numeric_embedding.numpy()

    # Buat kolom baru: 1 kolom = 1 array per baris
    new_df['numeric_embedding'] = [emb for emb in embedding_array]
    
    # Concatenate vektor per baris
    new_df['full_embedding'] = new_df.apply(
        lambda row: np.concatenate([row['semantic_embedding'], row['numeric_embedding']]),
        axis=1
    )

    # --- 1. Gabungkan semua data untuk fitur dan label node
    unseen_df = pd.concat([new_df], ignore_index=True)
    comment_ids = unseen_df['comment_id'].tolist()
    comment_id_to_idx = {cid: i for i, cid in enumerate(comment_ids)}

    unseen_df['comment_published_at'] = pd.to_datetime(unseen_df['comment_published_at'])

    # --- 2. Node features dan label
    x = torch.tensor(np.stack(unseen_df['full_embedding'].values), dtype=torch.float32)

    # --- 3. Inisialisasi daftar edge dan edge weight
    edges = []

    # --- 3A. USER SAME VIDEO EDGE
    for _, group in unseen_df.groupby(['channel_id', 'video_id']):
        ids = group['comment_id'].tolist()
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                u, v = comment_id_to_idx[ids[i]], comment_id_to_idx[ids[j]]
                edges.append((u, v))

    # --- 3B. USER HIGH FREQUENCY
    user_counts = unseen_df.groupby(['video_id', 'channel_id']).size().reset_index(name='count')
    video_avg = user_counts.groupby('video_id')['count'].mean().reset_index(name='avg_count')
    user_counts = user_counts.merge(video_avg, on='video_id')
    high_users = user_counts[user_counts['count'] >= user_counts['avg_count']]

    for _, row in high_users.iterrows():
        group = unseen_df[(unseen_df['video_id'] == row['video_id']) & (unseen_df['channel_id'] == row['channel_id'])]
        ids = group['comment_id'].tolist()
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                u, v = comment_id_to_idx[ids[i]], comment_id_to_idx[ids[j]]
                edges.append((u, v))

    # --- 3C. TEMPORAL EDGE ≤ 5 menit
    unseen_sorted = unseen_df.sort_values('comment_published_at')
    for video_id, group in unseen_sorted.groupby('video_id'):
        rows = group[['comment_id', 'comment_published_at']].values
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                if abs((rows[j][1] - rows[i][1]).total_seconds()) / 60 <= 5:
                    u, v = comment_id_to_idx[rows[i][0]], comment_id_to_idx[rows[j][0]]
                    edges.append((u, v))
                else:
                    break

        # --- 3D. SEMANTIC SIMILARITY EDGE ≥ threshold
        threshold = 0.8  # misalnya
        # Ambil semua komentar dari unseen_df
        semantic_matrix = np.stack(unseen_df['semantic_embedding'].values)
        similarity = cosine_similarity(semantic_matrix)
        unseen_ids = unseen_df['comment_id'].tolist()

        # Bangun edge berdasarkan similarity seluruh node
        for i in range(len(unseen_ids)):
            for j in range(i + 1, len(unseen_ids)):
                sim = similarity[i, j]
                if sim >= threshold:
                    u = comment_id_to_idx[unseen_ids[i]]
                    v = comment_id_to_idx[unseen_ids[j]]
                    edges.append((u, v))

        # --- 3E. FANCY CHAR EDGE: komentar dengan num_fancy_chars > 5
        fancy_df = unseen_df[unseen_df['num_fancy_chars'] > 5]
        fancy_ids = fancy_df['comment_id'].tolist()

        # Bangun edge fully connected antar node fancy
        for i in range(len(fancy_ids)):
            for j in range(i + 1, len(fancy_ids)):
                u = comment_id_to_idx[fancy_ids[i]]
                v = comment_id_to_idx[fancy_ids[j]]
                edges.append((u, v))

        # --- 4. Bangun edge_index dan edge_attr
        edge_index = torch.tensor(edges, dtype=torch.long).t().contiguous()

        # --- 5. Bangun PyG Data object dengan edge_attr
        data = Data(x=x, edge_index=edge_index)

        # --- 6. Buat mask untuk train, val, test
        def make_mask(df, size):
            mask = torch.zeros(size, dtype=torch.bool)
            for cid in df['comment_id']:
                idx = comment_id_to_idx[cid]
                mask[idx] = True
            return mask

        data.unseen_mask = make_mask(new_df, x.size(0))

        class GraphSAGE(torch.nn.Module):
            def __init__(self, in_channels, hidden_channels, out_channels):
                super().__init__()
                self.conv1 = SAGEConv(in_channels, hidden_channels, normalize=True)
                self.conv2 = SAGEConv(hidden_channels, out_channels, normalize=True)

            def forward(self, x, edge_index):
                x = self.conv1(x, edge_index)
                x = F.relu(x)
                x = self.conv2(x, edge_index)
                return x
            
        new_loader = NeighborLoader(
            data,
            input_nodes=data.unseen_mask,
            # num_neighbors=[15, 10],
            num_neighbors=[-1],
            batch_size=128,
            shuffle=False
        )

        # Pastikan kamu punya class GraphSAGE
        model = GraphSAGE(in_channels=data.num_node_features, hidden_channels=64, out_channels=2)
        model.load_state_dict(torch.load('./best_graphsage_model_V2.pt', map_location=device))
        model = model.to(device)

        model.eval()
        node_predictions = {}  # Track prediksi unik per node
        node_confidences_label1 = {}  # Track confidence untuk label 1 per node

        with torch.no_grad():
            for batch in new_loader:
                batch = batch.to(device)
                out = model(batch.x, batch.edge_index)
                
                # ✅ BENAR: Ambil hanya input nodes (yang mau diprediksi)
                input_nodes = batch.input_id[:batch.batch_size]
                
                # Hitung probabilitas dengan softmax
                probs = torch.softmax(out[:batch.batch_size], dim=1)
                preds = probs.argmax(dim=1)  # Prediksi untuk input nodes
                
                # Confidence bahwa data ini adalah label 1 (spam/promotional)
                confidence_label1 = probs[:, 1]  # Probabilitas untuk kelas 1
                
                # Simpan prediksi dan confidence unik (hindari duplikasi)
                for i, node_idx in enumerate(input_nodes):
                    node_idx = node_idx.item()
                    if node_idx not in node_predictions:
                        node_predictions[node_idx] = preds[i].item()
                        node_confidences_label1[node_idx] = confidence_label1[i].item()

        final_data = []

        for _, row in new_df.iterrows():
            comment_id = row['comment_id']
            comment = row['comment']
            node_idx = comment_id_to_idx.get(comment_id)
            if node_idx in node_predictions:
                prediction = node_predictions[node_idx]
                confidence_label1 = node_confidences_label1[node_idx]
                final_data.append({
                    "comment_id": comment_id,
                    "prediction": int(prediction),
                    "confidence": round(confidence_label1, 4),
                    "comment": comment
                })

    return {"data": final_data}
