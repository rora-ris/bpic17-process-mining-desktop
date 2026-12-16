# Process Mining Desktop Analyzer (Python, PM4Py & PySide6)

Aplikasi desktop *general-purpose* berbasis **Python**, **PM4Py**, dan **PySide6 (Qt)** untuk mengimpor, memvalidasi, mengeksplorasi, menyaring, dan memodelkan event log XES (`.xes` / `.xes.gz`). Aplikasi ini menjawab seluruh soal Latihan Bab 11 *Fundamentals of Business Process Management (FBPM)* pada **BPI Challenge 2017** (Exercise 11.7 A–E, 11.15, 11.18, dan 11.22), sekaligus mendukung **Process Discovery (Alpha Miner, Inductive Miner, & Heuristics Miner), Visualisasi Petri Net, Pemeriksaan Soundness, dan Evaluasi 4 Dimensi Kualitas Model** untuk **Exercise 11.10 (Sepsis Cases)** maupun dataset XES lainnya.

---

## 1. Fitur Utama Aplikasi

Antarmuka mengadopsi tata letak **5-Tab Light Mode** (*Fluxicon Disco-aligned + Process Discovery*) sesuai [`docs/DESIGN.md`](docs/DESIGN.md), dilengkapi bilah header datar dengan dialog info lingkungan (`ⓘ`), dropdown **Ganti data ▾** (`Impor Berkas XES (.xes / .xes.gz)...`, `Jalankan Ulang Semua Analisis`), banner status filter aktif (*stackable* dengan tombol `Reset ke Log Penuh`), serta modal **Ekspor** (CSV ringkasan, CSV per soal / paket lengkap 11 berkas, dan laporan HTML mandiri):

1. **Tab `Data` — Impor, Validasi XES, Overview & Statistika Dasar (F01, F02 & F08)**
   - Mengimpor event log `.xes` / `.xes.gz` secara *asynchronous* menggunakan `pm4py.read_xes` (diakselerasi `r4pm` / `rustxes`) di *worker thread* (`QThread`) agar antarmuka tetap responsif (*non-blocking UI*).
   - Memvalidasi atribut wajib (`case:concept:name`, `concept:name`, `time:timestamp`), mempertahankan tanggal kalender lokal asli dari file XES (zona waktu sumber) untuk filter waktu, dan mendeteksi atribut opsional (`lifecycle:transition`, `org:resource`, `org:group`, `OfferID`, serta atribut domain seperti `Diagnose`, `Age`, `CRP`).
   - Menampilkan 5 kartu ringkasan (`Case`, `Event`, `Aktivitas`, `Resource unik`, `Rata-rata durasi`), grafik top 5 aktivitas (`Lihat semua ... aktivitas`), distribusi *lifecycle*, statistik durasi (`Minimum`, `Median`, `Maksimum`, `Simpangan baku`, `Rentang waktu`) dengan tombol satuan `Hari` / `Jam` / `Detik` dan ketelitian global (`2 desimal` / `4 desimal`), histogram sebaran durasi batas 45 hari (*Fast vs Slow Cases*), serta dialog **Daftar case dan durasi** dan **Rincian Fast vs Slow**.
2. **Tab `Map` — Directly-Follows Graph (DFG) Waterfall & Animasi Proses**
   - Merender peta proses DFG interaktif (`DfgGraphicsView`) dengan tata letak *waterfall* berarah, kontrol `Zoom`, `Fit`, `100%`, kotak pencarian aktivitas, serta klik node untuk menampilkan rincian atau langsung menyaring aktivitas ke log aktif.
   - Menyediakan panel **Detail Peta Proses** dengan dua slider vertikal (`Aktivitas %` dan `Jalur %`), pilihan metrik utama (`Frekuensi` vs `Performa` beserta metrik sekunder), serta kontrol **▶ Animasi** (*Play/Pause*, kecepatan `1x` / `2x` / `5x`, dan *scrubber* lini masa).
3. **Tab `Statistics` — Ringkasan Global, Aktivitas, Resource & Filter Kustom (F03–F06)**
   - **`Ringkasan`**: 6 pilihan grafik (`Event dari waktu ke waktu`, `Case aktif per waktu`, `Varian case`, `Event per case`, `Durasi case`, `Utilisasi resource`), panel KPI kanan, dan tabel `Cases` / `Variants` interaktif.
   - **`Aktivitas` & `Resource`**: Tabel kelas aktivitas dan beban kerja resource dengan pencarian instan dan *inline proportional bar*.
   - **`Filter & Kueri`**: Bilah filter kustom responsif (`FlowLayout`) terintegrasi dengan **13 aturan filter** serta panel **Statistik case aktivitas** dinamis pada subset aktif:
     1. `Contains Activity`
     2. `Endpoint Activity (Akhir Trace)`
     3. `Repeated Activity (>= N kali)`
     4. `Same Resource (>= N kali)`
     5. `Eventually Follows (A -> B)`
     6. `Performance (Durasi Hari)`
     7. `Top Varian (Variation)`
     8. `Activity Filter (Custom String)` — multi-kata kunci dipisahkan koma dengan mode `Starts with`, `Contains`, `Ends with`, `Exact`, dan `Regex` (`Peka huruf`)
     9. `Lifecycle Filter` — daftar *chip* nilai `lifecycle:transition` dinamis dari dataset aktif beserta jumlah event-nya (`Pilih Semua` / `Kosongkan`)
     10. `Startpoint Activity (Awal Trace)`
     11. `Varian Tertentu (Variation)`
     12. `Startpoint + Endpoint (AND)`
     13. `Rentang Waktu Case (Timeframe)` — mode `Dimulai dalam rentang`, `Selesai dalam rentang`, `Seluruhnya dalam rentang`, dan `Beririsan dengan rentang` lengkap dengan preset bulan dan tanggal lokal asli XES
   - Filter `Activity` dan `Lifecycle` mendukung cakupan `Simpan event cocok`, `Kecualikan event cocok`, dan `Simpan case yang memuat`, disertai tabel bukti, `StripAlur`, `Ekspor CSV hasil ini`, serta tombol **`Terapkan ke Log Aktif`** (*stackable* lintas tab termasuk `Map`, `Cases`, dan `Discovery`).
4. **Tab `Cases` — Eksplorasi 3-Panel Varian & Jejak Kasus (F07)**
   - Panel kiri daftar `Variants`, panel tengah pencarian `Case ID` (*debounce* `180 ms`) + dropdown kelompok filter Bab 11 (`11.7 C`, `11.7 D`, `11.7 E`, `11.15`, `11.18`, `11.22`), serta panel kanan `CaseTimelineStripWidget` dan switcher **`Graph` | `Table`** dengan opsi detail atribut dinamis (`Offer ID` & `Event ID` pada BPIC17, atau atribut domain seperti `org:group`, `Diagnose`, `CRP` pada Sepsis).
5. **Tab `Discovery` — Process Discovery, Visualisasi Petri Net, Soundness & Kualitas Model (F09–F12)**
   - **F09 · Process Discovery**: Mendukung **3 algoritma** pada DataFrame dan urutan trace yang identik — **Alpha Miner (Default)** (`pm4py.discover_petri_net_alpha`), **Inductive Miner** (`pm4py.discover_petri_net_inductive` dengan `noise_threshold`), dan **Heuristics Miner** (`pm4py.discover_petri_net_heuristics` dengan `dependency_threshold`) — dengan pilihan cakupan `Seluruh log` atau `Subset case` yang menghormati filter log aktif.
   - **F10 · Visualisasi Petri Net**: Kanvas `PetriNetGraphicsView` dengan tata letak berlapis *Left-to-Right* (NetworkX), pembedaan visual *place*, *initial marking* (hijau `IM`), *final marking* (biru tua `FM`), *visible transition*, *silent transition* (`τ`), *arc*, pill statistik terpisah (`Place`, `Visible transition`, `Silent transition (tau)`, `Arc`), kontrol `Zoom -`, `Zoom +`, `Fit`, `100%`, serta ekspor **PNG** dan **SVG**.
   - **F11 · Correctness (Soundness)**: Pemeriksaan soundness dengan `pm4py.check_soundness` (dilengkapi proteksi *timeout* subprocess + verifikasi `pm4py.analysis.check_is_sound` / `convert_to_powl` untuk model kompleks), menampilkan `Sound`, `Not Sound`, atau `N/A` beserta diagnostiknya.
   - **F12 · Kualitas Model**: Menghitung **Fitness** (`fitness_token_based_replay` → `log_fitness`), **Precision** (`precision_token_based_replay`), **Generalization** (`generalization_tbr`), dan **Simplicity** (`simplicity_petri_net`), menampilkan `N/A` bila metrik gagal (tanpa mengganti dengan `0`), disertai interpretasi dinamis dan tombol **Ekspor Metrik CSV**.

---

## 2. Dokumentasi Proyek

Seluruh laporan akademik, catatan pengembangan, dan panduan desain antarmuka berada di folder [`docs/`](docs/):

- [**Laporan Proyek Tahap 1 — BPIC17 (Bab 11 FBPM)**](docs/LAPORAN_PROYEK_TAHAP_1.md) — Metodologi filter, jawaban lengkap Exercise 11.7 A–E, 11.15, 11.18, 11.22, bukti kasus, analisis perbandingan, dan uji kasus tepi.
- [**Laporan Proyek Tahap 2 — Process Discovery & Sepsis Cases (Exercise 11.10)**](docs/LAPORAN_PROYEK_TAHAP_2.md) — Perbandingan eksperimen Alpha Miner, Inductive Miner, dan Heuristics Miner, pemeriksaan soundness, serta interpretasi 4 dimensi kualitas model.
- [**Catatan Proyek & Log Pengembangan**](docs/CATATAN_PROYEK.md) — Catatan revisi *general-purpose* Tahap 1, ringkasan fitur Tahap 2 & *filtering*, penataan struktur proyek, serta bukti verifikasi regresi terbaru.
- [**Panduan Desain & Implementasi UI**](docs/DESIGN.md) — Spesifikasi palet warna *Light Mode*, tipografi, aturan antarmuka, struktur 5 tab, dan standar PySide6 untuk skala data besar.

---

## 3. Struktur Folder Proyek

```text
Proyek Datmin/
├── main.py                                    # Entrypoint utama aplikasi desktop PySide6 (--file, --sepsis, --synthetic)
├── requirements.txt                           # Daftar dependency Python beserta versinya
├── pytest.ini                                 # Konfigurasi pengujian unit pytest
├── README.md                                  # Dokumentasi instalasi, fitur, struktur proyek, dan penggunaan
├── docs/
│   ├── LAPORAN_PROYEK_TAHAP_1.md              # Laporan lengkap Tahap 1 (BPIC17, Bab 11 FBPM)
│   ├── LAPORAN_PROYEK_TAHAP_2.md              # Laporan lengkap Tahap 2 (Exercise 11.10 Sepsis Cases & evaluasi model)
│   ├── CATATAN_PROYEK.md                      # Catatan revisi Tahap 1, log pengembangan Tahap 2, dan bukti uji ulang
│   └── DESIGN.md                              # Panduan desain & token antarmuka PySide6 (5-Tab Light Mode)
├── src/
│   ├── __init__.py                            # Metadata paket aplikasi (v2.0.0)
│   ├── core.py                                # Impor XES PM4Py, validasi atribut umum (F01/F08), & pre-komputasi trace O(N)
│   ├── analyzer.py                            # Mesin analisis Overview, Bab 11, DFG, varian, resource, timeline, & filter kustom
│   ├── discovery.py                           # Mesin Process Discovery (Alpha, Inductive, Heuristics), soundness, & 4 metrik kualitas
│   ├── petri_view.py                          # Tata letak graf Petri net (NetworkX) & kanvas Qt interaktif + ekspor PNG/SVG
│   ├── exporter.py                            # Modul ekspor CSV granular, paket 11 berkas, metrik discovery CSV, & laporan HTML
│   ├── synthetic.py                           # Generator log XES sintetis untuk 8 skenario edge cases
│   └── gui.py                                 # Antarmuka pengguna desktop PySide6 (5 tab, model virtual, & QThread workers)
├── tests/
│   ├── test_edge_cases.py                     # 9 pengujian unit pytest untuk 8 skenario edge cases Tahap 1
│   ├── test_f01_f02_data_processing.py        # 10 pengujian unit hardening F01 & konsistensi metrik F02
│   ├── test_gui_and_perf.py                   # 5 pengujian unit & integrasi GUI, target ekspor, dan fallback trace teracak
│   ├── test_discovery_and_metrics.py          # 7 pengujian unit & integrasi Alpha/Inductive/Heuristics, soundness, & Sepsis
│   └── test_filtering.py                      # 5 pengujian unit & integrasi Activity Filter (string/regex) & Lifecycle Filter
├── data/
│   ├── BPI Challenge 2017.xes.gz              # Dataset BPIC17 (31.509 case, 1.202.267 event; diabaikan di git)
│   ├── BPI_Challenge_2012.xes.gz              # Dataset BPIC12 (13.087 case, 262.200 event; diabaikan di git)
│   ├── DATA.xml                               # Metadata resmi dataset BPI Challenge 2017
│   ├── Sepsis Cases - Event Log.xes.gz        # Dataset Sepsis Cases (1.050 case, 15.214 event, Exercise 11.10; diabaikan di git)
│   └── synthetic_edge_cases.xes               # Berkas XES log sintetis (10 case, 32 event) untuk pengujian kasus tepi
├── outputs/
│   ├── bpic17/                                # Hasil ekspor lengkap 10 CSV & laporan HTML pada BPIC17
│   ├── sepsis/                                # Hasil ekspor PNG, SVG, & CSV metrik (Alpha, Inductive, Heuristics) pada Sepsis Cases
│   └── synthetic/                             # Hasil ekspor lengkap CSV & laporan HTML pada log sintetis
└── screenshots/
    ├── bpic17/                                # 8 tangkapan layar antarmuka terbaru pada dataset BPIC17
    └── sepsis/                                # 5 tangkapan layar antarmuka terbaru pada dataset Sepsis Cases
```

---

## 4. Langkah Instalasi dan Menjalankan Aplikasi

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
Atau langsung memuat dataset tertentu saat aplikasi dibuka:
```powershell
# Dataset Sepsis Cases (Exercise 11.10)
python main.py --sepsis

# Dataset BPI Challenge 2017 (Bab 11 FBPM)
python main.py --file "data/BPI Challenge 2017.xes.gz"

# Dataset BPI Challenge 2012
python main.py --file "data/BPI_Challenge_2012.xes.gz"

# Log sintetis pengujian 8 skenario edge cases
python main.py --synthetic
```

### Langkah 4 — Menjalankan Unit & Integration Tests
```powershell
python -m pytest -v
```
Seluruh **36 pengujian unit dan integrasi** pada 5 berkas uji di [`tests/`](tests/) diverifikasi lulus 100% (`36 passed`).

---

## 5. Petunjuk Penggunaan Singkat

1. **Buka & Muat Dataset**: Jalankan `python main.py`, lalu klik tombol **Ganti data ▾** pada header dan pilih **Impor Berkas XES (.xes / .xes.gz)...** untuk memilih berkas `.xes` / `.xes.gz` dari folder `data/` (atau jalankan langsung lewat flag `--sepsis` / `--file` / `--synthetic`).
2. **Periksa Validasi & Overview (Tab `Data`)**: Amati badge `✓ Valid`, 5 kartu ringkasan, *chip* atribut (`Case ID`, `concept:name`, `timestamp`, `lifecycle`, `resource`, `org:group`), daftar atribut tambahan, distribusi aktivitas dan *lifecycle*, serta statistik durasi & histogram 45 hari.
3. **Eksplorasi Peta Proses (Tab `Map`)**: Gunakan slider `Aktivitas` dan `Jalur`, ganti mode `Frekuensi` / `Performa`, klik node aktivitas untuk memfokuskan kasus, atau putar **▶ Animasi** aliran token.
4. **Analisis & Penyaringan Kustom (Tab `Statistics`)**: Lihat grafik global (`Ringkasan`), tabel kelas aktivitas (`Aktivitas`), beban kerja (`Resource`), atau jalankan filter kustom (`Activity Filter`, `Lifecycle Filter`, `Startpoint + Endpoint`, `Varian Tertentu`, serta **`Rentang Waktu Case (Timeframe)`** dengan tanggal lokal XES) di **`Filter & Kueri`**, lalu klik **`Terapkan ke Log Aktif`** bila ingin menyaring seluruh tab (termasuk `Discovery`) secara bertumpuk.
5. **Telusuri Bukti Kasus & Ekspor (Tab `Cases` & Tombol `Ekspor`)**: Telusuri varian proses dan urutan event per kasus pada tampilan `Graph` atau `Table`, lalu gunakan modal **Ekspor** untuk menyimpan ringkasan CSV, paket 11 berkas CSV, atau laporan HTML analitis.
6. **Jalankan Process Discovery & Evaluasi Model (Tab `Discovery`)**: Pilih algoritma (`Alpha Miner (Default)`, `Inductive Miner`, atau `Heuristics Miner`), atur parameter (`Noise threshold` / `Dependency threshold`) dan cakupan (`Seluruh log` / `Subset case`), lalu klik **`Discovery dan Evaluasi`**. Amati visualisasi Petri net (serta ekspor **PNG** / **SVG**), jumlah `Place`, `Visible transition`, `Silent transition (tau)`, `Arc`, status **Soundness**, keempat metrik kualitas (**Fitness**, **Precision**, **Generalization**, **Simplicity**), diagnostik, dan tombol **Ekspor Metrik CSV**.

---

## 6. Pratinjau Antarmuka

| Tab `Data` (BPIC17 — 31.509 Case, 1.202.267 Event) | Tab `Map` (DFG Waterfall BPIC17) |
| :---: | :---: |
| ![Tab Data BPIC17](screenshots/bpic17/01_tab_data_bpic17.png) | ![Tab Map BPIC17](screenshots/bpic17/02_tab_map_dfg_bpic17.png) |

| Tab `Discovery` — Inductive Miner (Sepsis Cases) | Tab `Discovery` — Heuristics Miner (Sepsis Cases) |
| :---: | :---: |
| ![Tab Discovery Inductive Sepsis](screenshots/sepsis/04_tab_discovery_inductive_sepsis.png) | ![Tab Discovery Heuristics Sepsis](screenshots/sepsis/05_tab_discovery_heuristics_sepsis.png) |
