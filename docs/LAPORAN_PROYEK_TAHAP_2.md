# Laporan Proyek Tahap 2 — Process Discovery dan Evaluasi Kualitas Model
**Studi Kasus Exercise 11.10 (Sepsis Cases Event Log) Menggunakan Python, PM4Py, dan PySide6**

---

## 1. Informasi Dataset dan Lingkungan Reproduktibilitas

### 1.1 Dataset Pengujian (Exercise 11.10)
- **Nama Dataset**: *Sepsis Cases — Event Log* (4TU.ResearchData, `doi:10.4121/uuid:915d2bfb-7e84-49ad-a286-dc35f063a460` / `https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639`)
- **Berkas Aktif**: [`../data/Sepsis Cases - Event Log.xes.gz`](../data/Sepsis%20Cases%20-%20Event%20Log.xes.gz) (`202.508` byte)
- **Jumlah Unique Case / Trace**: **1.050** case (seluruh log dievaluasi tanpa *subsetting*)
- **Jumlah Total Event**: **15.214** event
- **Jumlah Aktivitas Unik (`concept:name`)**: **16** aktivitas (`ER Registration`, `ER Triage`, `ER Sepsis Triage`, `CRP`, `LacticAcid`, `Leucocytes`, `IV Liquid`, `IV Antibiotics`, `Admission NC`, `Admission IC`, `Release A`, `Release B`, `Release C`, `Release D`, `Release E`, `Return ER`)
- **Atribut Kunci**: `case:concept:name`, `concept:name`, `time:timestamp`, `lifecycle:transition` (`complete`), `org:group` (tidak memiliki `org:resource`), serta 32 atribut tambahan termasuk atribut klinis (`Diagnose`, `Age`, `CRP`, `Leucocytes`, `LacticAcid`, `InfectionSuspected`, `SIRSCriteria2OrMore`, dll.).
- **Statistik Durasi Case**: Rata-rata **28,4691 hari**, Median **5,3434 hari**, Minimum **0,0014 hari**, Maksimum **422,3239 hari**, Simpangan baku **60,54 hari**.
- **Proporsi Fast vs Slow (Batas 45 Hari)**: Fast (< 45 hari) **878 case (83,62%)**, Slow ($\ge$ 45 hari) **172 case (16,38%)**.

### 1.2 Versi Lingkungan Eksekusi
- **Python**: `3.11.9` (Windows 64-bit)
- **PM4Py**: `2.7.23.14`
- **Pandas**: `3.1.1`
- **PySide6**: `6.12.0` (dengan `QtSvg` untuk ekspor vektor SVG dan `QImage` untuk ekspor PNG)
- **NetworkX**: `3.6.1` (tata letak graf berlapis *Left-to-Right* Petri net)
- **r4pm / rustxes**: `0.7.1` / `0.2.11` (akselerator pembacaan XES)
- **Pytest**: `9.2.0`
- **Catatan Renderer**: Graphviz (`dot`) tidak terpasang pada `PATH` sistem, sehingga visualisasi Petri net (F10) menggunakan renderer graf interaktif PySide6 bawaan ([`../src/petri_view.py`](../src/petri_view.py)) yang bebas dependensi eksternal.

---

## 2. Pemetaan Fitur Tahap 2 (F08–F12) & Ekstensi Eksplorasi

| Kode Fitur | Ketentuan / Kapabilitas | Implementasi Modul & Fungsi | Antarmuka GUI |
| :--- | :--- | :--- | :--- |
| **F08** | Impor XES dari GUI, ringkasan log, atribut kunci, pesan kesalahan | [`../src/core.py`](../src/core.py) $\rightarrow$ `load_and_validate_xes()`, `EventLogContext` | Tab **`Data`** (`BadgeStatus`, 5 `KartuAngka`, 6 `ChipStatus`, daftar atribut tambahan terdeteksi) |
| **F09** | **Alpha Miner**, **Inductive Miner**, dan **Heuristics Miner** lewat GUI pada log & preprocessing identik (beserta dukungan subset/filter aktif) | [`../src/discovery.py`](../src/discovery.py) $\rightarrow$ `prepare_discovery_dataframe()`, `run_process_discovery()` | Tab **`Discovery`** (pemilih algoritma, `Noise threshold` / `Dependency threshold`, `Cakupan`, `DiscoveryWorker`) |
| **F10** | Visualisasi Petri net (place, visible & silent `τ` transition, arc, marking), zoom/fit, statistik terpisah, ekspor PNG/SVG | [`../src/petri_view.py`](../src/petri_view.py) $\rightarrow$ `compute_petri_net_layout()`, `PetriNetGraphicsView` | Tab **`Discovery`** (kanvas atas + toolbar `Zoom -`, `Zoom +`, `Fit`, `100%`, `Ekspor PNG`, `Ekspor SVG`, 4 badge stat) |
| **F11** | Pemeriksaan soundness dengan PM4Py (`Sound`, `Not Sound`, atau `N/A` + diagnostik) | [`../src/discovery.py`](../src/discovery.py) $\rightarrow$ `parse_soundness_result()`, `_run_check_soundness_safe()` | Tab **`Discovery`** (kartu `Correctness (Soundness)` + panel `QTextBrowser` diagnostik) |
| **F12** | Fitness, precision, generalization, simplicity dengan fungsi default PM4Py | [`../src/discovery.py`](../src/discovery.py) $\rightarrow$ `evaluate_discovered_model()`, `build_metric_interpretation()` | Tab **`Discovery`** (4 kartu metrik, interpretasi dinamis, `Ekspor Metrik CSV`) |
| **Ekstensi** | Peta DFG Waterfall & Animasi + Filter Event Level (`Activity` & `Lifecycle` yang dapat ditumpuk sebelum discovery) | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `compute_dfg_data()`, `evaluate_custom_filter()`, `build_filtered_event_context()` | Tab **`Map`**, tab **`Statistics`** (`Filter & Kueri` $\rightarrow$ `Terapkan ke Log Aktif`), & banner filter aktif |

---

## 3. Konfigurasi Eksperimen dan Hasil Pengukuran pada Sepsis Log

Ketiga algoritma dijalankan pada **seluruh Sepsis Cases Event Log (`1.050` case, `15.214` event, `16` aktivitas)** menggunakan DataFrame dan urutan event yang identik (`prepare_discovery_dataframe()`):
- **Alpha Miner**: Pengaturan default (`pm4py.discover_petri_net_alpha(df)`).
- **Inductive Miner**: Pengaturan baseline (`pm4py.discover_petri_net_inductive(df, noise_threshold=0.0)`).
- **Heuristics Miner**: Pengaturan baseline (`pm4py.discover_petri_net_heuristics(df, dependency_threshold=0.5)`).
- **Pengukuran Waktu Discovery**: Diukur menggunakan `time.perf_counter()` hanya pada panggilan fungsi discovery PM4Py (tidak termasuk waktu impor XES dan rendering graf).

### 3.1 Tabel Hasil Lengkap Eksperimen (PM4Py `2.7.23.14`)

| Aspek / Metrik | Alpha Miner (Default) | Inductive Miner (`noise_threshold = 0.0`) | Heuristics Miner (`dependency_threshold = 0.5`) |
| :--- | :---: | :---: | :---: |
| **Cakupan Data** | Seluruh log (`1.050` case / `15.214` event) | Seluruh log (`1.050` case / `15.214` event) | Seluruh log (`1.050` case / `15.214` event) |
| **Waktu Discovery (murni)** | **0,0376 detik** | **0,5567 detik** | **0,0996 detik** |
| **Waktu Evaluasi (Soundness + 4 Metrik)** | 4,7062 detik | 52,5230 detik | 16,2341 detik |
| **Places** | `6` | `39` | `33` |
| **Transitions (Total)** | `16` (`16` visible, `0` silent `τ`) | `50` (`16` visible, `34` silent `τ`) | `74` (`16` visible, `58` silent `τ`) |
| **Arcs** | `34` | `116` | `177` |
| **Initial Marking (IM)** | `start: 1` | `source: 1` | `source0: 1` |
| **Final Marking (FM)** | `end: 1` | `sink: 1` | `sink0: 1` |
| **Correctness · Soundness** | **Not Sound** | **Sound** | **Not Sound** |
| **Diagnostik Soundness** | `Input is ok.` \| `Petri Net is a not a worflow net.` (terdapat transisi terisolasi `Admission IC` dan transisi tanpa jalur dari `start`) | `pm4py.check_soundness` (Woflan) timeout setelah 15 detik akibat konkurensi & `34` silent transitions; diverifikasi resmi via `pm4py.analysis.check_is_sound` (`convert_to_powl` berhasil $\rightarrow$ WF-net **Sound**) | `Input is ok.` \| `Petri Net is a workflow net.` \| `33` place tidak tercakup *S-component* (`intplace_*`, `pre_*`, `splace_in_*`, `source0`, `sink0`) |
| **Fitness (`log_fitness`, TBR)** | **0,2659** (`0.265890`) | **1,0000** (`1.0`) | **0,8972** (`0.897213`) |
| **Precision (TBR)** | **0,4426** (`0.442642`) | **0,2576** (`0.257621`) | **0,7033** (`0.703311`) |
| **Generalization (TBR)** | **0,9132** (`0.913179`) | **0,9025** (`0.902453`) | **0,8414** (`0.841389`) |
| **Simplicity (`arc_degree`)** | **0,4783** (`0.478261`) | **0,6224** (`0.622378`) | **0,4332** (`0.433198`) |

Artefak hasil ekspor tersimpan lengkap di [`../outputs/sepsis/`](../outputs/sepsis/):
- **Alpha Miner**: [`alpha_petri_net.png`](../outputs/sepsis/alpha_petri_net.png), [`alpha_petri_net.svg`](../outputs/sepsis/alpha_petri_net.svg), [`alpha_metrics.csv`](../outputs/sepsis/alpha_metrics.csv)
- **Inductive Miner**: [`inductive_petri_net.png`](../outputs/sepsis/inductive_petri_net.png), [`inductive_petri_net.svg`](../outputs/sepsis/inductive_petri_net.svg), [`inductive_metrics.csv`](../outputs/sepsis/inductive_metrics.csv)
- **Heuristics Miner**: [`heuristics_petri_net.png`](../outputs/sepsis/heuristics_petri_net.png), [`heuristics_petri_net.svg`](../outputs/sepsis/heuristics_petri_net.svg), [`heuristics_metrics.csv`](../outputs/sepsis/heuristics_metrics.csv)

---

## 4. Interpretasi Hasil Soundness dan Empat Dimensi Kualitas Model

### 4.1 Alpha Miner (Default)
1. **Correctness (`Not Sound`)**:
   - Alpha Miner klasik hanya melihat relasi *direct succession* lokal tanpa jaminan struktur *Workflow Net* (WF-net). Pada Sepsis Log yang memiliki banyak variasi jalur, pengulangan, dan aktivitas klinis paralel, `Admission IC` menjadi terputus (*isolated*) dan sejumlah aktivitas (`LacticAcid`, `Admission NC`, `Release C`, `Release D`, `Release E`) tidak memiliki jalur berarah yang valid dari `start`, sehingga `pm4py.check_soundness` menyimpulkan `"Petri Net is a not a worflow net."`.
2. **Fitness (`0,2659`)**:
   - Sangat rendah: model gagal mereplay sebagian besar trace Sepsis tanpa menyisipkan banyak *missing tokens* dan meninggalkan *remaining tokens* karena struktur net terputus dan tidak menangani *loops* maupun *skip* secara utuh.
3. **Precision (`0,4426`)**:
   - Sedang-rendah; tampak lebih tinggi dibanding Inductive Miner (`0,4426` vs `0,2576`) semata-mata karena graf Alpha sangat sempit/terfragmentasi sehingga ruang perilaku yang diizinkannya sempit (dengan mengorbankan fitness menjadi `0,2659`).
4. **Generalization (`0,9132`)**:
   - Tinggi karena model hanya memuat 16 transisi aktivitas yang seluruhnya sering dilewati di 1.050 kasus Sepsis.
5. **Simplicity (`0,4783`)**:
   - Relatif rendah menurut metrik `arc_degree` PM4Py karena rata-rata derajat koneksi per node cukup padat (`6` place dan `16` transisi menampung `34` arc).

### 4.2 Inductive Miner (`noise_threshold = 0.0`)
1. **Correctness (`Sound`)**:
   - Inductive Miner membangun *process tree* secara rekursif sebelum menerjemahkannya ke Petri net dengan jaminan matematis bahwa model yang dihasilkan adalah **Sound WF-net** (memiliki `source` tunggal, `sink` tunggal, bebas *deadlock* dan *livelock*, dan setiap jalur dapat mencapai `sink`).
   - *Catatan Teknis PM4Py*: Pada Petri net Sepsis hasil Inductive Miner (`39` places, `50` transitions termasuk `34` silent `τ`, `116` arcs), Woflan (`pm4py.check_soundness`) mengalami ledakan ruang state saat membentuk *coverability graph*. Aplikasi menangani ini dengan batas waktu terisolasi pada subprocess lalu memverifikasi konversi POWL via `pm4py.analysis.check_is_sound` sehingga status **`Sound`** terverifikasi tanpa membekukan UI.
2. **Fitness (`1,0000`)**:
   - Sempurna (`1,0000`, 100% perilaku trace tercakup): dengan `noise_threshold = 0,0`, Inductive Miner mempertahankan seluruh perilaku yang muncul di Sepsis Log (termasuk variasi langka) melalui struktur *loop*, *parallelism*, dan *skip* (`τ`).
3. **Precision (`0,2576`)**:
   - Rendah (*underfitting*): untuk menampung seluruh variasi trace Sepsis yang sangat fleksibel pada `noise_threshold = 0,0`, model membentuk blok paralel dan perulangan (*flower-like behavior* pada pemeriksaan lab seperti `CRP`, `Leucocytes`, `LacticAcid`, serta aktivitas `ER`), sehingga model mengizinkan banyak urutan aktivitas yang tidak pernah muncul di log nyata.
4. **Generalization (`0,9025`)**:
   - Sangat tinggi karena komponen model terdukung frekuensi kunjungan memadai dari 1.050 trace.
5. **Simplicity (`0,6224`)**:
   - Tertinggi di antara ketiga algoritma (`0,6224`) karena dekomposisi blok menghasilkan rata-rata derajat arc per node yang lebih rendah dan terstruktur (`116` arc pada `89` node).

### 4.3 Heuristics Miner (`dependency_threshold = 0.50`)
1. **Correctness (`Not Sound`, WF-net valid namun gagal *S-component*)**:
   - Berbeda dengan Alpha Miner yang gagal menjadi WF-net, `pm4py.check_soundness` menyatakan hasil Heuristics Miner **merupakan Workflow Net** (`Petri Net is a workflow net.` dengan `source0` dan `sink0`), tetapi tetap **`Not Sound`** karena **33 place tidak tercakup oleh *S-component*** (`intplace_*`, `pre_*`, `splace_in_*`). Hal ini terjadi karena Heuristics Miner mengonversi *dependency graph* berbasis ambang batas frekuensi (`dependency_threshold = 0,50`) dan *split/join bindings* menjadi Petri net dengan **58 silent transition (`τ`)** tanpa jaminan *free-choice* / *soundness* struktural seperti pada *process tree* Inductive Miner.
2. **Fitness (`0,8972`)**:
   - Tinggi (`0,8972`): jauh melampaui Alpha Miner (`0,2659`) dan mendekati Inductive Miner (`1,0000`), karena Heuristics Miner mempertahankan jalur utama dan cabang berfrekuensi signifikan sekaligus menyaring relasi kebisingan yang lemah.
3. **Precision (`0,7033`)**:
   - **Tertinggi di antara ketiga algoritma** (`0,7033` vs `0,4426` Alpha dan `0,2576` Inductive): pembatasan ketergantungan (`dependency_threshold = 0,50`) dan pengikatan input/output spesifik menghindari perilaku *flower* yang terlalu permisif, sehingga model paling tepat menggambarkan alur klinis Sepsis tanpa banyak perilaku liar di luar log.
4. **Generalization (`0,8414`)**:
   - Tinggi (`0,8414`), sedikit di bawah Alpha dan Inductive karena sejumlah *split/join* spesifik cabang lebih tersegmentasi, namun tetap terdukung kuat oleh 1.050 kasus.
5. **Simplicity (`0,4332`)**:
   - Paling rendah (`0,4332`): terjemahan dari *Heuristics Net* ke Petri net menghasilkan **58 silent transitions (`τ`)** dan **177 arcs** pada **33 places** (`107` node total), sehingga kepadatan koneksi per node menjadi yang tertinggi.

### 4.4 Perbandingan Ringkas Trade-off & Integrasi Filtering
Pada dataset klinis yang fleksibel seperti **Sepsis Cases**:
- **Alpha Miner** sangat cepat (`0,0376 dtk`), tetapi tidak cocok untuk log nyata yang berisik dan paralel (**`Not Sound`**, Fitness hanya `0,2659`).
- **Inductive Miner (`noise_threshold = 0.0`)** unggul dalam jaminan matematis **Correctness (`Sound`)**, **Fitness (`1,0000`)**, dan **Simplicity (`0,6224`)**, namun mengorbankan **Precision (`0,2576`)** karena *underfitting*.
- **Heuristics Miner (`dependency_threshold = 0.50`)** menawarkan kompromi **Fitness tinggi (`0,8972`) + Precision tertinggi (`0,7033`)** karena mampu mengabaikan *noise* berfrekuensi sangat rendah, meskipun strukturnya lebih padat (**Simplicity `0,4332`** dengan `58` silent `τ`) dan tidak memiliki jaminan **`Sound`**.
- **Peran Filtering Sebelum Discovery**: Melalui tab **`Statistics` $\rightarrow$ `Filter & Kueri`**, pengguna juga dapat menyaring log pada level aktivitas (`Activity Filter`), status (`Lifecycle Filter`), atau varian (`Top Varian`) lalu menekan **`Terapkan ke Log Aktif`** sebelum menjalankan `Discovery` guna meningkatkan kesederhanaan dan presisi model pada fokus proses tertentu.

---

## 5. Dokumentasi Tangkapan Layar & Visualisasi Petri Net

Seluruh tangkapan layar antarmuka terbaru pada dataset Sepsis Cases tersimpan di [`../screenshots/sepsis/`](../screenshots/sepsis/):

| No | Halaman / Eksperimen | Berkas Tangkapan Layar |
| :-: | :--- | :--- |
| 1 | Tab **`Data`** — Validasi XES (`org:group` aktif, peringatan `org:resource`), 32 atribut klinis, dan durasi Sepsis | [`01_tab_data_sepsis.png`](../screenshots/sepsis/01_tab_data_sepsis.png) |
| 2 | Tab **`Map`** — Peta DFG Waterfall interaktif pada 1.050 kasus & 16 aktivitas Sepsis | [`02_tab_map_dfg_sepsis.png`](../screenshots/sepsis/02_tab_map_dfg_sepsis.png) |
| 3 | Tab **`Discovery`** — **Alpha Miner (Default)**: `Not Sound`, Fitness `0,2659`, Precision `0,4426` | [`03_tab_discovery_alpha_sepsis.png`](../screenshots/sepsis/03_tab_discovery_alpha_sepsis.png) |
| 4 | Tab **`Discovery`** — **Inductive Miner (`0.00`)**: `Sound`, Fitness `1,0000`, Precision `0,2576` | [`04_tab_discovery_inductive_sepsis.png`](../screenshots/sepsis/04_tab_discovery_inductive_sepsis.png) |
| 5 | Tab **`Discovery`** — **Heuristics Miner (`0.50`)**: `Not Sound` (WF-net), Fitness `0,8972`, Precision `0,7033` | [`05_tab_discovery_heuristics_sepsis.png`](../screenshots/sepsis/05_tab_discovery_heuristics_sepsis.png) |

---

## 6. Panduan Urutan Demonstrasi Video

1. **Perbaikan Tahap 1 & Regresi**: Jalankan aplikasi (`python main.py`), tunjukkan antarmuka 5-tab *general-purpose*, perlihatkan ringkas [`CATATAN_PROYEK.md`](CATATAN_PROYEK.md) dan muat BPIC17 (`data/BPI Challenge 2017.xes.gz`) secara singkat untuk membuktikan tab `Data`, `Map`, `Statistics`, `Cases`, dan modal `Ekspor` berfungsi penuh serta dapat menyaring log dengan `Activity Filter` & `Lifecycle Filter`.
2. **Impor Sepsis Log**: Dari dropdown **Ganti data ▾** $\rightarrow$ **Impor Berkas XES...**, muat `data/Sepsis Cases - Event Log.xes.gz` (atau jalankan `python main.py --sepsis`), lalu tunjukkan tab `Data`: status `✓ Valid`, `1.050` case, `15.214` event, `16` aktivitas, *chip* atribut (`org:group` aktif, peringatan `org:resource`), serta 32 atribut tambahan klinis (`Diagnose`, `Age`, `CRP`, dll.).
3. **Alpha Miner**: Buka tab **`Discovery`**, pilih **`Alpha Miner (Default)`** + **`Seluruh log`**, klik **`Discovery dan Evaluasi`**. Tunjukkan Petri net pada kanvas (`6` place, `16` visible / `0` silent `τ`, `34` arc, `IM: start: 1`, `FM: end: 1`), status **`Not Sound`** beserta diagnostiknya (`Petri Net is a not a worflow net.`), dan keempat metrik (`Fitness 0,2659`, `Precision 0,4426`, `Generalization 0,9132`, `Simplicity 0,4783`).
4. **Inductive Miner**: Ganti algoritma ke **`Inductive Miner`** (`Noise threshold = 0,00`), klik **`Discovery dan Evaluasi`**. Tunjukkan Petri net terstruktur dengan `34` transisi silent `τ`, status **`Sound`**, dan keempat metrik (`Fitness 1,0000`, `Precision 0,2576`, `Generalization 0,9025`, `Simplicity 0,6224`).
5. **Heuristics Miner & Perbandingan Trade-off**: Ganti algoritma ke **`Heuristics Miner`** (`Dependency threshold = 0,50`), klik **`Discovery dan Evaluasi`**. Tunjukkan model (`33` place, `16` visible / `58` silent `τ`, `177` arc), status **`Not Sound`** (WF-net namun 33 place tidak tercakup *S-component*), serta **Fitness `0,8972` & Precision `0,7033`**, lalu jelaskan makna **Soundness**, **Fitness**, **Precision**, **Generalization**, dan **Simplicity** sesuai Bagian 4 laporan ini.
