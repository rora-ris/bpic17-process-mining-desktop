# Aplikasi Desktop Process Mining General-Purpose (Python & PM4Py)

Aplikasi desktop berbasis **Python**, **PM4Py**, dan **PySide6 (Qt)** yang bersifat *general-purpose* untuk mengimpor, memvalidasi, mengeksplorasi, dan menganalisis berkas event log XES (`.xes` / `.xes.gz`), menjawab Latihan Bab 11 *Fundamentals of Business Process Management (FBPM)* (**BPIC17**: Exercise 11.7 A–E, 11.15, 11.18, dan 11.22), serta melakukan **Process Discovery (Alpha Miner & Inductive Miner), Visualisasi Petri Net, Pemeriksaan Soundness, dan Evaluasi 4 Dimensi Kualitas Model** (**Exercise 11.10 — Sepsis Cases** maupun event log XES lainnya).

---

## 1. Fitur Utama Aplikasi (F01–F12)

Antarmuka mengadopsi tata letak **6-Tab Light Mode** sesuai [`DESIGN.md`](DESIGN.md), dilengkapi panel geser **Checklist Demo**, dropdown **Ganti data**, dan modal **Ekspor**:

1. **F01, F02 & F08 — Tab `Data` (Impor, Validasi XES, Overview & Statistika Dasar)**
   - Memilih berkas `.xes` atau `.xes.gz` melalui menu **Ganti data** (`Impor Berkas XES...`, `Muat Dataset Sepsis Cases (.xes.gz)`, `Muat Dataset BPIC17 (.xes.gz)`, `Muat Log Sintetis Edge Cases`, `Jalankan Ulang Semua Analisis`).
   - Mengimpor event log secara *asynchronous* menggunakan `pm4py.read_xes` di *worker thread* (`QThread`) dengan bar progres bertahap agar antarmuka tetap responsif (*non-blocking UI*).
   - Memvalidasi atribut wajib (`case:concept:name`, `concept:name`, `time:timestamp`) dan mendeteksi atribut opsional (`lifecycle:transition`, `org:resource`, `org:group`, `OfferID`, serta atribut domain lainnya seperti `Diagnose`, `Age`, `CRP`) dengan indikator *chip* status serta banner peringatan apabila ada timestamp tidak kronologis atau atribut kosong.
   - Menampilkan 5 kartu ringkasan (`Case`, `Event`, `Aktivitas`, `Resource unik`, `Rata-rata durasi`), grafik top 5 aktivitas, distribusi *lifecycle*, statistik durasi (`Minimum`, `Median`, `Maksimum`, `Simpangan baku`, `Rentang waktu`) dengan tombol satuan `Hari` / `Jam` / `Detik` dan pengatur ketelitian global (`2 desimal` / `4 desimal`), histogram sebaran durasi berbatas 45 hari (*Fast vs Slow Cases*, *Example 11.10*), serta dialog **Daftar case dan durasi** dan **Lihat semua aktivitas**.
2. **F09–F12 — Tab `Process Discovery` (Tahap 2: Exercise 11.10 & General-Purpose)**
   - **F09 · Process Discovery**: Menjalankan **Alpha Miner (Default)** (`pm4py.discover_petri_net_alpha`) dan **Inductive Miner** (`pm4py.discover_petri_net_inductive`, default `noise_threshold = 0.00`) pada event log dan urutan trace yang identik, dengan opsi cakupan seluruh log atau subset berbasis case. Mencatat jumlah case/event dievaluasi, parameter, versi PM4Py, serta waktu discovery murni (tidak termasuk impor dan render).
   - **F10 · Visualisasi Petri Net**: Merender Petri net interaktif dalam aplikasi menggunakan `PetriNetGraphicsView` (`QGraphicsView` + tata letak berlapis *Left-to-Right* NetworkX) dengan pembedaan visual *place*, *initial marking* (hijau `IM`), *final marking* (biru tua `FM`), *visible transition*, *silent transition* (`τ`), *arc*, kontrol `Zoom -`, `Zoom +`, `Fit`, `100%`, pan dengan mouse, serta ekspor gambar **PNG** dan **SVG**.
   - **F11 · Correctness (Soundness)**: Memeriksa soundness model dengan `pm4py.check_soundness(net, im, fm)` (memparse pasangan tuple `(bool, diagnostics)` secara akurat; untuk model besar yang mengalami timeout pada Woflan dilengkapi verifikasi aman `pm4py.analysis.check_is_sound` / `convert_to_powl`), menampilkan status **Sound**, **Not Sound**, atau **N/A** beserta alasan/diagnostik.
   - **F12 · Kualitas Model**: Menghitung **Fitness** (`pm4py.fitness_token_based_replay` → `log_fitness`), **Precision** (`pm4py.precision_token_based_replay`), **Generalization** (`pm4py.generalization_tbr`), dan **Simplicity** (`pm4py.simplicity_petri_net`) dengan parameter default PM4Py, serta menampilkan `N/A` dan penyebabnya bila suatu metrik gagal (tanpa mengganti kegagalan dengan angka `0`), dilengkapi interpretasi dinamis dan ekspor metrik CSV.
3. **F03 — Tab `Exercise 11.7` (A–E)**
   - Menghitung ke-5 subsoal (11.7 A, B, C, D, E) dari log aktif tanpa nilai *hard-coded*.
   - Memisahkan secara tegas aturan **Contains** (`O_Accepted` pada 11.7 C dan `O_Refused` pada 11.7 D, tanpa memaksakan eksklusivitas) dari aturan **Endpoint / Event Terakhir** (`O_Cancelled` pada 11.7 E).
   - Mempertahankan konteks trace utuh saat menghitung *cycle time* masing-masing kelompok dan menyajikan bukti trace di `StripAlur`.
4. **F04 & F05 — Tab `Exercise 11.15 & 11.18` (Pengulangan Complete & Resource Sama)**
   - **11.15**: Memilih case di mana `W_Assess potential fraud` diselesaikan (`lifecycle:transition == 'complete'`) minimal 2 kali.
   - **11.18**: Melanjutkan F04 dengan syarat $\ge 2$ kejadian `complete` pada satu case dilakukan oleh `org:resource` yang identik dan valid (nilai kosong/`NaN`/`UNKNOWN` tidak pernah dianggap sebagai satu resource yang sama).
   - Menyediakan **Corong penyaringan pengulangan dan resource** serta kotak centang **`Tampilkan case yang tidak lolos`** untuk membuktikan efek filter *complete-only* (290 case tereliminasi pada BPIC17) dan filter *same-resource* (10 case tereliminasi pada BPIC17).
5. **F06 — Tab `Exercise 11.22` (Urutan Event `O_Cancelled` $\rightarrow$ `O_Accepted`)**
   - Memilih case yang memiliki pasangan posisi $i < j$ dalam trace di mana event ke-$i$ adalah `O_Cancelled` dan event ke-$j$ adalah `O_Accepted` (*eventually follows*, tidak harus bersebelahan).
   - Menampilkan jumlah case, persentase terhadap denominator total case aktif, posisi indeks event pembukti, `StripAlur` bukti urutan, serta analisis tambahan terpisah pada level `OfferID` (Bagian 7.3).
6. **F07 — Tab `Case Explorer`, Checklist Demo, & Modal `Ekspor`**
   - **Case Explorer**: Pencarian Case ID dengan *debounce* (`180 ms`), dropdown filter per kelompok soal (dengan tampilan jumlah dan persentase terhadap total case), penyorotan baris kejadian bukti di trace lengkap, tampilan sub-teks *lifecycle*, serta opsi kolom detail dinamis (`Offer ID` & `Event ID` untuk BPIC17, atau atribut event aktif seperti `org:group`, `Diagnose`, `CRP` untuk Sepsis).
   - **Filter & Query**: Filter rentang tanggal waktu mulai case yang inklusif berdasarkan timestamp event pertama dalam zona waktu yang tertulis di XES; seluruh event dari case yang cocok tetap disertakan. Hasil juga menunjukkan jumlah case terpilih yang memiliki event setelah tanggal akhir.
   - **Checklist Demo**: Panel geser kanan yang memantau progres butir demonstrasi Tahap 1 maupun Tahap 2 secara otomatis maupun manual.
   - **Ekspor (CSV & HTML)**: Modal **Ekspor** di header (serta tombol `Ekspor CSV soal ini` di tiap tab soal dan `Ekspor PNG` / `Ekspor SVG` / `Ekspor Metrik CSV` di tab `Process Discovery`).

---

## 2. Struktur Folder Proyek

```text
Proyek Datmin/
├── main.py                                    # Entrypoint utama aplikasi desktop PySide6 (--file, --sepsis, --synthetic)
├── requirements.txt                           # Daftar dependency Python beserta versinya
├── pytest.ini                                 # Konfigurasi pengujian unit pytest
├── DESIGN.md                                  # Panduan desain & token antarmuka PySide6 (Light Mode)
├── README.md                                  # Dokumentasi instalasi, arsitektur, dan petunjuk penggunaan
├── CATATAN_REVISI_TAHAP_1.md                  # Catatan revisi general-purpose Tahap 1 dan bukti uji ulang
├── LAPORAN_PROYEK_TAHAP_1.md                  # Laporan lengkap Tahap 1 (BPIC17, Bab 11 FBPM)
├── LAPORAN_PROYEK_TAHAP_2.md                  # Laporan lengkap Tahap 2 (Exercise 11.10 Sepsis Cases & evaluasi model)
├── BPI Challenge 2017.xes.gz                  # Dataset BPIC17 (31.509 traces, 1.202.267 events)
├── DATA.xml                                   # Metadata resmi dataset BPI Challenge 2017
├── src/
│   ├── __init__.py                            # Metadata paket aplikasi
│   ├── core.py                                # Impor XES PM4Py, validasi atribut umum (F01/F08), & pre-komputasi trace O(N)
│   ├── analyzer.py                            # Mesin analisis F02 (Overview) dan F03-F06 (11.7, 11.15, 11.18, 11.22)
│   ├── discovery.py                           # Mesin Process Discovery (Alpha & Inductive), soundness, & 4 metrik kualitas PM4Py
│   ├── petri_view.py                          # Tata letak graf Petri net (NetworkX) & kanvas Qt interaktif + ekspor PNG/SVG
│   ├── exporter.py                            # Modul ekspor CSV, metrik discovery CSV, dan generator laporan HTML
│   ├── synthetic.py                           # Generator log XES sintetis untuk 8 skenario edge cases
│   └── gui.py                                 # Antarmuka pengguna desktop PySide6 (6 tab + virtual model + QThread)
├── tests/
│   ├── test_edge_cases.py                     # 9 pengujian unit pytest untuk 8 skenario edge cases Tahap 1
│   ├── test_f01_f02_data_processing.py        # 10 pengujian unit hardening F01 & konsistensi metrik F02
│   ├── test_gui_and_perf.py                   # 5 pengujian unit & integrasi PySide6 GUI + fallback interleaved trace
│   └── test_discovery_and_metrics.py          # 7 pengujian unit & integrasi Process Discovery, Petri net, soundness, & Sepsis
├── data/
│   ├── BPI Challenge 2017.xes.gz              # Salinan dataset BPIC17 di folder data/
│   ├── Sepsis Cases - Event Log.xes.gz        # Dataset Sepsis Cases (1.050 cases, 15.214 events, Exercise 11.10)
│   └── synthetic_edge_cases.xes               # File XES log sintetis (10 case, 32 event) hasil generator
├── outputs/
│   ├── bpic17/                                # Hasil ekspor lengkap CSV & HTML pada BPIC17
│   ├── sepsis/                                # Hasil ekspor PNG, SVG, dan CSV metrik Alpha & Inductive pada Sepsis Cases
│   └── synthetic/                             # Hasil ekspor CSV dan laporan HTML pada log sintetis
└── screenshots/                               # Tangkapan layar antarmuka dan bukti jejak kasus
```

---

## 3. Langkah Instalasi dan Menjalankan Aplikasi

### Prasyarat Lingkungan
- **OS**: Windows / macOS / Linux
- **Python**: Python 3.10+ (diverifikasi dengan **Python 3.11.9**)

### Langkah 1 — Buat dan Aktifkan Virtual Environment (Disarankan)
Buka terminal (PowerShell / Command Prompt) pada folder proyek ini:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Langkah 2 — Instal Dependency
```powershell
pip install -r requirements.txt
```

### Langkah 3 — Jalankan Aplikasi Desktop GUI
```powershell
python main.py
```
Atau langsung memuat dataset **Sepsis Cases** (Exercise 11.10):
```powershell
python main.py --sepsis
```
Atau langsung memuat dataset **BPIC17** saat aplikasi dibuka:
```powershell
python main.py --file "BPI Challenge 2017.xes.gz"
```
Atau langsung memuat log sintetis pengujian *edge cases*:
```powershell
python main.py --synthetic
```

### Langkah 4 — Menjalankan Unit & Integration Tests
```powershell
python -m pytest -v
```

---

## 4. Petunjuk Penggunaan Singkat (Alur Demonstrasi Tahap 2 & Tahap 1)

1. **Buka Aplikasi**: Jalankan `python main.py`.
2. **Muat Dataset (Sepsis Cases atau BPIC17)**: Klik tombol **Ganti data ▾** pada bilah header lalu pilih **Muat Dataset Sepsis Cases (.xes.gz)**, **Muat Dataset BPIC17 (.xes.gz)**, atau **Impor Berkas XES...**.
3. **Periksa Validasi & Overview (Tab `Data`)**:
   - Periksa status `✓ Valid`, *chip* atribut (`Case ID`, `concept:name`, `timestamp`, `lifecycle`, `resource`, `org:group`), daftar atribut tambahan terdeteksi, distribusi aktivitas dan *lifecycle*, serta statistik durasi case dan histogram batas 45 hari.
4. **Jalankan Process Discovery & Evaluasi Model (Tab `Process Discovery`)**:
   - Pilih **Algoritma** (`Alpha Miner (Default)` atau `Inductive Miner` dengan `noise_threshold = 0,00`) lalu klik **Discovery dan Evaluasi** (atau **Jalankan Discovery** diikuti **Evaluasi Model**).
   - Amati Petri net pada kanvas interaktif (gunakan `Zoom -`, `Zoom +`, `Fit`, `100%`, atau ekspor **PNG** / **SVG**), periksa status **Soundness** (`Sound` / `Not Sound` / `N/A`), keempat metrik kualitas (**Fitness**, **Precision**, **Generalization**, **Simplicity**), diagnostik, dan tombol **Ekspor Metrik CSV**.
5. **Verifikasi Fitur Tahap 1 (Tab `Exercise 11.7`, `11.15 & 11.18`, `11.22`, & `Case Explorer`)**:
   - Saat dataset BPIC17 dimuat, seluruh jawaban Exercise 11.7 A–E, 11.15, 11.18, 11.22, penelusuran `Case Explorer`, serta ekspor CSV/HTML tetap berfungsi penuh.
6. **Filter waktu case**: Buka **Statistics → Filter & Kueri**, pilih **Case Start Date Range**, atur tanggal mulai dan akhir (inklusif), lalu klik **Uji Filter**. Pemilihan menggunakan tanggal lokal event pertama seperti tertulis pada XES, mempertahankan semua event case terpilih, dan menampilkan jumlah case yang memiliki event setelah tanggal akhir. Klik **Terapkan ke log aktif** bila ingin menganalisis subset tersebut.
