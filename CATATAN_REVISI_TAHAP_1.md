# Catatan Revisi Aplikasi Tahap 1 dan Integrasi General-Purpose

Dokumen ini mencatat penyempurnaan aplikasi **Tahap 1** sebagai prasyarat pengembangan **Tahap 2** agar aplikasi bersifat *general-purpose* (dapat memproses berbagai event log XES standar, tidak terbatas pada dataset BPI Challenge 2017) sambil mempertahankan seluruh fungsi dan akurasi analisis BPIC17.

---

## 1. Masukan & Hasil Audit Tahap 1

Berdasarkan evaluasi struktur aplikasi Tahap 1 dan kebutuhan integrasi *general-purpose* Tahap 2:
1. **Identitas & Penamaan Masih Spesifik BPIC17**: Judul jendela utama (`BPIC17 Event Log Desktop Analyzer`), judul header (`BPIC17 Analyzer`), deskripsi dialog `About`, deskripsi CLI `main.py`, dan nama berkas default ekspor CSV/HTML (`ringkasan_jawaban_bpic17.csv`, `laporan_analisis_bpic17.html`) masih menanamkan label `BPIC17`.
2. **Penanganan Atribut Opsional & Metadata Umum**: Pada dataset non-BPIC17 seperti **Sepsis Cases** (`Sepsis Cases - Event Log.xes.gz`), kolom `org:resource` tidak tersedia dan digantikan oleh `org:group`, serta terdapat atribut domain medis (`Diagnose`, `Age`, `CRP`, `Leucocytes`, `LacticAcid`, dll.). Aplikasi sebelumnya hanya menampilkan status `lifecycle` & `resource` serta mengasumsikan `OfferID` & `EventID` di kolom detail *Case Explorer* dan menandai setiap log non-sintetis sebagai `BPIC17` di `ChecklistDrawer`.
3. **Kesiapan Komponen Impor & Preprocessing Reusable**: Komponen impor XES (`src/core.py`) perlu mengekspor metadata atribut terdeteksi dan menyediakan titik masuk pembersihan/pengurutan DataFrame yang seragam agar dapat dipakai ulang oleh mesin analisis Tahap 1 (`src/analyzer.py`) maupun mesin *process discovery* & evaluasi Tahap 2 (`src/discovery.py`).

---

## 2. Daftar Perubahan yang Dilakukan

| Berkas | Perubahan yang Diterapkan | Tujuan Revisi |
| :--- | :--- | :--- |
| [`src/core.py`](src/core.py) | Menambahkan `has_org_group`, `detected_trace_attributes`, dan `detected_event_attributes` pada `ValidationReport`; memperbarui peringatan absennya `org:resource` agar mendeteksi `org:group` secara umum; menambahkan status `Graphviz (dot)` pada `get_environment_info()`. | Mendukung validasi dan pelaporan atribut pada sembarang event log XES (termasuk Sepsis Cases). |
| [`src/exporter.py`](src/exporter.py) | Mengubah `<title>` dan `<h1>` `generate_html_report()` menjadi dinamis mengikuti `ctx.report.file_name`; menambahkan `build_discovery_metrics_dataframe()` dan `export_discovery_metrics_csv()`. | Menghilangkan judul HTML yang tertanam khusus BPIC17 dan mendukung ekspor metrik Tahap 2. |
| [`main.py`](main.py) | Memperbarui `applicationName` menjadi `Process Mining Desktop Analyzer`, memperbarui deskripsi CLI, dan menambahkan argumen opsional `--sepsis` di samping `--file` dan `--synthetic`. | Menjadikan entrypoint desktop bersifat umum dan memudahkan peluncuran dataset Tahap 2. |
| [`src/gui.py`](src/gui.py) | Mengubah judul header menjadi `Process Mining Analyzer`; memperbarui `AboutDialog`; menambahkan `ChipStatus("org:group")` dan ringkasan atribut terdeteksi di tab `Data`; menambahkan menu `Muat Dataset Sepsis Cases (.xes.gz)`; mengubah kolom detail `Case Explorer` agar dinamis menampilkan atribut non-inti log aktif (`OfferID`/`EventID` untuk BPIC17, atau atribut event terdeteksi seperti `org:group`/`Diagnose`/`CRP` untuk Sepsis); memisahkan flag `seen_bpic17`, `seen_sepsis`, dan `seen_synthetic`; membuat nama berkas ekspor dinamis per dataset. | Integrasi aplikasi desktop satu pintu yang bersih untuk BPIC17, Sepsis, maupun berkas XES lain. |

---

## 3. Bukti Uji Ulang (Regression & General-Purpose Verification)

### 3.1 Pengujian Unit & Integrasi Otomatis (`pytest`)
Seluruh pengujian Tahap 1 (`24` test pada `test_edge_cases.py`, `test_f01_f02_data_processing.py`, dan `test_gui_and_perf.py`) serta `7` test baru Tahap 2 (`test_discovery_and_metrics.py`) dijalankan ulang dan seluruh **31/31 test lulus (`PASSED`)** tanpa ada fitur Tahap 1 yang rusak.

### 3.2 Verifikasi Regresi Dataset Utama BPIC17 (`BPI Challenge 2017.xes.gz`)
Pengujian ulang fungsi Tahap 1 pada berkas `data/BPI Challenge 2017.xes.gz` menghasilkan angka yang **100% identik** dengan Tahap 1:
- **Total Case**: `31.509`
- **Total Event**: `1.202.267`
- **Exercise 11.7 C (`Contains O_Accepted`)**: `17.228` case
- **Exercise 11.7 D (`Contains O_Refused`)**: `3.720` case
- **Exercise 11.7 E (`Endpoint == O_Cancelled`)**: `4.436` case
- **Exercise 11.15 (`W_Assess potential fraud` complete $\ge 2\times$)**: `13` case
- **Exercise 11.18 (Same valid `org:resource`)**: `3` case
- **Exercise 11.22 (`O_Cancelled` $\rightarrow$ `O_Accepted`)**: `902` case

### 3.3 Verifikasi Impor Umum pada Dataset Sepsis Cases (`Sepsis Cases - Event Log.xes.gz`)
- **Status Validasi**: `Valid` (`is_valid = True`, tidak ada error meskipun terdapat trace dengan ID `'NA'` pada dataset asli Sepsis).
- **Total Case**: `1.050` | **Total Event**: `15.214` | **Aktivitas Unik**: `16`
- **Durasi Case**: Rata-rata `28,4691` hari, Median `5,3434` hari, Minimum `0,0014` hari, Maksimum `422,3239` hari.
- **Deteksi Atribut**: `org:group` terdeteksi aktif; `org:resource` tidak tersedia dan memicu peringatan informatif tanpa menghentikan analisis.
