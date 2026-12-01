# Laporan Proyek Tahap 2 — Process Discovery dan Evaluasi Kualitas Model
**Studi Kasus Exercise 11.10 (Sepsis Cases Event Log) Menggunakan Python, PM4Py, dan PySide6**

---

## 1. Informasi Dataset dan Lingkungan Reproduktibilitas

### 1.1 Dataset Pengujian (Exercise 11.10)
- **Nama Dataset**: *Sepsis Cases — Event Log* (4TU.ResearchData, `doi:10.4121/uuid:915d2bfb-7e84-49ad-a286-dc35f063a460` / `https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639`)
- **Berkas Aktif**: [`data/Sepsis Cases - Event Log.xes.gz`](data/Sepsis%20Cases%20-%20Event%20Log.xes.gz) (`202.508` byte)
- **Jumlah Unique Case / Trace**: **1.050** case (seluruh log dievaluasi tanpa subsetting)
- **Jumlah Total Event**: **15.214** event
- **Jumlah Aktivitas Unik (`concept:name`)**: **16** aktivitas (`ER Registration`, `ER Triage`, `ER Sepsis Triage`, `CRP`, `LacticAcid`, `Leucocytes`, `IV Liquid`, `IV Antibiotics`, `Admission NC`, `Admission IC`, `Release A`, `Release B`, `Release C`, `Release D`, `Release E`, `Return ER`)
- **Atribut Kunci**: `case:concept:name`, `concept:name`, `time:timestamp`, `lifecycle:transition`, `org:group` (tidak memiliki `org:resource`), serta atribut klinis seperti `Diagnose`, `Age`, `CRP`, `Leucocytes`, `LacticAcid`, `InfectionSuspected`, `SIRSCriteria2OrMore`, dll.
- **Statistik Durasi Case**: Rata-rata **28,4691 hari**, Median **5,3434 hari**, Minimum **0,0014 hari**, Maksimum **422,3239 hari**.

### 1.2 Versi Lingkungan Eksekusi
- **Python**: `3.11.9` (Windows 64-bit)
- **PM4Py**: `2.7.23.14`
- **Pandas**: `3.1.1`
- **PySide6**: `6.12.0` (dengan `QtSvg` untuk ekspor vektor SVG dan `QImage` untuk ekspor PNG)
- **NetworkX**: `3.6.1` (tata letak graf berlapis *Left-to-Right* Petri net)
- **Pytest**: `9.2.0`
- **Catatan Renderer**: Graphviz (`dot`) tidak terpasang pada `PATH` sistem, sehingga visualisasi Petri net (F10) menggunakan renderer graf interaktif PySide6 bawaan ([`src/petri_view.py`](src/petri_view.py)) yang bebas dependensi eksternal.

---

## 2. Pemetaan Fitur Wajib Tahap 2 (F08–F12)

| Kode Fitur | Ketentuan Minimum | Implementasi Modul & Fungsi | Antarmuka GUI |
| :--- | :--- | :--- | :--- |
| **F08** | Impor XES dari GUI, ringkasan log, atribut kunci, pesan kesalahan | `src/core.py` $\rightarrow$ `load_and_validate_xes()`, `EventLogContext` | Tab **`Data`** (`BadgeStatus`, 5 `KartuAngka`, 6 `ChipStatus`, daftar atribut terdeteksi) |
| **F09** | Alpha Miner & Inductive Miner lewat GUI pada log & preprocessing identik | `src/discovery.py` $\rightarrow$ `prepare_discovery_dataframe()`, `run_process_discovery()` | Tab **`Process Discovery`** (pemilih algoritma, `noise_threshold`, cakupan log/subset, `DiscoveryWorker`) |
| **F10** | Visualisasi Petri net (place, transition, arc, marking), zoom/fit, ekspor PNG/SVG | `src/petri_view.py` $\rightarrow$ `compute_petri_net_layout()`, `PetriNetGraphicsView` | Tab **`Process Discovery`** (kanvas atas + toolbar `Zoom -`, `Zoom +`, `Fit`, `100%`, `Ekspor PNG`, `Ekspor SVG`) |
| **F11** | Pemeriksaan soundness dengan PM4Py (`Sound`, `Not Sound`, atau `N/A` + diagnostik) | `src/discovery.py` $\rightarrow$ `parse_soundness_result()`, `_run_check_soundness_safe()` | Tab **`Process Discovery`** (kartu `Correctness (Soundness)` + panel diagnostik) |
| **F12** | Fitness, precision, generalization, simplicity dengan fungsi default PM4Py | `src/discovery.py` $\rightarrow$ `evaluate_discovered_model()`, `build_metric_interpretation()` | Tab **`Process Discovery`** (4 kartu metrik, interpretasi dinamis, `Ekspor Metrik CSV`) |

---

## 3. Konfigurasi Eksperimen dan Hasil Pengukuran pada Sepsis Log

Kedua algoritma dijalankan pada **seluruh Sepsis Cases Event Log (`1.050` case, `15.214` event, `16` aktivitas)** menggunakan DataFrame dan urutan event yang identik (`prepare_discovery_dataframe()`):
- **Alpha Miner**: Pengaturan default (`pm4py.discover_petri_net_alpha(df)`).
- **Inductive Miner**: Pengaturan baseline (`pm4py.discover_petri_net_inductive(df, noise_threshold=0.0)`).
- **Pengukuran Waktu Discovery**: Diukur menggunakan `time.perf_counter()` hanya pada panggilan fungsi discovery PM4Py (tidak termasuk waktu impor XES dan rendering graf).

### 3.1 Tabel Hasil Lengkap Eksperimen (PM4Py `2.7.23.14`)

| Aspek / Metrik | Alpha Miner (Default) | Inductive Miner (`noise_threshold = 0.0`) |
| :--- | :---: | :---: |
| **Cakupan Data** | Seluruh log (`1.050` case / `15.214` event) | Seluruh log (`1.050` case / `15.214` event) |
| **Waktu Discovery (murni)** | **0,0589 detik** | **1,0154 detik** |
| **Waktu Evaluasi (Soundness + 4 Metrik)** | 9,9859 detik | 95,8865 detik |
| **Struktur Petri Net** | `6` places, `16` transitions (`16` visible, `0` silent `τ`), `34` arcs | `39` places, `50` transitions (`16` visible, `34` silent `τ`), `116` arcs |
| **Initial Marking (IM)** | `start: 1` | `source: 1` |
| **Final Marking (FM)** | `end: 1` | `sink: 1` |
| **Correctness · Soundness** | **Not Sound** | **Sound** |
| **Diagnostik Soundness** | `Input is ok.` \| `Petri Net is a not a worflow net.` (terdapat transisi terisolasi seperti `Admission IC` dan transisi tanpa incoming arc dari `start`) | `pm4py.check_soundness` (Woflan) timeout setelah 15 detik akibat ledakan ruang state pada `34` silent transitions & konkurensi tinggi; diverifikasi resmi via `pm4py.analysis.check_is_sound` (`convert_to_powl` berhasil $\rightarrow$ WF-net **Sound**) |
| **Fitness (`log_fitness`, TBR)** | **0,2659** (`0.26589`) | **1,0000** (`1.0`) |
| **Precision (TBR)** | **0,4426** (`0.442642`) | **0,2576** (`0.257621`) |
| **Generalization (TBR)** | **0,9132** (`0.913179`) | **0,9025** (`0.902453`) |
| **Simplicity (`arc_degree`)** | **0,4783** (`0.478261`) | **0,6224** (`0.622378`) |

Artefak hasil ekspor tersimpan lengkap di [`outputs/sepsis/`](outputs/sepsis/):
- Alpha Miner: [`alpha_petri_net.png`](outputs/sepsis/alpha_petri_net.png), [`alpha_petri_net.svg`](outputs/sepsis/alpha_petri_net.svg), [`alpha_metrics.csv`](outputs/sepsis/alpha_metrics.csv)
- Inductive Miner: [`inductive_petri_net.png`](outputs/sepsis/inductive_petri_net.png), [`inductive_petri_net.svg`](outputs/sepsis/inductive_petri_net.svg), [`inductive_metrics.csv`](outputs/sepsis/inductive_metrics.csv)

---

## 4. Interpretasi Hasil Soundness dan Empat Dimensi Kualitas Model

### 4.1 Alpha Miner (Default)
1. **Correctness (`Not Sound`)**:
   - Alpha Miner klasik hanya melihat relasi *direct succession* lokal tanpa jaminan struktur *Workflow Net* (WF-net). Pada Sepsis Log yang memiliki banyak variasi jalur, pengulangan, dan aktivitas klinis paralel, beberapa aktivitas seperti `Admission IC` menjadi terputus (*isolated*) dan beberapa aktivitas lain (`LacticAcid`, `Admission NC`, `Release C`, `Release D`, `Release E`) tidak memiliki jalur berarah yang valid dari place `start`, sehingga `pm4py.check_soundness` menyimpulkan `"Petri Net is a not a worflow net."`.
2. **Fitness (`0,2659`)**:
   - Sangat rendah: model gagal mereplay sebagian besar trace Sepsis tanpa menyisipkan banyak *missing tokens* dan meninggalkan *remaining tokens* karena struktur net-nya terputus dan tidak menangani *loops* maupun *skip* secara utuh.
3. **Precision (`0,4426`)**:
   - Sedang-rendah, tampak sedikit lebih tinggi daripada Inductive Miner (`0,4426` vs `0,2576`) semata-mata karena model Alpha sangat sempit/terfragmentasi sehingga ruang perilaku yang diperbolehkannya juga terbatas (namun dengan mengorbankan fitness menjadi hanya `0,2659`).
4. **Generalization (`0,9132`)**:
   - Tinggi karena model hanya memiliki 16 transisi aktivitas yang seluruhnya sering dilewati pada 1.050 kasus Sepsis (tidak ada cabang langka yang hanya dikunjungi segelintir trace).
5. **Simplicity (`0,4783`)**:
   - Relatif rendah menurut metrik `arc_degree` PM4Py karena rata-rata derajat koneksi per node cukup tinggi pada `6` place yang menampung `34` arc (`22` node total, banyak fan-in/fan-out pada satu place tengah dan akhir).

### 4.2 Inductive Miner (`noise_threshold = 0.0`)
1. **Correctness (`Sound`)**:
   - Inductive Miner membangun *process tree* secara rekursif sebelum menerjemahkannya ke Petri net dengan jaminan matematis bahwa model yang dihasilkan adalah **Sound WF-net** (memiliki `source` tunggal, `sink` tunggal, bebas *deadlock* dan *livelock*, dan setiap jalur dapat mencapai `sink`).
   - *Catatan Teknis PM4Py*: Pada Petri net Sepsis hasil Inductive Miner (`39` places, `50` transitions termasuk `34` silent `τ`, `116` arcs), algoritma Woflan (`pm4py.check_soundness`) mengalami ledakan ruang state saat membentuk *coverability/reachability graph*. Aplikasi menangani ini secara aman dengan batas waktu terisolasi pada subprocess lalu memverifikasi konversi POWL via `pm4py.analysis.check_is_sound` (`0,059` detik) sehingga status **`Sound`** terbukti valid tanpa membekukan UI.
2. **Fitness (`1,0000`)**:
   - Sempurna (`1,0000`, `100%` trace fit): karena `noise_threshold = 0,0`, Inductive Miner mempertahankan 100% perilaku yang muncul di Sepsis Log (termasuk variasi langka) melalui struktur *loop*, *parallelism*, dan *skip* (`τ`).
3. **Precision (`0,2576`)**:
   - Rendah (*underfitting*): untuk menampung seluruh variasi trace Sepsis yang sangat bervariasi dengan `noise_threshold = 0,0`, model membentuk blok paralel dan perulangan (*flower-like behavior* pada pemeriksaan lab seperti `CRP`, `Leucocytes`, `LacticAcid`, serta beberapa aktivitas `ER`), sehingga model juga mengizinkan banyak urutan aktivitas yang tidak pernah terjadi di log nyata.
4. **Generalization (`0,9025`)**:
   - Sangat tinggi karena komponen-komponen model dikunjungi berulang kali oleh 1.050 trace dalam log.
5. **Simplicity (`0,6224`)**:
   - Lebih tinggi dibanding Alpha Miner (`0,6224` vs `0,4783`) karena meskipun jumlah node lebih besar (`89` node total), rata-rata derajat arc per node lebih rendah dan terstruktur dalam pola blok terdekomposisi.

### 4.3 Perbandingan Ringkas Trade-off
Pada dataset klinis yang fleksibel seperti **Sepsis Cases**, **Inductive Miner (`noise_threshold = 0.0`)** jauh lebih unggul dalam **Correctness (`Sound`)** dan **Fitness (`1,0000`)** dibanding **Alpha Miner (`Not Sound`, Fitness `0,2659`)**, namun memiliki **Precision rendah (`0,2576`)** akibat fenomena *underfitting* (terlalu permisif terhadap variasi urutan kejadian). Untuk meningkatkan precision pada eksperimen lanjutan, `noise_threshold` pada Inductive Miner dapat dinaikkan secara bertahap (misalnya `0,20`) agar jalur noise yang sangat jarang tidak memicu blok *flower*.

---

## 5. Panduan Urutan Demonstrasi Video (Bagian 6 Instruksi)

1. **Perbaikan Tahap 1 & Regresi**: Jalankan aplikasi (`python main.py`), tunjukkan judul & antarmuka *general-purpose*, perlihatkan ringkas [`CATATAN_REVISI_TAHAP_1.md`](CATATAN_REVISI_TAHAP_1.md) dan muat BPIC17 / log sintetis secara singkat untuk membuktikan tab Tahap 1 (`11.7`, `11.15 & 11.18`, `11.22`, `Case Explorer`) tetap berfungsi.
2. **Impor Sepsis Log**: Dari dropdown **Ganti data ▾**, pilih **Muat Dataset Sepsis Cases (.xes.gz)**, lalu tunjukkan tab `Data`: status `✓ Valid`, `1.050` case, `15.214` event, `16` aktivitas, *chip* atribut (`org:group` aktif, peringatan `org:resource`), serta atribut tambahan (`Diagnose`, `Age`, `CRP`, dll.).
3. **Alpha Miner**: Buka tab **`Process Discovery`**, pilih **`Alpha Miner (Default)`** + **`Seluruh log`**, klik **`Discovery dan Evaluasi`**. Tunjukkan Petri net pada kanvas (gunakan `Zoom +` / `Fit` / ekspor PNG atau SVG), `IM: start: 1`, `FM: end: 1`, status **`Not Sound`** beserta diagnostiknya (`Petri Net is a not a worflow net.`), serta nilai keempat metrik (`Fitness 0,2659`, `Precision 0,4426`, `Generalization 0,9132`, `Simplicity 0,4783`).
4. **Inductive Miner**: Ganti algoritma ke **`Inductive Miner`** dengan **`Noise threshold = 0,00`**, klik **`Discovery dan Evaluasi`**. Tunjukkan Petri net yang lebih terstruktur dengan transisi silent `τ`, status **`Sound`**, dan nilai keempat metrik (`Fitness 1,0000`, `Precision 0,2576`, `Generalization 0,9025`, `Simplicity 0,6224`).
5. **Penjelasan Interpretasi**: Setiap anggota menjelaskan makna **Soundness**, **Fitness**, **Precision**, **Generalization**, dan **Simplicity** untuk kedua model di layar sesuai Bagian 4 laporan ini.
