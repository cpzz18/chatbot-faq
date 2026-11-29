# Asisten FAQ Kesehatan Mental (Hybrid RAG + ML Naive Bayes + Multi-Provider LLM)

## Masalah yang diselesaikan
Banyak masyarakat dan mahasiswa mencari informasi kesehatan mental lewat mesin pencari atau LLM umum tanpa kendali konteks, sehingga rawan mengalami halusinasi atau salah informasi medis. Selain itu, sumber FAQ kredibel di repositori terbuka umumnya berbahasa Inggris dan memiliki panjang penjelasan sangat bervariasi (`16` hingga `1.441` kata), sehingga metode pencocokan kata standar sering bias terhadap panjang dokumen. Aplikasi web berbasis **Django + React** ini menyediakan pencarian **Hybrid RAG lintas bahasa (Indonesia ↔ Inggris)** yang terikat ketat pada dataset Kaggle terverifikasi, disertai klasifikasi topik otomatis, deteksi darurat krisis, dan panel pembuktian kutipan dataset asli.

## Dataset
- **Sumber:** [Mental Health FAQ for Chatbot — Kaggle](https://www.kaggle.com/datasets/narendrapasath/mental-health-faq-for-chatbot) oleh Narendra Prasath (dikompilasi dari Mental Health America, The Kim Foundation, dan HeretoHelp).
- **Lisensi:** Terbuka untuk tujuan riset & edukasi (sesuai ketentuan publikasi dataset Kaggle sumber terbuka; atribusi sumber asli dipertahankan).
- **Jumlah data:** **98 pasang tanya-jawab** (`Question_ID`, `Questions`, `Answers`), `0` nilai kosong, panjang jawaban bervariasi **90× lipat (`16`–`1.441` kata, median `195` kata)**, dibagi menjadi **4 kategori topik**:
  - `Konsep Dasar & Gejala` (26 entri)
  - `Terapi, Obat & Layanan` (32 entri)
  - `Dukungan Diri & Krisis` (31 entri)
  - `Zat Adiktif & Gaya Hidup` (9 entri)
- **Preprocessing (`faq/management/commands/seed_faqs.py` & `faq/services/cache.py`):**
  1. Perbaikan *mojibake* UTF-8 pada **70 dari 98 baris** dataset mentah Kaggle (`â€™ -> '`, smart quotes & tanda hubung -> ASCII).
  2. Lokalisasi 98 judul pertanyaan ke Bahasa Indonesia ([faq/data/questions_id.json](faq/data/questions_id.json)) sementara judul Inggris asli disimpan di kolom `question_en`.
  3. Case folding, regex cleaning, penghapusan stopwords Indonesia + Inggris (`_RAG_STOPWORDS`), dan ekspansi sinonim klinis lintas bahasa (`_RAG_SYNONYMS`).

## Metode
Proyek ini menggabungkan dua teknik Sistem Cerdas dengan pembeda metode yang jelas dari mini proyek sebelumnya (yang hanya memakai TF-IDF dasar):
1. **Hybrid Retrieval-Augmented Generation (`PureTfidfIndex` + `PureBm25Index`):**
   - Menggabungkan **Cosine TF-IDF (bobot 55%)** dan **Okapi BM25 (`k1=1.5, b=0.75`, bobot 45%)** dengan gate *out-of-domain* `min_score = 0.15` ([faq/services/rag.py](faq/services/rag.py)). Normalisasi panjang dokumen BM25 mengatasi ketimpangan panjang teks jawaban Kaggle (`16` vs `1.441` kata).
   - Top-3 konteks dikirim ke LLM multi-provider BYOK (*Gemini, OpenAI, Groq, Claude, OpenRouter, DeepSeek*) dengan pagar etika medis (dilarang mendiagnosis/meresepkan obat, menjawab sesuai bahasa penanya ID/EN, dan fallback otomatis bila tanpa API key).
2. **ML Category Classifier (`PureMultinomialNB`):**
   - Klasifikasi topik pertanyaan otomatis menggunakan **Multinomial Naive Bayes** (Laplace smoothing `alpha=1.0`) yang dievaluasi dengan **Stratified Train/Test Split 80:20** (`seed=42`).
3. **Fitur Baru Khusus Domain Kesehatan Mental:**
   - **Kartu Tanggap Krisis (*Crisis Guardrail Banner*):** Otomatis muncul bila pertanyaan terkait bunuh diri / menyakiti diri dengan rujukan darurat **Kemenkes RI 119 ext. 8**.
   - **Inspektor Bukti Sumber Kaggle:** Tombol `Lihat Bukti Kaggle` di bawah setiap jawaban untuk mengecek kutipan teks asli bahasa Inggris beserta skor `Hybrid`, `TF-IDF`, dan `BM25`.

## Hasil & evaluasi

### 1. Perbandingan Metode Retrieval (18 Kasus Uji RAG)
| Metode Retrieval | Top-1 Accuracy | Recall@3 (Konteks LLM) | Out-of-Domain Rejection | Rata-rata Skor Top-1 |
| :--- | :---: | :---: | :---: | :---: |
| TF-IDF Cosine (Dasar) | 92.9% (13/14) | 100.0% | 100.0% (4/4) | 0.7193 |
| Okapi BM25 (`k1=1.5, b=0.75`) | **100.0% (14/14)** | 100.0% | 100.0% (4/4) | 0.9201 |
| **Hybrid Fusion (0.55 TF-IDF + 0.45 BM25)** | **100.0% (14/14)** | **100.0%** | **100.0% (4/4)** | **0.8097** |

### 2. Evaluasi ML Category Classifier (`Multinomial Naive Bayes · 80:20 Stratified Split`)
- **Pembagian Data:** `79` latih (80%) / `19` uji (20%) | **Accuracy:** **78.9%** | **Macro-F1:** **77.5%**

| Kategori | Precision | Recall | F1-Score | Support (Data Uji) |
| :--- | :---: | :---: | :---: | :---: |
| `Konsep Dasar & Gejala` | 100.0% | 100.0% | 100.0% | 5 |
| `Terapi, Obat & Layanan` | 100.0% | 66.7% | 80.0% | 6 |
| `Dukungan Diri & Krisis` | 80.0% | 66.7% | 72.7% | 6 |
| `Zat Adiktif & Gaya Hidup` | 40.0% | 100.0% | 57.1% | 2 |

### 3. Tabel Kasus Uji Hybrid RAG (`python manage.py evaluate_rag`)
| ID | Tipe | Query Uji | Rank | Hybrid | TF-IDF | BM25 | Status |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| TC-01 | Direct (EN) | `What does it mean to have a mental illness?` | Top-1 | 0.5971 | 0.4882 | 0.7301 | PASS |
| TC-02 | Direct (EN) | `What's the difference between CBT and DBT?` | Top-1 | 0.9225 | 0.9037 | 0.9455 | PASS |
| TC-03 | Direct (EN) | `What is binge-eating disorder?` | Top-1 | 0.8777 | 0.8724 | 0.8842 | PASS |
| TC-04 | Direct (EN) | `What is the evidence on vaping?` | Top-1 | 0.8758 | 0.8638 | 0.8904 | PASS |
| TC-05 | Cross-Lingual (ID) | `Apa perbedaan antara psikiater dan psikolog?` | Top-1 | 0.6555 | 0.4410 | 0.9177 | PASS |
| TC-06 | Cross-Lingual (ID) | `Apa beda kesedihan biasa dengan depresi?` | Top-1 | 0.8305 | 0.7307 | 0.9525 | PASS |
| TC-07 | Cross-Lingual (ID) | `Apa perbedaan kecemasan dan stres?` | Top-1 | 0.8331 | 0.7389 | 0.9483 | PASS |
| TC-08 | Cross-Lingual (ID) | `Apa saja tanda bahaya gejala gangguan mental?` | Top-1 | 0.8653 | 0.7899 | 0.9575 | PASS |
| TC-09 | Cross-Lingual (ID) | `Bagaimana cara menangani pikiran bunuh diri?` | Top-1 | 0.7176 | 0.5551 | 0.9161 | PASS |
| TC-10 | Cross-Lingual (ID) | `Apa perbedaan kecanduan narkoba zat adiktif dan penggunaan biasa?` | Top-1 | 0.8125 | 0.6901 | 0.9621 | PASS |
| TC-11 | Cross-Lingual (ID) | `Bagaimana cara menjaga koneksi sosial jika merasa kesepian?` | Top-1 | 0.7762 | 0.6384 | 0.9446 | PASS |
| TC-12 | Cross-Lingual (ID) | `Bagaimana status legal minyak CBD?` | Top-1 | 0.9110 | 0.8814 | 0.9471 | PASS |
| TC-13 | Parafrase (ID/EN) | `apakah penyakit mental bisa pulih atau sembuh?` | Top-1 | 0.8205 | 0.7190 | 0.9445 | PASS |
| TC-14 | Parafrase (ID/EN) | `bedanya psikosis dan skizofrenia apa ya` | Top-1 | 0.8399 | 0.7576 | 0.9406 | PASS |
| TC-15 | Out-of-Domain | `resep nasi goreng kampung pedas enak` | `no_context` | 0.0000 | 0.0000 | 0.0000 | PASS (Ditolak) |
| TC-16 | Out-of-Domain | `harga tiket pesawat jakarta bali besok` | `no_context` | 0.0000 | 0.0000 | 0.0000 | PASS (Ditolak) |
| TC-17 | Boundary (Empty) | *(string kosong)* | `no_context` | 0.0000 | 0.0000 | 0.0000 | PASS (Ditolak) |
| TC-18 | Boundary (Punctuation) | `??? !!!` | `no_context` | 0.0000 | 0.0000 | 0.0000 | PASS (Ditolak) |

## Cara menjalankan
Aplikasi dapat dijalankan secara lokal memakai SQLite (tanpa perlu PostgreSQL maupun API key wajib):

```bash
# 1. Instal dependensi Python (di environment conda/venv aktif)
pip install -r requirements.txt

# 2. Terapkan migrasi & muat 98 data Kaggle ter-preprocess ke SQLite
DB_ENGINE=sqlite python manage.py migrate
DB_ENGINE=sqlite python manage.py seed_faqs

# 3. Jalankan server Django (otomatis menyajikan React bundle di faq/static/spa/)
DB_ENGINE=sqlite python manage.py runserver
# Buka browser: http://127.0.0.1:8000/

# 4. Jalankan evaluasi perbandingan metode RAG + ML 80:20 & unit tests
DB_ENGINE=sqlite python manage.py evaluate_rag
DB_ENGINE=sqlite python manage.py test --verbosity=2
```
*(Seluruh metrik perbandingan TF-IDF vs BM25 vs Hybrid serta evaluasi ML Naive Bayes juga dapat dilihat langsung lewat tombol **Evaluasi RAG** di pojok kanan atas aplikasi maupun di notebook [notebooks/evaluasi_rag_mental_health.ipynb](notebooks/evaluasi_rag_mental_health.ipynb)).*

## Refleksi singkat
- **Yang berhasil:** Penambahan **Okapi BM25** ke skema **Hybrid Fusion** terbukti mendongkrak **Top-1 Accuracy dari `92.9%` menjadi `100.0%`** pada 18 uji kasus (berhasil memulihkan kasus `TC-01` *"What does it mean to have a mental illness?"* karena normalisasi panjang dokumen BM25 menangani jawaban Kaggle yang berkisar `16`–`1.441` kata). Fitur **Kartu Darurat Krisis** dan **Bukti Sumber Asli Kaggle** juga membuat aspek etika medis dan anti-halusinasi transparan langsung di UI.
- **Keterbatasan:** Pada evaluasi ML *Naive Bayes* (`80:20` split), akurasi baru berada di **`78.9%`** karena mengalami *class imbalance* pada kelas minoritas (`Zat Adiktif & Gaya Hidup` hanya `9` entri atau `2` sampel uji sehingga Precision turun ke `40%`), serta pengindeksan leksikal masih bertumpu pada daftar `_RAG_SYNONYMS` untuk kata gaul baru. Untuk mode tanpa API key (*Fallback*), teks isi jawaban (`Answers`) masih memakai bahasa Inggris asli dataset.
- **Rencana perbaikan:** Menyeimbangkan proporsi data (*oversampling* / menambah entri FAQ kelas minoritas), mengintegrasikan *dense vector embeddings* untuk pemahaman makna tanpa bergantung pada kamus sinonim manual, serta menyediakan ringkasan jawaban terkurasi dalam Bahasa Indonesia pada mode fallback.
