# Laporan Proyek Tahap 1 — Aplikasi Desktop untuk Analisis Event Log BPIC17
**Menjawab Latihan Bab 11 FBPM Menggunakan Python, PM4Py, dan PySide6**

---

## 1. Informasi Dataset dan Lingkungan Reproduktibilitas

### 1.1 Sumber dan Versi Dataset
- **Nama Dataset**: BPI Challenge 2017 ([`../data/BPI Challenge 2017.xes.gz`](../data/BPI%20Challenge%202017.xes.gz), metadata resmi [`../data/DATA.xml`](../data/DATA.xml))
- **DOI Resmi (4TU.ResearchData)**: `doi:10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b`
- **Institusi & Pembuat**: Eindhoven University of Technology (B.F. van Dongen, 2 Februari 2017)
- **Ukuran Berkas Terkompresi**: 28,28 MB (`29.658.747` byte)
- **Jumlah Unique Case / Trace**: **31.509** aplikasi pinjaman (`Application_...`)
- **Jumlah Total Event**: **1.202.267** kejadian (rata-rata 38,16 event/trace, minimum 10, maksimum 180)
- **Rentang Waktu Log**: `2016-01-01 09:51:15.304+00:00` s/d `2017-02-01 14:11:03.499+00:00` (`2016-01-01T10:51:15.304+01:00` s/d `2017-02-01T15:11:03.499+01:00` CET)

### 1.2 Versi Lingkungan Eksekusi (Bagian 7.1)
- **Python**: `3.11.9` (64-bit Windows)
- **PM4Py**: `2.7.23.14`
- **Pandas**: `3.1.1`
- **PySide6 (Qt Desktop GUI)**: `6.12.0`
- **r4pm / rustxes (Akselerator Parser XES PM4Py)**: `0.7.1` / `0.2.11` (mempercepat pembacaan 1,2 juta event dari ~87 detik menjadi ~7,8–11 detik)
- **Pytest**: `9.2.0`

---

## 2. Pemetaan Soal $\rightarrow$ Fitur & Fungsi Aplikasi

| Kode Fitur / Soal | Deskripsi Kebutuhan | Modul & Fungsi Python | Tab / Panel Antarmuka GUI |
| :--- | :--- | :--- | :--- |
| **F01** | Impor file `.xes` / `.xes.gz` dengan PM4Py dan validasi atribut wajib (`case:concept:name`, `concept:name`, `time:timestamp`, `lifecycle:transition`, `org:resource`) | [`../src/core.py`](../src/core.py) $\rightarrow$ `load_and_validate_xes()`, `EventLogContext` | Tab **`Data`** (`BadgeStatus`, 6 `ChipStatus`, & banner peringatan) |
| **F02** | Overview event log, frekuensi aktivitas, distribusi *lifecycle*, durasi tiap case, serta perbandingan *Fast (< 45 hari)* vs *Slow ($\ge$ 45 hari)* | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `analyze_overview()` | Tab **`Data`** (5 `KartuAngka`, bar aktivitas/lifecycle, histogram 45 hari, dialog durasi) & **`Statistics` $\rightarrow$ `Ringkasan` / `Aktivitas`** |
| **F03 (11.7 A–E)** | Jumlah keseluruhan case (A), rata-rata cycle time (B), *successful cases* `Contains('O_Accepted')` (C), *unsuccessful cases* `Contains('O_Refused')` (D), dan *canceled cases* `EndsWith('O_Cancelled')` (E) | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `analyze_exercise_11_7()`, `evaluate_custom_filter()` | Tab **`Statistics` $\rightarrow$ `Filter & Kueri`**, tab **`Cases`**, & ekspor CSV ringkasan/per soal |
| **F04 (11.15)** | Jumlah & daftar case di mana `W_Assess potential fraud` selesai (`lifecycle:transition == 'complete'`) minimal 2 kali | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `analyze_exercise_11_15()` | Tab **`Statistics` $\rightarrow$ `Filter & Kueri`** (`Repeated Activity`), tab **`Cases`** (`Fraud >= 2x complete (11.15)`), & modal **`Ekspor`** |
| **F05 (11.18)** | Jumlah & daftar case di mana `W_Assess potential fraud` selesai (`complete`) minimal 2 kali oleh `org:resource` yang sama dan valid | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `analyze_exercise_11_18()`, `is_valid_resource()` | Tab **`Statistics` $\rightarrow$ `Filter & Kueri`** (`Same Resource`), tab **`Cases`** (`Resource sama (11.18)`), & modal **`Ekspor`** |
| **F06 (11.22)** | Analisis urutan event (*eventually follows*): case dengan `O_Cancelled` pada posisi $i$ diikuti `O_Accepted` pada posisi $j$ ($i < j$) beserta persentasenya | [`../src/analyzer.py`](../src/analyzer.py) $\rightarrow$ `analyze_exercise_11_22()` | Tab **`Statistics` $\rightarrow$ `Filter & Kueri`** (`Eventually Follows`), tab **`Cases`** (`O_Cancelled -> O_Accepted (11.22)`), & modal **`Ekspor`** |
| **F07** | Case Explorer (pencarian ID dengan *debounce* `180 ms`, filter grup & varian, trace lengkap `Graph` / `Table`), re-run/reset filter, serta ekspor CSV & HTML | [`../src/gui.py`](../src/gui.py) & [`../src/exporter.py`](../src/exporter.py) $\rightarrow$ `export_all_to_directory()`, `get_export_target_dataframe()`, `generate_html_report()` | Tab **`Cases`** (3 panel: `Variants`, daftar case, inspektor `Graph`/`Table`) & modal **`Ekspor`** |

---

## 3. Definisi Operasional Filter & Aturan Analisis (Bagian 4 & 7)

1. **Urutan Event dalam Trace (`_trace_pos`)**:
   - Setiap event di dalam satu case mempertahankan nomor urut kemunculan aktualnya di dalam elemen `<trace>` XES (`_trace_pos = 1, 2, ..., N`).
   - Pada BPIC17, seluruh trace sudah terurut secara monotonik non-turun terhadap `time:timestamp` (`first_timestamp == min_timestamp` dan `last_timestamp == max_timestamp` pada 100% dari 31.509 case). Apabila terdapat dua event dalam satu case yang memiliki *timestamp* identik hingga milidetik yang sama, `_trace_pos` menjamin urutan kejadian tetap deterministik sesuai representasi XES asli.
2. **Perhitungan Cycle Time Case**:
   - Dihitung pada level trace utuh sebelum pemfilteran event apa pun:
     $$\text{Cycle Time}(\text{case}) = \frac{t_{\text{last}} - t_{\text{first}}}{86.400 \text{ detik/hari}}$$
   - Aplikasi tidak pernah menghapus event dari trace sebelum menghitung durasi case pada metrik Bab 11, sehingga pemilihan subset case pada 11.7 C, D, dan E tetap menggunakan durasi penuh dari awal hingga akhir trace masing-masing case.
3. **Perbedaan Aturan `Contains` vs `Endpoint` (Exercise 11.7 C, D, E)**:
   - **Contains (`11.7 C` & `11.7 D`)**: Suatu case dipilih tepat satu kali apabila memuat $\ge 1$ event dengan `concept:name == 'O_Accepted'` (11.7 C) atau `concept:name == 'O_Refused'` (11.7 D). Kedua kelompok ini tidak dipaksa saling eksklusif oleh kode filter.
   - **Endpoint (`11.7 E`)**: Suatu case dipilih hanya apabila **event paling akhir** (`_trace_pos == N`) pada urutan trace adalah `O_Cancelled`.
4. **Identifikasi `Complete Occurrence` & Penanganan Nama Aktivitas (Exercise 11.15)**:
   - Di dalam dokumen soal tertulis `W_Assess Potential Fraud` (dengan huruf kapital `P` dan `F`), sedangkan di dalam atribut `concept:name` file XES BPIC17 tertulis `W_Assess potential fraud` (huruf kecil `p` dan `f`). Aplikasi mencocokkan nama aktivitas secara *case-insensitive* (`str.strip().str.lower() == 'w_assess potential fraud'`) sehingga akurat terhadap kedua penulisan.
   - File XES BPIC17 memiliki 7 nilai `lifecycle:transition`: `complete` (475.306), `suspend` (215.402), `schedule` (149.104), `start` (128.227), `resume` (127.160), `ate_abort` (85.224), dan `withdraw` (21.844).
   - Untuk `W_Assess potential fraud` (total 3.282 event), hanya kejadian dengan `lifecycle:transition == 'complete'` (282 event pada 268 case) yang dihitung sebagai *complete occurrence*.
5. **Aturan `Same Resource` & Penanganan Resource Kosong (Exercise 11.18)**:
   - Sebelum mengelompokkan berdasarkan `(case:concept:name, org:resource)`, aplikasi menyaring keluar nilai `org:resource` yang kosong (`""`), `NaN`/`None`, atau *placeholder* (`UNKNOWN`, `null`, `-`) melalui fungsi `is_valid_resource()`.
   - Suatu case lolos 11.18 hanya jika terdapat minimal satu `org:resource` valid $r$ yang menyelesaikan (`complete`) aktivitas `W_Assess potential fraud` sebanyak $\ge 2$ kali di dalam case tersebut.
6. **Aturan `Eventually Follows` & Level Trace vs Level OfferID (Exercise 11.22)**:
   - Suatu case lolos 11.22 apabila terdapat pasangan indeks event $i < j$ di dalam trace tersebut sehingga event ke-$i$ adalah `O_Cancelled` dan event ke-$j$ adalah `O_Accepted` (ekuivalen dengan $\min(\text{pos}(\text{O\_Cancelled})) < \max(\text{pos}(\text{O\_Accepted}))$).
   - Kedua event tidak dibatasi harus bersebelahan. Persentase dihitung terhadap seluruh case pada log aktif (`31.509` case).

---

## 4. Hasil Analisis Lengkap pada Dataset BPIC17 & Perbandingan dengan Materi

### 4.1 Tabel Ringkasan Kedelapan Butir Jawaban Wajib (BPIC17)

Seluruh angka di bawah ini diverifikasi langsung dari hasil keluaran [`../outputs/bpic17/01_ringkasan_jawaban_latihan.csv`](../outputs/bpic17/01_ringkasan_jawaban_latihan.csv):

| Kode Soal | Pertanyaan Wajib | Aturan / Filter | Jumlah Case Terpilih | Denominator | Persentase Case | Rata-rata Cycle Time (Hari) | Rata-rata Cycle Time (Jam) | Median Cycle Time (Hari) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **11.7 A** | Berapa jumlah keseluruhan case? | Unique `case:concept:name` pada log aktif | **31.509** | 31.509 | **100,00%** | 21,90 hari (`21,8996`) | 525,59 jam | 19,09 hari (`19,0877`) |
| **11.7 B** | Berapa rata-rata cycle time seluruh case? | Selisih timestamp event terakhir $-$ event pertama tiap trace | **31.509** | 31.509 | **100,00%** | **21,90 hari** (`21,8996`) | **525,59 jam** | 19,09 hari (`19,0877`) |
| **11.7 C** | Berapa *successful cases* dan rata-rata cycle time-nya? | `Contains('O_Accepted')` ($\ge 1$ event `O_Accepted` dalam trace) | **17.228** | 31.509 | **54,68%** (`54,6764%`) | **18,13 hari** (`18,1343`) | 435,22 jam | 14,82 hari (`14,8227`) |
| **11.7 D** | Berapa *unsuccessful cases* dan rata-rata cycle time-nya? | `Contains('O_Refused')` ($\ge 1$ event `O_Refused` dalam trace) | **3.720** | 31.509 | **11,81%** (`11,8062%`) | **16,88 hari** (`16,8775`) | 405,06 jam | 14,12 hari (`14,1231`) |
| **11.7 E** | Berapa *canceled cases* dan rata-rata cycle time-nya? | `Endpoint == 'O_Cancelled'` (Event **TERAKHIR** trace adalah `O_Cancelled`) | **4.436** | 31.509 | **14,08%** (`14,0785%`) | **23,51 hari** (`23,5104`) | 564,25 jam | 19,98 hari (`19,9765`) |
| **11.15** | Berapa case dengan `W_Assess Potential Fraud` selesai minimal $2\times$? | `concept:name == 'W_Assess potential fraud'` DAN `lifecycle:transition == 'complete'` $\ge 2\times$ | **13** | 31.509 | **0,0413%** | 28,16 hari (`28,1619`) | 675,89 jam | 19,51 hari (`19,5072`) |
| **11.18** | Berapa case dengan aktivitas tersebut selesai minimal $2\times$ oleh resource yang sama? | Lanjutan 11.15 + dilakukan oleh `org:resource` valid yang identik $\ge 2\times$ dalam satu case | **3** | 31.509 | **0,0095%** | 36,94 hari (`36,9402`) | 886,56 jam | 49,30 hari (`49,3007`) |
| **11.22** | Adakah `O_Cancelled` yang kemudian diikuti `O_Accepted`? Berapa persentase case-nya? | `EventuallyFollows('O_Cancelled', 'O_Accepted')` ($\exists i < j$ dalam trace) | **Ya, ada 902 case** | 31.509 | **2,86%** (`2,8627%`) | 21,40 hari (`21,4004`) | 513,61 jam | 17,40 hari (`17,4015`) |

> **Catatan Pengayaan (Bagian 12 — Example 11.10 Fast vs Slow Cases)**:
> - **Fast Cases (< 45 hari)**: **30.198 case** (**95,84%** / `95,8393%`), rata-rata cycle time = **20,36 hari** (`20,3642` hari).
> - **Slow Cases ($\ge$ 45 hari)**: **1.311 case** (**4,16%** / `4,1607%`), rata-rata cycle time = **57,27 hari** (`57,2669` hari).

### 4.2 Analisis Perbandingan dengan Materi Latihan & Penjelasan Selisih Interpretasi Filter (Kriteria Penerimaan #5)

1. **Perbandingan Exercise 11.7 E (`Endpoint == O_Cancelled` vs `Contains O_Cancelled`)**:
   - Sesuai definisi operasional Bagian 3 & 4, `11.7 E` menggunakan filter **Endpoint** (event paling akhir pada trace adalah `O_Cancelled`), yang menghasilkan **4.436 case (14,08%)** dengan rata-rata cycle time **23,51 hari**.
   - Apabila seseorang menggunakan filter `Contains('O_Cancelled')` (memuat `O_Cancelled` di posisi mana pun), jumlahnya adalah **15.682 case (49,77%)** (terverifikasi pada tabel tab `Statistics` $\rightarrow$ `Aktivitas`).
   - **Mengapa terdapat selisih 11.246 case?** Pada BPIC17, ketika sebuah penawaran dibatalkan (`O_Cancelled`), workflow aplikasi sering kali belum langsung berhenti pada event tersebut, melainkan masih mencatat event penutupan/telepon seperti `W_Call after offers`, `W_Call incomplete files`, atau `W_Validate application`. Selain itu, ada case yang membatalkan penawaran pertama lalu menerbitkan penawaran kedua yang diterima (`O_Accepted`, seperti pada Exercise 11.22).
   - **Proporsi Kategori 11.7 C, D, dan E**: Pada BPIC17, irisan antara `Contains('O_Accepted')` (17.228 case) dan `Contains('O_Refused')` (3.720 case) adalah **0 case**. Namun aplikasi kami tetap menerapkan kedua filter `Contains` secara independen tanpa memaksakan eksklusivitas, sebagaimana dibuktikan pada pengujian unit Skenario 3.
2. **Perbandingan Exercise 11.15 (`Complete-Only` vs `Semua Lifecycle Transition`)**:
   - Apabila filter `lifecycle:transition == 'complete'` diterapkan sesuai definisi soal, terdapat tepat **13 case** (12 case dengan 2$\times$ `complete`, dan 1 case dengan 3$\times$ `complete`).
   - Apabila seseorang tidak memfilter `lifecycle:transition` (menghitung semua event `W_Assess potential fraud` termasuk `schedule`, `start`, `suspend`, `resume`, `ate_abort`, `withdraw`), maka akan muncul **303 case** (selisih **290 case**). Hal ini terjadi karena setiap satu pengerjaan pemeriksaan potensi fraud di BPIC17 menghasilkan banyak event transisi (`schedule` $\rightarrow$ `start` $\rightarrow$ `suspend` $\rightarrow$ `resume` $\rightarrow$ `complete`).
3. **Perbandingan Exercise 11.22 (Level Trace/Case vs Level `OfferID` — Bagian 7.3)**:
   - Pada level **Trace / Case**, terdapat **902 dari 31.509 case (2,8627%)** di mana suatu event `O_Cancelled` diikuti oleh event `O_Accepted` pada posisi lebih akhir. (Sebagai kontras, terdapat banyak case lain yang hanya memiliki urutan terbalik `O_Accepted` $\rightarrow$ `O_Cancelled` tanpa `O_Accepted` lagi sesudahnya).
   - Pada analisis tambahan level **`OfferID`** (Bagian 7.3), terdapat **0 case** di mana `O_Cancelled` dan `O_Accepted` terjadi pada `OfferID` yang sama persis. Ini membuktikan fakta bisnis penting pada BPIC17: satu objek penawaran (`OfferID`) yang sudah berstatus `O_Cancelled` tidak dapat diubah lagi menjadi `O_Accepted`; ke-902 case pada Exercise 11.22 terjadi karena **penawaran pertama (`OfferID` ke-1) dibatalkan (`O_Cancelled`), kemudian bank membuat penawaran baru (`OfferID` ke-2) dalam aplikasi/case yang sama yang selanjutnya disetujui (`O_Accepted`) oleh nasabah**.

---

## 5. Bukti Case (Case Evidence) dari Dataset BPIC17

### 5.1 Bukti Exercise 11.15 — Seluruh 13 Case dengan `W_Assess potential fraud` Complete $\ge 2\times$

Data berikut sesuai [`../outputs/bpic17/06_cases_11_15_repeated_complete_fraud.csv`](../outputs/bpic17/06_cases_11_15_repeated_complete_fraud.csv):

| No | Case ID | Jumlah `complete` | Total Event Semua Lifecycle (`Fraud`) | Resource yang Menyelesaikan (`complete`) | Jumlah Resource Unik | Waktu `complete` Pertama | Waktu `complete` Terakhir | Cycle Time Case (Hari) |
| :-: | :--- | :-: | :-: | :--- | :-: | :--- | :--- | :-: |
| 1 | `Application_612471425` | **2** | 19 | `User_99, User_144` | 2 | `2016-03-07 15:19:56.219+00:00` | `2016-03-09 08:37:17.801+00:00` | 19,5072 |
| 2 | `Application_900460993` | **2** | 22 | `User_144, User_138` | 2 | `2016-03-22 08:45:48.669+00:00` | `2016-03-22 09:32:01.256+00:00` | 10,9297 |
| 3 | `Application_534041276` | **2** | 8 | `User_75, User_138` | 2 | `2016-05-12 12:55:29.912+00:00` | `2016-05-13 07:07:52.977+00:00` | 30,7988 |
| 4 | `Application_412627378` | **2** | 9 | `User_83, User_144` | 2 | `2016-05-19 10:43:23.843+00:00` | `2016-05-19 12:42:00.234+00:00` | 15,9681 |
| 5 | `Application_1221917431` | **2** | 14 | `User_144, User_144` | **1** | `2016-07-05 11:36:11.613+00:00` | `2016-07-06 09:35:58.622+00:00` | 49,3007 |
| 6 | `Application_1021748617` | **2** | 10 | `User_99, User_138` | 2 | `2016-06-20 13:31:57.643+00:00` | `2016-06-21 08:54:00.134+00:00` | 13,9262 |
| 7 | `Application_473455481` | **2** | 21 | `User_143, User_143` | **1** | `2016-08-18 07:12:22.725+00:00` | `2016-08-25 11:03:54.059+00:00` | 49,6399 |
| 8 | `Application_1292983087` | **3** | 53 | `User_90, User_143, User_138` | 3 | `2016-08-11 08:05:51.911+00:00` | `2016-10-07 07:04:40.985+00:00` | 71,8106 |
| 9 | `Application_438711887` | **2** | 20 | `User_93, User_138` | 2 | `2016-10-18 15:45:28.901+00:00` | `2016-10-20 06:50:21.052+00:00` | 38,0093 |
| 10 | `Application_1405826636` | **2** | 12 | `User_143, User_143` | **1** | `2016-11-21 16:02:30.874+00:00` | `2016-11-22 08:17:07.392+00:00` | 11,8799 |
| 11 | `Application_287618269` | **2** | 20 | `User_83, User_138` | 2 | `2016-12-01 10:12:01.423+00:00` | `2016-12-12 14:29:46.122+00:00` | 25,9060 |
| 12 | `Application_1114361455` | **2** | 12 | `User_138, User_143` | 2 | `2016-12-02 09:15:56.833+00:00` | `2016-12-15 07:58:01.236+00:00` | 13,6500 |
| 13 | `Application_1568546217` | **2** | 16 | `User_75, User_138` | 2 | `2017-01-10 11:24:20.770+00:00` | `2017-01-12 09:43:29.735+00:00` | 14,7783 |

#### Contoh Pembuktian Filter `Complete-Only` (Bagian 7.2): Case `Application_1003257895`
Case `Application_1003257895` memiliki **14 event** `W_Assess potential fraud`, yaitu `schedule`, `start`, `suspend`, `resume`, `ate_abort`, dan hanya **1 event** `complete` (`2016-06-17 12:32:11.386` oleh `User_138`), sehingga aplikasi dengan benar **tidak meloloskannya** pada Exercise 11.15.

---

### 5.2 Bukti Exercise 11.18 — Seluruh 3 Case dengan `W_Assess potential fraud` Complete $\ge 2\times$ oleh Resource Sama

Dari 13 case yang lolos Exercise 11.15, tepat **3 case** memiliki $\ge 2$ penyelesaian (`complete`) oleh `org:resource` yang identik sesuai [`../outputs/bpic17/08_cases_11_18_same_resource_fraud.csv`](../outputs/bpic17/08_cases_11_18_same_resource_fraud.csv) dan [`../outputs/bpic17/09_evidence_events_11_18.csv`](../outputs/bpic17/09_evidence_events_11_18.csv):

| No | Case ID | Resource ID Identik | Jumlah `complete` oleh Resource Tersebut | Waktu `complete` Pertama | Waktu `complete` Kedua | Bukti `EventID` |
| :-: | :--- | :---: | :-: | :--- | :--- | :--- |
| 1 | `Application_1221917431` | **`User_144`** | **2** (`_trace_pos` 60 & 74) | `2016-07-05 11:36:11.613+00:00` | `2016-07-06 09:35:58.622+00:00` | `Workitem_454709354`, `Workitem_1308810967` |
| 2 | `Application_473455481` | **`User_143`** | **2** (`_trace_pos` 62 & 78) | `2016-08-18 07:12:22.725+00:00` | `2016-08-25 11:03:54.059+00:00` | `Workitem_587026412`, `Workitem_419868375` |
| 3 | `Application_1405826636` | **`User_143`** | **2** (`_trace_pos` 30 & 45) | `2016-11-21 16:02:30.874+00:00` | `2016-11-22 08:17:07.392+00:00` | `Workitem_379454948`, `Workitem_865385655` |

---

### 5.3 Bukti Exercise 11.22 — Contoh Case dengan `O_Cancelled` Diikuti `O_Accepted` (902 Case / 2,86%)

Lima contoh case pertama dari 902 case yang lolos Exercise 11.22 (daftar lengkap 902 case tersimpan di [`../outputs/bpic17/10_cases_11_22_cancelled_followed_by_accepted.csv`](../outputs/bpic17/10_cases_11_22_cancelled_followed_by_accepted.csv)):

| Case ID | Posisi Trace `O_Cancelled` ($i$) | Timestamp `O_Cancelled` | OfferID yang Dibatalkan | Posisi Trace `O_Accepted` ($j$) | Timestamp `O_Accepted` | OfferID yang Diterima | Jumlah Event Perantara ($j - i - 1$) | Selisih Waktu (Hari) |
| :--- | :-: | :--- | :--- | :-: | :--- | :--- | :-: | :-: |
| `Application_428409768` | **19** | `2016-01-02 11:26:06.088+00:00` | `Offer_1209840642` | **43** | `2016-01-14 07:00:14.440+00:00` | `Offer_997411923` | 23 event | 11,8154 |
| `Application_1059184025` | **9** | `2016-01-02 12:42:59.321+00:00` | `Offer_1215355195` | **39** | `2016-01-08 16:05:47.589+00:00` | `Offer_868206108` | 29 event | 6,1408 |
| `Application_1699757505` | **24** | `2016-01-04 09:38:43.055+00:00` | `Offer_1301660092` | **48** | `2016-01-12 10:55:29.363+00:00` | `Offer_818647679` | 23 event | 8,0533 |
| `Application_767475240` | **14** | `2016-01-02 14:51:15.041+00:00` | `Offer_106103074` | **67** | `2016-02-01 08:10:25.122+00:00` | `Offer_1069431412` | 52 event | 29,7216 |
| `Application_1845547664` | **17** | `2016-01-04 18:23:30.076+00:00` | `Offer_1576107007` | **44** | `2016-01-13 14:58:00.144+00:00` | `Offer_236427577` | 26 event | 8,8573 |

---

## 6. Pengujian Unit & Verifikasi Skenario Kasus Tepi (Bagian 8)

Pengujian unit dan integrasi diimplementasikan di 5 berkas uji: [`../tests/test_edge_cases.py`](../tests/test_edge_cases.py) (9 uji skenario tepi), [`../tests/test_f01_f02_data_processing.py`](../tests/test_f01_f02_data_processing.py) (10 uji validasi F01 & konsistensi F02), [`../tests/test_gui_and_perf.py`](../tests/test_gui_and_perf.py) (5 uji integrasi GUI, ekspor granular, dan trace teracak), [`../tests/test_discovery_and_metrics.py`](../tests/test_discovery_and_metrics.py) (7 uji Process Discovery, soundness, Petri net, & Sepsis), serta [`../tests/test_filtering.py`](../tests/test_filtering.py) (5 uji Activity & Lifecycle filtering) menggunakan log XES sintetis [`../data/synthetic_edge_cases.xes`](../data/synthetic_edge_cases.xes) ([`../src/synthetic.py`](../src/synthetic.py)). Seluruh **36 fungsi uji pytest LULUS 100% (`36 passed`)**:

| No | Skenario Uji Wajib (Bagian 8) | Case Sintetis Penguji | Hasil yang Semestinya | Hasil Aktual Pengujian (`pytest`) | Status |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 1 | Satu case memiliki `O_Accepted` dua kali | `CASE_01_DOUBLE_ACCEPTED` | 11.7 C menghitung case satu kali, bukan dua; durasi dihitung dari trace utuh (10,0 hari) | Dihitung tepat 1 kali pada 11.7 C dengan durasi 10,0 hari | **PASS** |
| 2 | Case memiliki `O_Cancelled` di tengah dan event lain sesudahnya | `CASE_02_CANCELLED_MIDDLE_THEN_OTHER` | 11.7 E tidak menganggapnya canceled hanya karena pernah muncul `O_Cancelled` | Tidak masuk hasil 11.7 E (`last_activity == 'W_Call after offers'`) | **PASS** |
| 3 | Case memiliki `O_Refused` dan `O_Accepted` | `CASE_03_BOTH_REFUSED_AND_ACCEPTED` | Case dapat lolos kedua filter contains (11.7 C & 11.7 D); tidak dipaksa eksklusif | Masuk di 11.7 C sekaligus 11.7 D (`overlap_c_and_d_count == 1`) | **PASS** |
| 4 | `W_Assess Potential Fraud` dijadwalkan dua kali tetapi `complete` hanya sekali | `CASE_04_FRAUD_SCHEDULED_TWICE_COMPLETE_ONCE` | 11.15 tidak meloloskan case tersebut | Tidak masuk hasil 11.15; terdeteksi sebagai case tereliminasi filter lifecycle | **PASS** |
| 5 | Dua `complete`, tetapi resource berbeda | `CASE_05_FRAUD_TWO_COMPLETE_DIFF_RESOURCE` | Lolos 11.15, tidak lolos 11.18 | Masuk hasil 11.15 (`User_A`, `User_B`), tidak masuk hasil 11.18 | **PASS** |
| 6 | Dua `complete` oleh resource sama (& penanganan resource kosong) | `CASE_06_FRAUD_TWO_COMPLETE_SAME_RESOURCE` & `CASE_07_..._EMPTY_RESOURCE` | `CASE_06` (`User_X` 2$\times$) lolos 11.15 & 11.18; `CASE_07` (`""` 2$\times$) lolos 11.15 tapi ditolak 11.18 | `CASE_06` lolos 11.15 & 11.18; `CASE_07` ditolak 11.18 karena resource kosong | **PASS** |
| 7 | `O_Cancelled` diikuti aktivitas lain lalu `O_Accepted` | `CASE_08_CANCELLED_THEN_OTHER_THEN_ACCEPTED` | Lolos 11.22 meskipun kedua event tidak bertetangga | Masuk hasil 11.22 (`pos(O_Cancelled)=2 < pos(O_Accepted)=4`, 1 event perantara) | **PASS** |
| 8 | `O_Accepted` mendahului `O_Cancelled` tanpa accepted sesudahnya | `CASE_09_ACCEPTED_BEFORE_CANCELLED_NO_ACCEPTED_AFTER` | Tidak lolos 11.22 | Ditolak oleh 11.22; tercatat di metrik `reverse_only_count` | **PASS** |
| 9 | Penanganan file XES hilang atau rusak (F01) | `test_invalid_or_missing_file_handling` | Aplikasi menolak file dengan pesan kesalahan jelas tanpa crash | `report.is_valid == False` disertai pesan `error_message` informatif | **PASS** |

---

## 7. Dokumentasi Tangkapan Layar Antarmuka & Jejak Kasus

Seluruh tangkapan layar resolusi penuh (2880$\times$1800 HiDPI) pada dataset BPIC17 tersimpan di [`../screenshots/bpic17/`](../screenshots/bpic17/):

1. **Tab `Data` — Impor, Validasi XES & Overview Statistika Dasar (F01–F02)**:
   [`01_tab_data_bpic17.png`](../screenshots/bpic17/01_tab_data_bpic17.png)
2. **Tab `Map` — Peta Proses DFG Waterfall BPIC17 (26 Aktivitas, 178 Jalur)**:
   [`02_tab_map_dfg_bpic17.png`](../screenshots/bpic17/02_tab_map_dfg_bpic17.png)
3. **Tab `Statistics` (`Ringkasan`) — Grafik Global & Tabel Cases/Variants**:
   [`03_tab_statistics_ringkasan_bpic17.png`](../screenshots/bpic17/03_tab_statistics_ringkasan_bpic17.png)
4. **Tab `Statistics` (`Aktivitas`) — Distribusi Lengkap 26 Kelas Aktivitas BPIC17**:
   [`04_tab_statistics_aktivitas_bpic17.png`](../screenshots/bpic17/04_tab_statistics_aktivitas_bpic17.png)
5. **Tab `Statistics` (`Filter & Kueri`) — Activity Filter (`A_, O_` Starts With, Level Event)**:
   [`05_tab_statistics_filter_activity.png`](../screenshots/bpic17/05_tab_statistics_filter_activity.png)
6. **Tab `Statistics` (`Filter & Kueri`) — Lifecycle Filter (`complete`, 475.306 Event)**:
   [`06_tab_statistics_filter_lifecycle.png`](../screenshots/bpic17/06_tab_statistics_filter_lifecycle.png)
7. **Tab `Cases` — Eksplorasi 3-Panel & Jejak Kasus Exercise 11.18 (`Application_1221917431`, `User_144`)**:
   [`07_tab_cases_explorer_bpic17.png`](../screenshots/bpic17/07_tab_cases_explorer_bpic17.png)
8. **Modal `Ekspor` — Pilihan Ekspor CSV Ringkasan, Granular / Paket 11 Berkas, & Laporan HTML (F07)**:
   [`08_modal_ekspor_bpic17.png`](../screenshots/bpic17/08_modal_ekspor_bpic17.png)

---

## 8. Temuan, Kendala Teknis, dan Solusi

1. **Performa Pembacaan Berkas XES Berukuran Besar (1,2 Juta Event)**:
   - *Kendala*: Parser XML Python standar pada `pm4py` membutuhkan waktu sekitar 85–90 detik untuk membaca `BPI Challenge 2017.xes.gz`.
   - *Solusi*: Mengintegrasikan akselerator berbasis Rust resmi untuk PM4Py (`r4pm` dan `rustxes`) sehingga waktu impor turun drastis menjadi **~7,8–11 detik**, serta menjalankan proses pembacaan dan perhitungan di dalam *worker thread* (`QThread`) agar antarmuka GUI tetap responsif.
2. **Perbedaan Penulisan Kapitalisasi Nama Aktivitas (`W_Assess Potential Fraud` vs `W_Assess potential fraud`)**:
   - *Kendala*: Pada naskah soal tertulis `W_Assess Potential Fraud`, sedangkan nilai atribut `concept:name` di dalam XES BPIC17 adalah `W_Assess potential fraud`.
   - *Solusi*: Menerapkan pencocokan nama aktivitas secara *case-insensitive* (`str.strip().str.lower()`) pada fungsi filter F04 dan F05.
3. **Performa & Render Tabel Berukuran 31.509 Baris di GUI Desktop**:
   - *Kendala*: Penggunaan `QTableWidget` berbasis *item* biasa, `ResizeToContents` pada puluhan ribu baris, maupun *groupby* berulang pada DataFrame 1,2 juta baris dapat membuat aplikasi lambat atau membeku.
   - *Solusi*: Mengimplementasikan jalur cepat NumPy *contiguous-trace* $O(N)$ dan indeks *slice* case $O(1)$ pada [`../src/core.py`](../src/core.py), serta model tabel virtual *zero-copy* (`VirtualColumnTableModel` & `BarColumnTableModel` berbasis `QAbstractTableModel`) dengan lebar kolom `QHeaderView.Interactive` dan *debounce* pencarian `180 ms` sehingga pembukaan tabel 31.509 baris dan pencarian berlangsung instan tanpa membekukan UI.
