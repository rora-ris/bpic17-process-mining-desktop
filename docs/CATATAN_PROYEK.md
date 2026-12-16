# Catatan Proyek — Revisi Tahap 1, Pengembangan Tahap 2 & Penataan Repositori

Dokumen ini mencatat perjalanan penyempurnaan aplikasi dari **Tahap 1** (analisis BPIC17 Bab 11 FBPM) menuju aplikasi *general-purpose* **Tahap 2** (Process Discovery & Evaluasi Model pada Sepsis Cases serta eksplorasi interaktif ala Fluxicon Disco), lengkap dengan hasil penataan struktur repositori dan verifikasi regresi terbaru.

---

## Bagian 1 — Catatan Revisi Tahap 1 dan Integrasi General-Purpose

Dokumen awal Tahap 1 diaudit sebagai prasyarat pengembangan Tahap 2 agar aplikasi dapat memproses sembarang event log XES standar sambil mempertahankan akurasi analisis BPIC17.

### 1.1 Masukan & Hasil Audit Tahap 1
1. **Identitas & Penamaan Masih Spesifik BPIC17**: Judul jendela utama (`BPIC17 Event Log Desktop Analyzer`), judul header (`BPIC17 Analyzer`), deskripsi dialog `About`, deskripsi CLI [`../main.py`](../main.py), dan nama berkas default ekspor masih menanamkan label `BPIC17`.
2. **Penanganan Atribut Opsional & Metadata Umum**: Pada dataset non-BPIC17 seperti **Sepsis Cases**, kolom `org:resource` tidak tersedia dan digantikan oleh `org:group`, serta terdapat atribut klinis (`Diagnose`, `Age`, `CRP`, `Leucocytes`, `LacticAcid`, dll.). Aplikasi perlu mendeteksi atribut non-inti secara dinamis pada tab `Data` dan `Cases`.
3. **Kesiapan Komponen Impor & Preprocessing Reusable**: Modul [`../src/core.py`](../src/core.py) perlu mengekspor metadata atribut terdeteksi dan menyediakan *preprocessing* DataFrame yang seragam bagi mesin analisis Tahap 1 ([`../src/analyzer.py`](../src/analyzer.py)) maupun mesin *process discovery* Tahap 2 ([`../src/discovery.py`](../src/discovery.py)).

### 1.2 Daftar Perubahan Fondasi General-Purpose

| Berkas | Perubahan yang Diterapkan | Tujuan Revisi |
| :--- | :--- | :--- |
| [`../src/core.py`](../src/core.py) | Menambahkan `has_org_group`, `detected_trace_attributes`, dan `detected_event_attributes` pada `ValidationReport`; memperbarui peringatan absennya `org:resource` agar mendeteksi `org:group`; menambahkan status `Graphviz (dot)` pada `get_environment_info()`. | Mendukung validasi dan pelaporan atribut pada sembarang event log XES (termasuk Sepsis Cases). |
| [`../src/exporter.py`](../src/exporter.py) | Mengubah `<title>` dan `<h1>` `generate_html_report()` menjadi dinamis mengikuti `ctx.report.file_name`; menambahkan `build_discovery_metrics_dataframe()`, `export_discovery_metrics_csv()`, dan `get_export_target_dataframe()`. | Menghilangkan judul HTML yang tertanam khusus BPIC17, mendukung ekspor CSV granular, dan mendukung ekspor metrik Tahap 2. |
| [`../main.py`](../main.py) | Memperbarui `applicationName` menjadi `Process Mining Desktop Analyzer`, memperbarui deskripsi CLI, dan menambahkan argumen `--sepsis` di samping `--file` dan `--synthetic`. | Menjadikan entrypoint desktop bersifat umum dan memudahkan peluncuran dataset Tahap 2. |
| [`../src/gui.py`](../src/gui.py) | Mengubah judul header menjadi `Process Mining Analyzer`, memperbarui `AboutDialog`, menambahkan `ChipStatus("org:group")` & daftar atribut tambahan terdeteksi, serta mengubah kolom detail di tab `Cases` agar dinamis mengikuti atribut non-inti log aktif. | Integrasi aplikasi desktop satu pintu yang bersih untuk BPIC17, Sepsis Cases, maupun berkas XES lain. |

---

## Bagian 2 — Log Pengembangan Tahap 2, Penyempurnaan UI & Filtering

Berikut ringkasan kronologis pengembangan fitur setelah fondasi *general-purpose* selesai:

1. **Optimasi Performa Log Besar & Redesign Model Tabel Virtual (PR #7)**:
   - Integrasi parser akselerator Rust (`r4pm` dan `rustxes`), jalur cepat NumPy *contiguous-trace* $O(N)$, indeks *slice* case $O(1)$ di [`../src/core.py`](../src/core.py), serta `VirtualColumnTableModel` dan `BarColumnTableModel` di [`../src/gui.py`](../src/gui.py) untuk menangani 31.509 case dan 1,2 juta event tanpa membekukan UI.
2. **Ekspor CSV Granular per Soal & Paket 11 Berkas (PR #8)**:
   - Menambahkan pilihan ekspor granular per tabel soal (Overview, 11.7 A–E, 11.15, 11.18, 11.22) ataupun paket lengkap 11 berkas sekaligus di `ExportDialog` dan [`../src/exporter.py`](../src/exporter.py).
3. **Implementasi Process Discovery & Evaluasi Model Tahap 2 (PR #9 & PR #11)**:
   - Menambahkan [`../src/discovery.py`](../src/discovery.py) (`Alpha Miner`, `Inductive Miner`, pemeriksaan soundness dengan isolasi subprocess + verifikasi `pm4py.analysis.check_is_sound` bila Woflan timeout, serta 4 metrik kualitas PM4Py: Fitness, Precision, Generalization, Simplicity).
   - Menambahkan [`../src/petri_view.py`](../src/petri_view.py) untuk visualisasi Petri net interaktif *Left-to-Right* berbasis NetworkX + Qt lengkap dengan zoom/fit dan ekspor PNG/SVG bebas ketergantungan binary Graphviz.
4. **Redesain Antarmuka 5-Tab Fluxicon Disco + Penyederhanaan Navigasi (PR #10 & PR #12)**:
   - Menggabungkan menu Tahap 1 & Tahap 2 menjadi 5 tab ringkas (**`Data`**, **`Map`**, **`Statistics`**, **`Cases`**, **`Discovery`**) dengan `DfgGraphicsView` *waterfall*, animasi proses, statistik 4 halaman, serta inspektor 3-panel `Cases` (`Variants`, daftar case, `Graph` | `Table`).
   - Menghapus panel geser `ChecklistDrawer` (PR #12) agar ruang kerja analisis lebih lega dan fokus.
   - Memperbaiki *waterfall layout*, *edge routing* Petri net, tabel *sortable*, *combo box popup*, dan menyederhanakan menu `Ganti data ▾` (`Impor Berkas XES...` dan `Jalankan Ulang Semua Analisis`).
5. **Filter Kustom Responsif: Activity Pattern & Lifecycle Filtering (PR #14)**:
   - Menyederhanakan tab **`Statistics` $\rightarrow$ `Filter & Kueri`** menjadi bilah kustom responsif (`FlowLayout`) dengan **9 jenis aturan filter**, termasuk penambahan **`Activity Filter (Custom String)`** (`starts_with`, `contains`, `ends_with`, `exact`, `regex`, *case-sensitive* opsional) dan **`Lifecycle Filter`** (daftar `LifecycleCheckBox` yang dihasilkan dinamis dari `lifecycle:transition` dataset aktif).
   - Menambahkan `build_filtered_event_context()` di [`../src/analyzer.py`](../src/analyzer.py) sehingga filter level event (`Simpan event cocok`, `Kecualikan event cocok`) dapat diterapkan sebagai subset aktif (**`Terapkan ke Log Aktif`**), ditumpuk (*stackable*), dan langsung dipakai ulang oleh tab `Map`, `Statistics`, `Cases`, maupun `Discovery`.
6. **Penambahan Heuristics Miner & Pemisahan Statistik Transisi Petri Net (PR #13)**:
   - Menambahkan **Heuristics Miner** (`pm4py.discover_petri_net_heuristics` dengan kontrol `Dependency threshold`) ke [`../src/discovery.py`](../src/discovery.py) dan tab `Discovery`.
   - Memisahkan jumlah transisi Petri net menjadi **`Visible transition`** (aktivitas teramati) dan **`Silent transition (tau)`** ($\tau$) baik di UI (`lbl_pn_visible`, `lbl_pn_silent`), interpretasi metrik, maupun ekspor CSV (`Visible Transitions`, `Silent Transitions`).
7. **Penataan Struktur Folder, Dokumentasi, & Pembaruan Artefak**:
   - Memindahkan seluruh dokumen laporan/desain/catatan ke [`docs/`](../docs/) (`LAPORAN_PROYEK_TAHAP_1.md`, `LAPORAN_PROYEK_TAHAP_2.md`, `CATATAN_PROYEK.md`, `DESIGN.md`) dan `DATA.xml` ke [`../data/DATA.xml`](../data/DATA.xml).
   - Menghapus duplikat `BPI Challenge 2017.xes.gz` di root proyek, menghapus folder duplikat `docs/images/`, serta menata ulang [`../screenshots/`](../screenshots/) ke dalam subdirektori [`../screenshots/bpic17/`](../screenshots/bpic17/) (8 tangkapan layar) dan [`../screenshots/sepsis/`](../screenshots/sepsis/) (5 tangkapan layar) sesuai UI 5-tab terkini.
   - Memperbarui [`../outputs/sepsis/`](../outputs/sepsis/) dengan hasil ekspor PNG, SVG, dan CSV metrik terbaru untuk ketiga algoritma (**Alpha Miner**, **Inductive Miner**, dan **Heuristics Miner**).
   - Memperbaiki fixture `synthetic_context` di [`../tests/test_edge_cases.py`](../tests/test_edge_cases.py) agar menulis berkas XES sementara ke `tmp_path_factory` sehingga eksekusi `pytest` tidak mengotori berkas terlacak [`../data/synthetic_edge_cases.xes`](../data/synthetic_edge_cases.xes).

---

## Bagian 3 — Bukti Uji Ulang & Verifikasi Terbaru

### 3.1 Pengujian Unit & Integrasi Otomatis (`pytest`)
Seluruh **36 pengujian** di 5 berkas uji ([`test_edge_cases.py`](../tests/test_edge_cases.py), [`test_f01_f02_data_processing.py`](../tests/test_f01_f02_data_processing.py), [`test_gui_and_perf.py`](../tests/test_gui_and_perf.py), [`test_discovery_and_metrics.py`](../tests/test_discovery_and_metrics.py), dan [`test_filtering.py`](../tests/test_filtering.py)) diverifikasi lulus 100% (`36 passed`).

### 3.2 Verifikasi Regresi Dataset Utama BPIC17 (`data/BPI Challenge 2017.xes.gz`)
Hasil pengujian ulang pada 31.509 case dan 1.202.267 event tetap **100% konsisten** dengan hasil Tahap 1:
- **Exercise 11.7 A & B**: `31.509` case (`100,00%`), Mean `21,8996` hari (`525,59` jam), Median `19,0877` hari.
- **Exercise 11.7 C (`Contains O_Accepted`)**: `17.228` case (`54,6764%`), Mean `18,1343` hari.
- **Exercise 11.7 D (`Contains O_Refused`)**: `3.720` case (`11,8062%`), Mean `16,8775` hari.
- **Exercise 11.7 E (`Endpoint == O_Cancelled`)**: `4.436` case (`14,0785%`), Mean `23,5104` hari.
- **Exercise 11.15 (`W_Assess potential fraud` complete $\ge 2\times$)**: `13` case (`0,0413%`), Mean `28,1619` hari.
- **Exercise 11.18 (Same valid `org:resource`)**: `3` case (`0,0095%`), Mean `36,9402` hari.
- **Exercise 11.22 (`O_Cancelled` $\rightarrow$ `O_Accepted`)**: `902` case (`2,8627%`), Mean `21,4004` hari.

### 3.3 Verifikasi Dataset Sepsis Cases (`data/Sepsis Cases - Event Log.xes.gz`)
- **Validasi & Statistik**: `1.050` case, `15.214` event, `16` aktivitas unik, `org:group` terdeteksi aktif (peringatan informatif untuk absennya `org:resource`), durasi rata-rata `28,4691` hari (median `5,3434` hari).
- **Alpha Miner (Default)**: `6` place, `16` visible / `0` silent `τ` transitions, `34` arcs, **Not Sound**, Fitness `0,2659`, Precision `0,4426`, Generalization `0,9132`, Simplicity `0,4783`.
- **Inductive Miner (`noise_threshold = 0.00`)**: `39` place, `16` visible / `34` silent `τ` transitions, `116` arcs, **Sound**, Fitness `1,0000`, Precision `0,2576`, Generalization `0,9025`, Simplicity `0,6224`.
- **Heuristics Miner (`dependency_threshold = 0.50`)**: `33` place, `16` visible / `58` silent `τ` transitions, `177` arcs, **Not Sound** (WF-net valid tetapi `33` place tidak tercakup S-component), Fitness `0,8972`, Precision `0,7033`, Generalization `0,8414`, Simplicity `0,4332`.
