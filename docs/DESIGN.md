# Panduan Desain & Implementasi UI — Process Mining Desktop Analyzer

Dokumen ini menjadi acuan resmi bagi seluruh kontributor saat mengembangkan, memperbarui, atau menambah komponen antarmuka desktop **Process Mining Desktop Analyzer** (Python, PM4Py, PySide6) untuk Tahap 1 (BPIC17 Bab 11) dan Tahap 2 (Process Discovery & Evaluasi Kualitas Model / Exercise 11.10 Sepsis Cases).

---

## 1. Filosofi & Prinsip Dasar

1. **Alat Kerja yang Tenang dan Tegas:** Antarmuka harus terasa seperti instrumen analisis data yang dirancang khusus untuk kejelasan jawaban dan keterlacakan bukti (*evidence*), bukan *landing page* pemasaran.
2. **Satu Fokus Utama per Layar:** Setiap tab memiliki hierarki visual yang jelas — angka jawaban besar di atas, aturan filter di tengah, dan tabel/jejak bukti di bawah.
3. **Hierarki Tanpa Dekorasi:** Gunakan **ukuran teks, ketebalan huruf (`font-weight`), ruang kosong (`16–24 px`), dan garis pemisah `1 px`**, bukan kotak berlapis, bayangan, atau gradien.
4. **Keterlacakan Penuh (Sesuai Penilaian Akademik):** Setiap angka wajib berasal dari hasil pemrosesan event log aktif (dilarang *hard-coded*), dan dapat ditelusuri hingga `Case ID` asli serta event pembuktinya.

---

## 2. Palet Warna Resmi (Light Mode)

Seluruh warna didefinisikan sebagai konstanta token di bagian atas [`../src/gui.py`](../src/gui.py).

| Token | Kode Hex | Penggunaan |
|---|---|---|
| `NAVY` | `#0B1F5C` | Warna aksen tunggal: header datar (`64 px`), chip soal aktif, bar progres aktivitas & corong, tombol unit aktif. |
| `YELLOW` | `#FFC700` | **Hanya untuk satu tombol aksi utama per layar:** tombol **Ekspor** / aksi simpan modal (dengan teks `#0B1F5C`). |
| `BG_CANVAS` | `#F5F7FB` | Latar belakang utama jendela aplikasi (netral dingin). |
| `BG_CARD` | `#FFFFFF` | Latar kartu metrik (`KartuAngka`), dialog, input, dan tabel. |
| `BG_SURFACE_MUTED` | `#F8FAFC` | Latar header kolom tabel dan chip event non-sorot. |
| `BORDER` | `#E2E8F0` | Garis pemisah struktural `1 px` dan border kartu/tabel. |
| *Input/Button Border* | `#CBD5E1` | Border tipis tegas pada tombol sekunder, `QLineEdit`, dan `QComboBox`. |
| `TEXT_PRIMARY` | `#0F172A` | Teks utama, judul bagian, dan angka besar. |
| `TEXT_MUTED` | `#64748B` | Teks label kartu, keterangan sekunder, dan header kolom tabel. |
| `GREEN` / `GREEN_BG` | `#16A34A` / `#DCFCE7` | Hanya untuk status valid/lolos (`BadgeStatus`, `ChipStatus`, status `"Sound"`). |
| `RED` / `RED_BG` | `#DC2626` / `#FEE2E2` | Hanya untuk status gagal/error (`Not Sound`) dan garis batas `45 hari` pada histogram. |
| `AMBER_BG` / `AMBER_TEXT` | `#FEF3C7` / `#92400E` | **Khusus** untuk menandai chip event bukti pada `StripAlur`, kotak peringatan validasi, dan status `N/A`. |
| `SELECTION_BG` / `SELECTION_TEXT` | `#EEF2FF` / `#1E3A8A` | Sorot baris terpilih di tabel, banner filter aktif, dan kartu opsi ekspor aktif. |
| `BLUE_LINK` | `#2563EB` | Tautan aksi teks (`Lihat semua aktivitas`, `Daftar case dan durasi`) dan garis bawah tab aktif. |

---

## 3. Tipografi, Satuan & Format Angka

* **Keluarga Font:** Satu keluarga font sans sistem: `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`. **Dilarang memakai font serif atau display dekoratif.**
* **Ukuran Minimum:** Tidak ada teks di bawah **`12 px`** di seluruh aplikasi.
  * Angka jawaban kueri (`lbl_q_answer`): `32 px` tebal (`700`).
  * Angka kartu (`KartuAngka`): `28 px` tebal (`700`) (atau `24 px` pada kartu `Correctness (Soundness)`).
  * Judul header & modal: `18 px` tebal (`700`).
  * Judul seksi & tab: `15–16 px`.
  * Label kartu & tabel: `13–14 px`.
  * Teks sekunder / sub-teks lifecycle: `12 px`.
* **Format Indonesia & Presisi Global:**
  * Gunakan helper `fmt_int()` (pemisah ribuan titik: `31.509`) dan `fmt_num(val, p)` (koma desimal: `21,90`, `54,68%`).
  * Pengaturan **Ketelitian** (`2 desimal` atau `4 desimal`) berlaku **global** pada tab **Data**, **Map**, **Statistics**, dan **Cases**.
  * Satuan durasi ditulis lengkap **`hari`** (jangan disingkat `hr` agar tidak ambigu dengan *hour*).
* **Penulisan Case ID:** Tampilkan ID asli (`Application_1221917431`, `CASE_01_DOUBLE_ACCEPTED`). Gunakan `format_case_id_middle(..., max_len=40)` agar pemotongan tengah (`…`) hanya terjadi pada ID yang sangat panjang, dan selalu sediakan ID penuh di `Qt.ToolTipRole`.

---

## 4. Aturan 20 Larangan Desain (Anti-AI-Slop)

Setiap kontributor wajib memastikan 20 pola berikut **tidak muncul** di kode UI:

1. **Panah di tombol/teks biasa (`→`, `↗`, `›`, `»`):** Tombol hanya berisi teks kata kerja jelas. Pengecualian hanya `StripAlur` dan label `->` urutan pada aturan `Eventually Follows` karena menyandi urutan kejadian event.
2. **Titik kecil pemisah (`·`, `•`, `|`):** Jangan menggabung informasi label-nilai dengan `·` pada kartu statistik. Gunakan baris label-nilai terpisah atau kalimat biasa dengan koma.
3. **Eyebrow di atas angka:** Kode soal (`11.7 C`) tidak diletakkan di atas angka besar; gabungkan dengan label di bawah angka dalam satu baris.
4. **Latar krem/hangat (`#FAF7F2`, `#FFF8E7`):** Gunakan netral dingin `#F5F7FB` dan `#FFFFFF`. Kuning lembut `#FEF3C7` hanya untuk chip bukti event dan banner peringatan.
5. **Kata miring (*italic*) pada judul:** Tidak ada `font-style: italic` di judul, tab, atau keterangan UI.
6. **Ikon kilau/dekoratif & emoji (`✦`, `✨`, `★`, `⚡`, `📋`):** Gunakan teks polos atau ikon fungsional sederhana (`✓`, `✕`, `ⓘ`).
7. **Membungkus semua blok dengan kartu:** **Hanya `KartuAngka`, panel terstruktur (`CustomFilterBar`, `QueryAnswerCard`, `CasesVarPane`, `CasesListPane`, `CaseTimelineBox`), dan `QDialog` yang berbentuk kartu.** Blok analitik di tab `Data` (`Aktivitas terbanyak`, `Durasi case`) duduk langsung di canvas `#F5F7FB`, dipisah ruang kosong dan garis `1 px` `#E2E8F0`.
8. **Kata pemasaran/buzzword:** Dilarang memakai kata `quiet`, `real`, `seamless`, `effortless`, `powerful`, `elevate`, `unlock`, `supercharge`, `magic`, `smart`, `insight` pada teks UI.
9. **Seksi bernomor & kode `F01–F12` di UI:** Nama tab polos berpola Fluxicon Disco + Process Discovery (`Data`, `Map`, `Statistics`, `Cases`, `Discovery`). Kode soal Bab 11 (`11.7 C`, `11.15`, `11.18`, `11.22`) dipertahankan di `Cases` dan modal `Ekspor` demi keterlacakan.
10. **Titik berdenyut / animasi status (`QTimer` untuk status):** Gunakan `BadgeStatus` statis (`✓ Valid`, `Memuat...`, `✕ Gagal`, `✓ Selesai`). Satu-satunya animasi status adalah bar progres saat memuat atau memproses discovery.
11. **Glow, blur, gradien, atau bayangan besar:** Dilarang memakai `QGraphicsBlurEffect`, `QGraphicsDropShadowEffect`, `qlineargradient`, atau `qradialgradient`.
12. **Font serif:** Dilarang memakai `Instrument Serif`, `Georgia`, atau `Times` pada judul/angka.
13. **Border kiri tebal berwarna pada kotak info:** Gunakan teks biasa atau badge penuh. (`border-left: 1px solid #E2E8F0` hanya digunakan sebagai pemisah panel samping pada `MapDetailPanel`).
14. **Tiga kartu ikon berjajar:** `KartuAngka` tidak memakai ikon.
15. **Pill teknologi di atas judul:** Info versi Python, PM4Py, Pandas, PySide6, `r4pm`, dan Graphviz (`dot`) diletakkan di dialog About (`ⓘ`).
16. **Placeholder statistik karangan:** Keadaan kosong memakai tanda `"—"` atau pesan jelas; jangan pernah mengisi angka contoh statis sebelum log dimuat.
17. **Kalimat fragmen bergaya slogan:** Pesan status ditulis sebagai kalimat utuh (`"Data dimuat dalam 7,78 detik."`), dan tombol memakai kata kerja (`"Ekspor"`, `"Ganti data"`, `"Jalankan Discovery"`).
18. **Animasi fade/slide saat pindah tab atau scroll:** Perpindahan tab instan tanpa `QPropertyAnimation` / `QGraphicsOpacityEffect`.
19. **Tekstur / dithering / noise / pola piksel:** Semua isian datar satu warna.
20. **Duplikasi pesan status:** Informasi pemuatan cukup tampil satu kali di baris status tab `Data`.

---

## 5. Struktur Antarmuka (Header + Banner Filter + 5 Tab Utama)

### Header (`64 px`, latar `#0B1F5C`)
* **Kiri:** Judul `Process Mining Analyzer`, tombol `ⓘ` (membuka `AboutDialog`), dan nama berkas aktif (`lbl_header_file`).
* **Kanan:** Dropdown `Ganti data ▾` (`Impor Berkas XES (.xes / .xes.gz)...`, `Jalankan Ulang Semua Analisis`), dan tombol kuning `Ekspor` (membuka `ExportDialog` untuk CSV ringkasan, CSV granular per soal / paket 11 berkas, atau laporan HTML).
* **Banner Filter Aktif (`ActiveFilterBanner`, tepat di bawah bilah tab):** Tersembunyi pada log penuh; muncul otomatis saat subset filter aktif diterapkan (`Filter aktif (N lapis): ...`) bersama tombol `Reset ke Log Penuh`.

### 5 Tab Utama (Arsitektur Fluxicon Disco + Process Discovery)
1. **`Data`** (F01, F02 & F08 — ringkasan & validasi log)
   * Baris status (`BadgeStatus` + bar progres bertahap + pesan waktu muat).
   * 5 `KartuAngka`: `Case`, `Event`, `Aktivitas`, `Resource unik`, `Rata-rata durasi`.
   * 6 `ChipStatus` validasi atribut: `Case ID`, `concept:name`, `timestamp`, `lifecycle`, `resource`, `org:group`, serta baris ringkasan atribut tambahan terdeteksi (mis. `Diagnose`, `Age`, `CRP` pada Sepsis).
   * Kolom kiri: `Aktivitas terbanyak` (top 5 + tautan `Lihat semua ... aktivitas`) dan **`Distribusi lifecycle`** (`complete`, `schedule`, `start`, dll.).
   * Kolom kanan: `Durasi case` (toggle `Hari`/`Jam`/`Detik`, 5 baris label-nilai `Minimum`, `Median`, `Maksimum`, `Simpangan baku`, `Rentang waktu`, dropdown `Ketelitian`, **`HistogramDurasiWidget`** dengan garis batas merah di hari ke-45 + ringkasan Fast/Slow, tautan `Daftar case dan durasi` serta `Rincian Fast vs Slow`).
2. **`Map`** (Waterfall Directly-Follows Graph + Process Animation)
   * Toolbar atas: slider `Zoom`, tombol `Fit` & `100%`, kotak pencarian `Cari aktivitas di peta...`, dan pintasan `Filter & Kueri`.
   * Kanvas graf interaktif `DfgGraphicsView` (tata letak *waterfall* berarah, node `Mulai Log` / `Selesai Log`, ketebalan panah proporsional, *click-to-filter* aktivitas).
   * Footer kontrol animasi: tombol `▶ Animasi`, scrubber lini masa, pemilih kecepatan (`1x`, `2x`, `5x`), status node terpilih, dan tombol `Saring ke Log Aktif`.
   * Panel kanan **`Detail Peta Proses`** (`MapDetailPanel`): 2 slider vertikal (`Aktivitas %`, `Jalur %`), tombol mode metrik `Frekuensi` vs `Performa`, pemilih agregasi (`Absolut (Event)`, `Case`, `Mean durasi`, `Median durasi`), opsi `Tampilkan metrik sekunder`, dan ringkasan jumlah aktivitas/jalur tampil.
3. **`Statistics`** (4 Tampilan: `Ringkasan`, `Aktivitas`, `Resource`, `Filter & Kueri`)
   * **`Ringkasan`:** 6 jenis grafik (`Event dari waktu ke waktu`, `Case aktif per waktu`, `Varian case`, `Event per case`, `Durasi case`, `Utilisasi resource`) via `StatsChartWidget`, KPI ringkas di kanan, serta tabel bawah switchable `Cases` | `Variants` dengan *inline proportional bar* (`BarColumnTableModel`).
   * **`Aktivitas` & `Resource`:** Tabel detail metrik per aktivitas dan per resource (jumlah event, complete, persentase, jumlah case, aktivitas dominan) dengan pencarian dan *inline bar*.
   * **`Filter & Kueri`:** Bilah kustom responsif (`FlowLayout`) dengan 9 aturan filter:
     - `Contains Activity`, `Endpoint Activity (Akhir Trace)`, `Repeated Activity (>= N kali)`, `Same Resource (>= N kali)`, `Eventually Follows (A -> B)`, `Performance (Durasi Hari)`, `Top Varian (Variation)`, `Activity Filter (Custom String)` (mode `Starts with`, `Contains`, `Ends with`, `Exact`, `Regex` + `Peka huruf`), dan `Lifecycle Filter` (pilihan dinamis `LifecycleCheckBox` dari log aktif + `Pilih Semua` / `Kosongkan`) dengan cakupan `Simpan event cocok`, `Kecualikan event cocok`, atau `Simpan case yang memuat`.
     - Kartu jawaban (`QueryAnswerCard`), tabel virtual bukti case, `StripAlur`, dan aksi `Buka di Cases`, `Ekspor CSV hasil ini`, `Terapkan ke Log Aktif` (mendukung *stacking*), dan `Jalankan ulang`.
4. **`Cases`** (Tampilan 3-Panel ala Disco)
   * Panel kiri: daftar `Variants` (klik varian untuk menyaring daftar case).
   * Panel tengah: pencarian `Case ID` (*debounce* `180 ms`), dropdown filter soal Bab 11 (`Semua case`, `11.7 C`, `11.7 D`, `11.7 E`, `11.15`, `11.18`, `11.22`), `Reset`, dan tabel virtual `Case ID`, `Event`, `Lolos di`.
   * Panel kanan: `CaseTimelineStripWidget`, kartu ringkasan meta (`Event`, `Mulai`, `Durasi`, `Varian`), dan switcher **`Graph` | `Table`** (kartu alur event berurutan lengkap dengan panah waktu tunggu antar event pada `Graph`, dan tabel terstruktur + `ActivityLifecycleDelegate` + opsi `Tampilkan detail` pada `Table`).
5. **`Discovery`** (Tahap 2: F09, F10, F11, F12)
   * Bar kontrol (`FlowLayout`): pemilih `Algoritma` (`Alpha Miner (Default)` / `Inductive Miner` / `Heuristics Miner`), parameter dinamis (`Noise threshold` untuk Inductive Miner atau `Dependency threshold` untuk Heuristics Miner), `Cakupan` (`Seluruh log` / `Subset case` — mengikuti subset filter aktif bila ada), serta tombol `Jalankan Discovery`, `Evaluasi Model`, `Discovery dan Evaluasi`, dan `Filter & Kueri`.
   * Splitter vertikal:
     - Atas: toolbar zoom (`Zoom -`, `Zoom +`, `Fit`, `100%`), label marking (`IM`, `FM`), `Ekspor PNG`, `Ekspor SVG`, 4 badge statistik Petri net (`Place`, `Visible transition`, `Silent transition (tau)`, `Arc`), dan kanvas interaktif `PetriNetGraphicsView`.
     - Bawah: 5 `KartuAngka` (`Correctness (Soundness)`, `Fitness (log_fitness)`, `Precision (TBR)`, `Generalization (TBR)`, `Simplicity`), tombol `Ekspor Metrik CSV`, dan panel `QTextBrowser` diagnostik soundness serta interpretasi kualitas model.

---

## 6. Aturan Teknis PySide6 (Wajib Dipatuhi Kontributor)

1. **Isolasi Stylesheet Qt (Mencegah Artefak Garis/Kotak):**
   * Di Qt, `QLabel` adalah turunan `QFrame`. Selalu pertahankan reset global `QLabel { background: transparent; border: none; padding: 0px; margin: 0px; }` di `APP_STYLESHEET` dan sertakan `background: transparent; border: none;` pada setiap inline `QLabel.setStyleSheet(...)`.
   * Setiap wadah `QFrame` atau `QTabWidget` yang diberi stylesheet **wajib** memakai `#objectName` (contoh: `QFrame#KartuAngka`, `QFrame#MainHeader`, `QTabWidget#BodyStack`) agar `border` atau `background` tidak merembes ke tombol, input, atau label di dalamnya.
2. **Perataan Header & Isi Tabel:**
   * Semua header kolom dan sel di `VirtualColumnTableModel`, `BarColumnTableModel`, `Simple3ColTableModel`, dan `QTableView` diratakan kiri (`Qt.AlignLeft | Qt.AlignVCenter`) agar header sejajar sempurna dengan datanya.
3. **Skala Data Besar (31.509+ Case / 1,2 Juta+ Event):**
   * Wajib menggunakan `QTableView` + `QAbstractTableModel` (dilarang `QTableWidget`).
   * Untuk tabel berjumlah puluhan ribu baris (`table_exp_cases`, `CaseDurationDialog`), gunakan `QHeaderView.Interactive` dengan lebar kolom tetap dan hindari `df.iterrows()` maupun `QHeaderView.ResizeToContents` agar UI tidak membeku saat rendering.
   * Wajib gunakan `QTimer` *debounce* (`180 ms`) pada kolom pencarian dan `AnalysisWorker` / `DiscoveryWorker` (`QThread`) untuk pemrosesan PM4Py.
