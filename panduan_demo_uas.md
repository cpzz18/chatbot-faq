# Panduan Demo Video & Penjelasan Kode UAS — Asisten FAQ Kesehatan Mental

- **Target Durasi:** Minimal **5 menit**, maksimal **10 menit** (estimasi skrip ini **±7,5–8,5 menit**).
- **Acuan Rubrik:** Modul 15 UAS Sistem Cerdas (Fungsionalitas 10, Data & Metode 8, Evaluasi 6, Pemahaman Kode 10, README 4, Presentasi 2 — total 40 poin).

---

## Latar Belakang, Alasan Pemilihan & Gambaran Proyek

### A. Alasan Memilih Proyek & Metode Ini
1. **Kebutuhan Informasi Kesehatan Mental yang Aman (Anti-Halusinasi):**
   Masyarakat dan mahasiswa sering mencari informasi soal stres, kecemasan, depresi, hingga krisis psikologis lewat mesin pencari atau LLM umum. Tanpa kontrol referensi, LLM umum rawan berhalusinasi, memberi diagnosis sembarangan, atau mencampur fakta klinis. Pendekatan **RAG (*Retrieval-Augmented Generation*)** memaksa jawaban AI tetap terikat pada sumber FAQ yang terverifikasi.
2. **Mengatasi Kendala Bahasa & Ketimpangan Panjang Dataset Terbuka:**
   Dataset kredibel *Mental Health FAQ for Chatbot* dari Kaggle berisi **98 pasang tanya-jawab** yang seluruhnya berbahasa Inggris, dengan panjang jawaban sangat bervariasi (**16 hingga 1.441 kata**, median **195 kata**). Metode pencarian kata standar (*TF-IDF Cosine*) cenderung bias terhadap dokumen pendek sehingga gagal menaikkan jawaban komprehensif pada kasus tertentu. Oleh karena itu ditambahkan **Okapi BM25** menjadi skema **Hybrid Fusion** agar normalisasi panjang dokumen berjalan akurat sekaligus mendukung pertanyaan dwibahasa (**Indonesia ↔ Inggris**).
3. **Aspek Etika Medis & Transparansi Bukti:**
   Domain kesehatan mental menyangkut keselamatan pengguna. Sistem dilengkapi **Kartu Darurat Krisis** (otomatis menampilkan kontak **Kemenkes RI 119 ekstensi 8** saat muncul indikasi bunuh diri/menyakiti diri) dan tombol **`Lihat Bukti Kaggle`** agar pengguna bisa mengecek langsung kutipan asli bahasa Inggris beserta skor matematisnya.
4. **Pengembangan Jelas dari Mini Proyek Sebelumnya (Syarat UAS Modul 15):**
   Berbeda dari mini proyek kelompok sebelumnya (FAQ informasi Prodi TI dengan TF-IDF tunggal), versi proyek akhir individu ini mengganti total domain/dataset dan menambah metode baru (**Hybrid BM25 + TF-IDF** serta **ML Multinomial Naive Bayes**) beserta fitur keselamatan pengguna.

### B. Gambaran Umum Proyek & Alur Kerja Sistem

- **Nama Aplikasi:** Asisten FAQ Kesehatan Mental (*Mental Health FAQ Chatbot*).
- **Sumber Dataset:** *Mental Health FAQ for Chatbot* oleh Narendra Prasath (Kaggle — dikompilasi dari Mental Health America, The Kim Foundation, dan HeretoHelp), total **98 entri FAQ** yang dibagi menjadi **4 kategori topik**:
  - `Konsep Dasar & Gejala` (26 entri)
  - `Terapi, Obat & Layanan` (32 entri)
  - `Dukungan Diri & Krisis` (31 entri)
  - `Zat Adiktif & Gaya Hidup` (9 entri)
- **Alur Kerja End-to-End (*Input → Proses → Output*):**
  1. **Ingestion & Preprocessing (`seed_faqs.py` & `cache.py`):** Perbaikan karakter *mojibake* UTF-8 pada **70/98 baris** CSV, lokalisasi 98 judul ke Bahasa Indonesia (`questions_id.json`) sambil menyimpan judul asli di `question_en`, pembersihan tanda baca, penghapusan *stopwords* ID+EN, dan ekspansi sinonim klinis lintas bahasa (`_RAG_SYNONYMS`).
  2. **Klasifikasi Topik Otomatis — ML (`classifier.py`):** Setiap pertanyaan pengguna diklasifikasikan otomatis ke salah satu dari 4 kategori memakai **Multinomial Naive Bayes** (`PureMultinomialNB`, `alpha=1.0`). Model dievaluasi dengan **Stratified Train/Test Split 80:20 (`79` latih / `19` uji, `seed=42`)** dan menghasilkan **Accuracy 78,9%** serta **Macro-F1 77,5%**.
  3. **Pencarian Konteks Hybrid — RAG (`cache.py` & `rag.py`):** Sistem mencocokkan pertanyaan memakai fusi **55% TF-IDF Cosine + 45% Okapi BM25 (`k1=1.5, b=0.75`)**. Query di luar domain ditolak lebih dulu lewat *gate* `max_tfidf < 0.15` (`no_context`). Pada **18 kasus uji**, skema Hybrid menaikkan Top-1 Accuracy dari `92,9%` (TF-IDF dasar) menjadi **`100,0%`**, Recall@3 **`100,0%`**, dan penolakan *out-of-domain* **`100,0%`**.
  4. **Generasi Jawaban, Guardrail & Keamanan (`llm.py` & `views.py`):** Top-3 konteks dikirim ke Multi-Provider LLM BYOK (*Gemini, Groq, OpenAI, Anthropic, OpenRouter, DeepSeek*) lewat header HTTP *ephemeral* `X-LLM-API-Key` (tanpa disimpan ke DB/session; tersedia mode *fallback* lokal bila tanpa key). Output backend menyertakan flag `is_crisis`, prediksi topik ML, dan cuplikan `sources`.
  5. **Antarmuka Web (`frontend/`):** React 19 + TypeScript + Tailwind CSS v4 (dibundle ke `faq/static/spa/`) menyediakan katalog sidebar 98 topik, banner darurat krisis, panel **`Lihat Bukti Kaggle`**, dan modal **`Evaluasi RAG`** 2 tab.

### C. Ringkasan Pembeda vs Mini Proyek Sebelumnya

| Aspek | Mini Proyek Sebelumnya | Proyek Akhir UAS (Sekarang) |
| :--- | :--- | :--- |
| **Dataset** | FAQ internal Prodi TI | Dataset terbuka Kaggle `Mental_Health_FAQ.csv` (98 QA) |
| **Bahasa Korpus** | Monolingual (Indonesia) | Lintas bahasa (Tanya **ID/EN** ↔ Korpus **EN**, UI **ID**) |
| **Metode Retrieval** | TF-IDF Cosine dasar | **Hybrid Fusion** (`0.55 TF-IDF + 0.45 Okapi BM25`) + OOD Gate |
| **Model Machine Learning** | Belum ada | **Multinomial Naive Bayes** (`80:20 Stratified Split`) |
| **Fitur Keselamatan & UI** | Bubble chat standar | **Banner Darurat Krisis 119** + **Bukti Kaggle** + **Modal Evaluasi 2 Tab** |

### D. Penjelasan Singkat Konsep Inti (Hybrid RAG, BM25, Naive Bayes, dll.)

| Konsep / Istilah | Penjelasan Singkat & Fungsinya di Proyek Ini |
| :--- | :--- |
| **RAG (*Retrieval-Augmented Generation*)** | Arsitektur yang membuat LLM menjawab pertanyaan **hanya berdasarkan dokumen rujukan yang diambil terlebih dahulu** (Top-3 FAQ Kaggle), bukan mengandalkan ingatan bebas model, sehingga risiko halusinasi jauh berkurang. |
| **TF-IDF Cosine (`PureTfidfIndex`)** | Pembobotan kata (*unigram + bigram*) berdasarkan seberapa sering muncul di dokumen tertentu tetapi jarang di seluruh dataset, lalu dihitung sudut kemiripan (*cosine similarity*) antara query dan FAQ. |
| **Okapi BM25 (`PureBm25Index`)** | Algoritma pencarian teks probabilistik dengan parameter `k1=1.5` (membatasi pengaruh pengulangan kata berlebihan) dan `b=0.75` (menormalkan panjang dokumen terhadap rata-rata korpus `avgdl`). Hasilnya dinormalisasi via `raw / (raw + 5.0)`. Sangat membantu karena panjang jawaban Kaggle bervariasi dari 16 hingga 1.441 kata. |
| **Hybrid RAG / Fusion (`0.55 + 0.45`)** | Menggabungkan skor **55% TF-IDF Cosine + 45% Okapi BM25** di `retrieve_faqs()`. Gabungan ini menyatukan presisi kata kunci TF-IDF dan keadilan panjang dokumen BM25, mendongkrak Top-1 Accuracy dari `92,9%` menjadi **`100,0%`**. |
| **Out-of-Domain (OOD) Gate (`0.15`)** | Pagar penyaring awal (`max_tfidf < 0.15`) di `rag.py`. Jika kemiripan tertinggi TF-IDF di bawah ambang `0,15`, query langsung ditolak (`no_context`) sebelum sempat dijawab LLM (mis. pertanyaan *"resep nasi goreng"*). |
| **Cross-Lingual Sinonim (`_RAG_SYNONYMS`)** | Ekspansi kata Indonesia ke istilah Inggris klinis saat preprocessing (`normalize_rag_text`), misal `cemas` → `anxiety`, `bunuh` → `suicide`, agar pertanyaan Bahasa Indonesia akurat mencari isi dataset Kaggle Bahasa Inggris. |
| **Multinomial Naive Bayes (`PureMultinomialNB`)** | Model *Machine Learning* klasifikasi teks berbasis probabilitas Bayes di ruang logaritma (`math.log` agar stabil) dengan Laplace smoothing `alpha=1.0`. Dipakai untuk menebak kategori topik pertanyaan otomatis (`Accuracy 78,9%`, `Macro-F1 77,5%`). |
| **Stratified Split `80:20`** | Pembagian 98 data menjadi **79 latih (80%)** dan **19 uji (20%)** sambil mempertahankan proporsi jumlah tiap kategori agar kelas kecil (`Zat Adiktif & Gaya Hidup`) tetap ikut teruji. |
| **BYOK Ephemeral & Fallback** | *Bring Your Own Key*: pengguna dapat memakai API key sendiri (*Gemini, Groq, OpenAI, Claude, OpenRouter, DeepSeek*) lewat header sementara `X-LLM-API-Key` tanpa disimpan ke DB/session. Jika kosong, sistem otomatis memakai mode `fallback_faq` langsung dari dataset. |
| **Crisis Guardrail (`_is_crisis_topic`)** | Pengaman etika khusus kesehatan mental: jika query atau FAQ terambil mengandung penanda krisis/bunuh diri, UI otomatis menampilkan banner darurat **Kemenkes RI 119 ekstensi 8**. |

---

## 0. Checklist Persiapan Sebelum Rekam (30 Detik)

1. **Jalankan server lokal** (pastikan sudah aktif di `http://127.0.0.1:8000/`):
   ```bash
   cd "/home/chand/Documents/Kuliah/sistem cerdas/lab/mini_proyek_faq"
   python manage.py runserver
   ```
2. **Buka Browser** ke `http://127.0.0.1:8000/`:
   - Pastikan API key (mis. Groq) sudah terisi bila ingin demo jawaban LLM langsung (atau kosongkan bila ingin demo mode *fallback* lokal).
   - Klik **`Bersihkan`** agar riwayat chat kosong saat mulai rekam.
3. **Buka Tab Editor Kode** secara berurutan agar mudah berpindah:
   - `faq/management/commands/seed_faqs.py`
   - `faq/services/cache.py`
   - `faq/services/rag.py`
   - `faq/services/classifier.py`
   - `faq/services/llm.py`
   - `faq/views.py`
   - `frontend/src/components/ChatMessageBubble.tsx`
   - `README.md` & `notebooks/evaluasi_rag_mental_health.ipynb`
4. **Siapkan Terminal** di folder `mini_proyek_faq` dengan perintah siap pakai:
   ```bash
   DB_ENGINE=sqlite python manage.py evaluate_rag
   ```

---

## 1. Pembukaan, Masalah & Pembeda UAS (`00:00 – 00:50` | ±50 detik)

- **`[LAYAR]`** Tampilkan halaman awal web `http://127.0.0.1:8000/`.
- **`[UCAPKAN]`**
  > "Halo, saya Chand. Pada video ini saya akan mendemokan proyek akhir individu Sistem Cerdas saya, yaitu **Asisten FAQ Kesehatan Mental berbasis Hybrid RAG, Machine Learning Naive Bayes, dan Multi-Provider LLM**.
  >
  > Masalah yang diangkat adalah rawannya halusinasi saat orang bertanya soal kesehatan mental ke LLM umum tanpa referensi terkurasi. Di sisi lain, dataset FAQ terpercaya seperti *Mental Health FAQ* di Kaggle berbahasa Inggris dan panjang jawabannya sangat timpang, dari **16 kata sampai 1.441 kata**.
  >
  > Dibandingkan mini proyek sebelumnya, proyek UAS ini memiliki **tiga pembeda utama**:
  > 1. **Dataset baru** dari Kaggle berisi **98 tanya-jawab** kesehatan mental yang judul dan pencariannya dilokalkan ke Bahasa Indonesia.
  > 2. **Metode baru**: peningkatan dari TF-IDF tunggal menjadi **Hybrid Retrieval (TF-IDF + Okapi BM25)** serta penambahan model **Multinomial Naive Bayes** dengan split **80:20**.
  > 3. **Fitur UI baru**: **Kartu Darurat Krisis**, **Inspektor Bukti Kaggle**, dan **Modal Evaluasi 2 Tab**."

---

## 2. Demo Langsung Aplikasi Web (`00:50 – 03:20` | ±2 menit 30 detik)

### 2A. Sidebar Katalog & Pencarian Dwibahasa (`00:50 – 01:15`)
- **`[LAYAR]`** Arahkan kursor ke sidebar kiri, ketik kata `kecemasan` di kolom cari sidebar, tunjukkan hasil filter, lalu hapus kembali teks pencariannya.
- **`[UCAPKAN]`**
  > "Di sidebar kiri terdapat 98 pertanyaan dari dataset Kaggle yang sudah diterjemahkan ke Bahasa Indonesia dan dibagi menjadi 4 kategori: *Konsep Dasar & Gejala*, *Terapi, Obat & Layanan*, *Dukungan Diri & Krisis*, serta *Zat Adiktif & Gaya Hidup*. Kolom pencarian di atas mendukung kata kunci dwibahasa Indonesia maupun Inggris."

### 2B. Uji Pertanyaan Indonesia + Badge ML + Bukti Kaggle (`01:15 – 02:00`)
- **`[LAYAR]`** Ketik di kolom chat lalu kirim:
  ```text
  Apa perbedaan antara psikiater dan psikolog?
  ```
  Setelah balasan muncul, sorot badge `ML Topik` di atas bubble, lalu klik tombol **`Lihat Bukti Kaggle (3)`**.
- **`[UCAPKAN]`**
  > "Ketika saya bertanya dalam Bahasa Indonesia, model Naive Bayes langsung memprediksi kategori topik pertanyaan pada badge di atas bubble jawaban. Sistem kemudian mengambil 3 referensi paling relevan dari korpus Inggris Kaggle dan merangkumnya dalam Bahasa Indonesia.
  >
  > Jika saya klik tombol **Lihat Bukti Kaggle**, pengguna bisa mengecek pertanyaan Inggris aslinya (`question_en`), cuplikan isi dataset, serta rincian skor **Hybrid**, **TF-IDF**, dan **BM25** sehingga sumber informasinya transparan."

### 2C. Uji Banner Darurat Krisis & Penolakan Out-of-Domain (`02:00 – 02:45`)
- **`[LAYAR]`**
  1. Kirim query krisis:
     ```text
     Bagaimana cara menangani pikiran bunuh diri?
     ```
     Tunjuk banner kuning **Kemenkes RI 119 (ekstensi 8)**.
  2. Kirim query di luar topik:
     ```text
     resep nasi goreng kampung pedas enak
     ```
     Tunjuk status **`Di Luar Cakupan`**.
- **`[UCAPKAN]`**
  > "Untuk topik sensitif seperti keinginan bunuh diri, sistem otomatis memunculkan kartu darurat berisi rujukan **Kemenkes RI 119 ekstensi 8** di atas jawaban.
  >
  > Sebaliknya, jika saya menanyakan hal di luar kesehatan mental—misalnya resep nasi goreng—sistem langsung menolak dengan status **Di Luar Cakupan** agar LLM tidak mengarang jawaban."

### 2D. Modal Evaluasi 2 Tab (`02:45 – 03:20`)
- **`[LAYAR]`** Klik tombol **`Evaluasi RAG`** di pojok kanan atas -> tampilkan Tab **Hybrid RAG** -> klik Tab **ML Classifier**.
- **`[UCAPKAN]`**
  > "Di modal **Evaluasi RAG** ini tersaji hasil pengujian lengkap. Pada Tab pertama, TF-IDF dasar hanya mencapai Top-1 Accuracy **92,9%** karena gagal pada kasus `TC-01`. Setelah digabung dengan Okapi BM25 menjadi **Hybrid Fusion**, Top-1 naik menjadi **100%** (14 dari 14), Recall@3 **100%**, dan penolakan luar domain **100%** dengan rata-rata skor **0,8097**.
  >
  > Pada Tab kedua, **ML Classifier** menampilkan hasil Multinomial Naive Bayes pada split *stratified* **80:20**—79 data latih dan 19 data uji—dengan Accuracy **78,9%** dan Macro-F1 **77,5%**."

---

## 3. Penjelasan Kode Inti (`03:20 – 06:30` | ±3 menit 10 detik)

*(Berpindah ke Editor Kode, ikuti alur: Preprocessing → Hybrid RAG → ML Naive Bayes → Guardrail & API → UI)*

### 3A. Preprocessing Dataset & Sinonim Lintas Bahasa (`03:20 – 04:00`)
- **`[LAYAR]`** Buka `faq/management/commands/seed_faqs.py` (L11–100) lalu pindah ke `faq/services/cache.py` (`normalize_rag_text`, L253–264).
- **`[UCAPKAN]`**
  > "Masuk ke bagian kode. Pertama di `seed_faqs.py`, file mentah Kaggle mengandung artefak encoding rusak (*mojibake*) pada 70 dari 98 baris. Jadi `_MOJIBAKE_MAP` dan fungsi `clean_dataset_text()` di baris 79 membersihkan karakter rusak tersebut, lalu `classify_faq_category()` di baris 93 memetakannya ke 4 kategori.
  >
  > Selanjutnya di `cache.py` fungsi `normalize_rag_text()` baris 253 membersihkan tanda baca, membuang *stopwords* Indonesia–Inggris, dan memperluas istilah medis melalui kamus `_RAG_SYNONYMS` supaya pertanyaan Bahasa Indonesia bisa cocok dengan dokumen Bahasa Inggris."

### 3B. Hybrid Retrieval: TF-IDF + Okapi BM25 (`04:00 – 04:55`)
- **`[LAYAR]`** Tetap di `faq/services/cache.py` tunjuk `PureTfidfIndex` (L339–393), `PureBm25Index` (L396–442), dan `get_retrieval_bundle()` (L445–489). Lalu buka `faq/services/rag.py` (L8–74).
- **`[UCAPKAN]`**
  > "Untuk retrieval di `cache.py`, ada dua indeks yang dibangun tanpa library eksternal berat: `PureTfidfIndex` dengan unigram plus bigram, dan pembeda barunya `PureBm25Index` dengan parameter `k1=1.5` dan `b=0.75`. BM25 menormalkan panjang dokumen terhadap rata-rata panjang korpus `avgdl` di baris 430—penting karena jawaban Kaggle berkisar dari 16 sampai 1.441 kata—lalu disaturasikan ke rentang 0 sampai 1 lewat `raw / (raw + 5.0)`. Keduanya di-*cache* sekaligus dalam `get_retrieval_bundle()` dengan bobot teks lebih tinggi pada judul pertanyaan.
  >
  > Di `rag.py` fungsi `retrieve_faqs()`, pertama ada **gate TF-IDF** `max_tfidf < min_score` (0,15) di baris 33 untuk langsung menolak pertanyaan *out-of-domain*, lalu skor akhir dihitung memakai fusi **55% TF-IDF + 45% BM25** di baris 42–45."

### 3C. ML Category Classifier — Multinomial Naive Bayes (`04:55 – 05:40`)
- **`[LAYAR]`** Buka `faq/services/classifier.py` tunjuk `PureMultinomialNB` (L20–80), `_stratified_split()` (L90–106), dan `_ensure_classifier_bundle()` (L109–179).
- **`[UCAPKAN]`**
  > "Pembeda kedua ada di `classifier.py`. Kelas `PureMultinomialNB` mengimplementasikan Multinomial Naive Bayes dengan Laplace smoothing `alpha=1.0`. Perhitungan probabilitas dilakukan di ruang logaritma (`math.log`) agar tidak terjadi *floating-point underflow* saat mengalikan banyak probabilitas kata, lalu dinormalisasi menjadi persentase lewat softmax di baris 69–72.
  >
  > Untuk evaluasi, `_stratified_split()` membagi 98 entri secara *stratified* **80:20** (`seed=42`) menjadi 79 data latih dan 19 data uji, kemudian `_ensure_classifier_bundle()` menghitung True Positive, False Positive, dan False Negative untuk mendapatkan Accuracy, Macro-F1, serta skor per kategori."

### 3D. Prompt Etika, Crisis Guardrail, Endpoint Django & UI (`05:40 – 06:30`)
- **`[LAYAR]`** Buka `faq/services/llm.py` (`_is_crisis_topic` L244–253 & `_build_rag_prompt` L306–342), `faq/views.py` (`chat_api` L260–318), dan sekilas `frontend/src/components/ChatMessageBubble.tsx` (L40–159).
- **`[UCAPKAN]`**
  > "Di `llm.py`, `_is_crisis_topic()` memeriksa penanda krisis bunuh diri baik dari query maupun FAQ yang terambil. Sementara `_build_rag_prompt()` memaksa LLM menjawab hanya dari konteks Top-3, mengikuti bahasa penanya, serta melarang diagnosis atau peresepan obat.
  >
  > Di `views.py` pada endpoint `chat_api()`, ada rate limiting 30 request per menit per IP, dan API key pengguna dikirim secara *ephemeral* lewat header `X-LLM-API-Key` di baris 260 tanpa pernah disimpan ke database maupun session. Terakhir di React `ChatMessageBubble.tsx`, field `is_crisis`, `predicted_category`, dan `sources` dirender menjadi banner darurat, badge ML, serta panel **Lihat Bukti Kaggle**."

---

## 4. Evaluasi Terminal, Notebook, README & Refleksi (`06:30 – 07:45` | ±1 menit 15 detik)

- **`[LAYAR]`**
  1. Buka Terminal dan jalankan:
     ```bash
     DB_ENGINE=sqlite python manage.py evaluate_rag
     ```
  2. Tampilkan sekilas `notebooks/evaluasi_rag_mental_health.ipynb` dan `README.md` (bagian `Hasil & evaluasi` + `Refleksi singkat`).
- **`[UCAPKAN]`**
  > "Di terminal, perintah `manage.py evaluate_rag` memverifikasi 18 kasus uji lulus semua—Top-1 Hybrid **100%**, Recall@3 **100%**, dan Naive Bayes 80:20 konsisten di Accuracy **78,9%** dan Macro-F1 **77,5%**. Seluruh hasil ini juga tereksekusi rapi di notebook `evaluasi_rag_mental_health.ipynb` dan dirangkum dalam `README.md` sesuai template Modul 15.
  >
  > Sebagai refleksi singkat: yang paling berhasil adalah penambahan Okapi BM25 yang menaikkan Top-1 Accuracy ke 100%, serta banner krisis yang responsif. Keterbatasannya, akurasi Naive Bayes masih 78,9% karena ketimpangan jumlah data (*class imbalance*) pada kategori *Zat Adiktif & Gaya Hidup* yang hanya 9 entri atau 2 data uji, dan pencarian leksikal masih mengandalkan daftar sinonim `_RAG_SYNONYMS`. Rencana pengembangannya adalah melakukan *oversampling* kelas minoritas serta menggabungkan *dense vector embeddings*.
  >
  > Sekian demo dan penjelasan proyek UAS saya. Terima kasih."

---

## 5. Pengatur Tempo Cepat Saat Rekaman

- **Jika terasa berjalan terlalu cepat (< 5 menit):**
  1. Tambahkan **1 pertanyaan Bahasa Inggris langsung** di Segmen 2B, misalnya: `What's the difference between CBT and DBT?` untuk membuktikan respon bilingual dua arah.
  2. Jalankan juga unit test lengkap di Segmen 4:
     ```bash
     DB_ENGINE=sqlite python manage.py test --verbosity=2
     ```
     *(Menunjukkan 28 test berjalan lulus dalam ~2,4 detik).*
- **Jika waktu sudah mendekati 9 menit:**
  - Di Segmen 3, cukup tunjuk blok fungsinya dan jelaskan **alasan desain** (mengapa pakai BM25, mengapa pakai `max_tfidf` gate, mengapa pakai `math.log`, dan kenapa key pakai header `X-LLM-API-Key`) tanpa mengeja baris per baris.

---

## 6. Sontekan Jawaban Cepat Bila Ada Tanya Jawab Kode (10/40 Poin)

| Potensi Pertanyaan Penguji | Jawaban Singkat & Tepat |
| :--- | :--- |
| Kenapa tambah Okapi BM25 padahal sudah ada TF-IDF? | TF-IDF murni bias ke dokumen pendek pada dataset Kaggle (`16` vs `1.441` kata) sehingga sempat gagal Top-1 di `TC-01`. Parameter `b=0.75` pada BM25 menormalkan panjang dokumen sehingga Top-1 naik dari `92,9%` ke `100%`. |
| Kenapa tetap ada gate `max_tfidf < 0.15` di RAG? | Agar query di luar domain (misal *"resep nasi goreng"*) yang kebetulan cocok 1 kata umum langsung tertolak (`no_context`) sebelum mencapai fusi BM25 atau LLM. |
| Kenapa `PureMultinomialNB` pakai `math.log`? | Perkalian banyak probabilitas kata kecil memicu *floating-point underflow* mendekati nol; di ruang logaritma perkalian berubah menjadi penjumlahan yang stabil, dan Laplace `alpha=1.0` mencegah probabilitas `0` untuk kata baru. |
| Bagaimana keamanan API Key pengguna dijaga? | Key dikirim per-request melalui header `X-LLM-API-Key` (`faq/views.py` baris 260), tidak pernah ditulis ke database/session, dan log error otomatis menyensornya menjadi `[REDACTED_KEY]`. |
