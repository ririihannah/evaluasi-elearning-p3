# Dashboard Evaluasi Penyelenggaraan E-Learning Platform Pembayaran Pemerintah Tahun 2026

Dashboard business intelligence untuk evaluasi penyelenggaraan e-learning **Platform Pembayaran Pemerintah**,
kerja sama Pusat Pendidikan dan Pelatihan Anggaran dan Perbendaharaan (Pusdiklat AP, BPPK) dengan
Direktorat Sistem Pembayaran, Direktorat Jenderal Perbendaharaan.

Ruang lingkup analisis dibatasi pada **data kuantitatif**: lima butir skala 1–5 (skor ekspektasi dan kenyataan)
dari file ekspor `export_30` s.d. `export_34`. Kolom komentar terbuka (Uraian) tidak digunakan.

## Alur data

```
LMS (ekspor 5 file xlsx) ──► Orange Data Mining (.ows) ──► data/processed/*.csv ──► GitHub ──► Streamlit Community Cloud
   export_30 … export_34        gabung, telaah, validasi,        fakta & rekap            versi          dashboard web
                                pilih, join, konstruksi
```

## Struktur folder

```
evaluasi-elearning-p3/
├── app.py                                  # aplikasi Streamlit (dashboard)
├── requirements.txt                        # pustaka Python untuk Streamlit Cloud
├── workflow_evaluasi_elearning_2026.ows    # workflow Orange (paket lokal; tidak diunggah ke GitHub)
├── .streamlit/config.toml                  # tema tampilan
├── data/
│   ├── raw/        export_30.xlsx … export_34.xlsx   (ekspor LMS; tidak diunggah ke GitHub, lihat .gitignore)
│   ├── ref/        dim_butir.xlsx                     (referensi kode & nama butir kuesioner)
│   └── processed/  fakta_likert.csv, rekap_likert.csv  (keluaran Orange)
└── README.md
```

## Menjalankan workflow Orange

File `.ows` dan folder `data/raw/` hanya ada di paket lokal dan tidak diunggah ke repositori publik:
data mentah memuat komentar peserta, dan pengaturan widget File di dalam `.ows` ikut menyimpan nilai unik
kolom Uraian. Serahkan file `.ows` langsung kepada asesor bila diminta.

1. Pasang Orange Data Mining (versi 3.41 atau lebih baru).
2. Letakkan lima file ekspor LMS di `data/raw/` dengan nama `export_30.xlsx` s.d. `export_34.xlsx`.
3. Buka `workflow_evaluasi_elearning_2026.ows` dari folder ini (jalur file bersifat relatif terhadap lokasi `.ows`).
4. Workflow berjalan otomatis. Widget **Save Data** menyimpan dua file CSV ke `data/processed/`.
5. Jika nama butir pada kuesioner berbeda, ubah `data/ref/dim_butir.xlsx`, lalu muat ulang workflow.

| Butir | File | Nama butir (sesuaikan dengan kuesioner LMS) |
|---|---|---|
| B1 | export_30 | Kesesuaian materi dengan harapan/kebutuhan peserta |
| B2 | export_31 | Kesigapan penyelenggara dalam melayani peserta selama e-learning |
| B3 | export_32 | Bahan ajar mudah dipahami |
| B4 | export_33 | Kesesuaian metode pembelajaran dengan materi e-learning |
| B5 | export_34 | Kesesuaian kuis/evaluasi dengan materi e-learning |

## Menjalankan dashboard di komputer lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy ke Streamlit Community Cloud

1. Buat repositori **Public** di GitHub. Unggah hanya: `app.py`, `requirements.txt`, `README.md`, `.gitignore`,
   `.streamlit/config.toml`, `data/processed/` (2 CSV), dan `data/ref/dim_butir.xlsx`.
   Unggahan lewat situs GitHub tidak membaca `.gitignore`, jadi jangan sertakan `data/raw/` dan file `.ows`.
2. Masuk ke <https://share.streamlit.io> dengan akun GitHub, pilih **Create app**.
3. Pilih repositori, branch `main`, dan main file `app.py`, lalu **Deploy**.
4. Repositori dan dashboard ini **publik**: aplikasi yang di-deploy dari repositori publik otomatis publik.
   Uji tautan di jendela penyamaran: harus terbuka tanpa login. Yang tampil dan dapat diunduh hanya data
   olahan di `data/processed/` (tanpa identitas dan tanpa komentar).
5. Statistik penonton tersedia di menu **Analytics** pada workspace. Untuk aplikasi publik, penonton di luar
   workspace ditampilkan dengan nama samaran.

## Siklus pembaruan data

1. Ekspor ulang hasil evaluasi dari LMS ke `data/raw/`.
2. Buka workflow Orange; CSV di `data/processed/` diperbarui otomatis.
3. Unggah ulang kedua CSV di `data/processed/` ke GitHub; Streamlit Cloud memuat versi terbaru.
4. Periksa tab **Kualitas data & unduhan** (rekonsiliasi dashboard terhadap rekap Orange harus "Lolos").

## Kamus data (data/processed)

| File | Grain | Kolom |
|---|---|---|
| fakta_likert.csv | 1 baris = 1 jawaban responden untuk 1 butir | Nama_Butir, Ekspektasi, Kenyataan, File_Sumber, Jenis_Butir, Kode_Butir, Gap |
| rekap_likert.csv | 1 baris = 1 butir | Nama_Butir, Kode_Butir, Kategori, Rata_Ekspektasi, Rata_Kenyataan, Jumlah_Responden, Rata_Gap, Tingkat_Kesesuaian_Persen |

Rumus: Gap = Kenyataan − Ekspektasi; Tingkat kesesuaian = rata-rata Kenyataan ÷ rata-rata Ekspektasi × 100;
Kenyataan bernilai 5 (%) = jawaban kenyataan bernilai 5 ÷ jumlah jawaban × 100. Prioritas perbaikan di dashboard:
rata-rata kenyataan terendah, lalu jumlah jawaban kenyataan di bawah 5 terbanyak, lalu gap terkecil. Kategori dari rata-rata Kenyataan:
1,0–<1,8 Tidak Baik; 1,8–<2,6 Kurang Baik; 2,6–<3,4 Cukup; 3,4–<4,2 Baik; 4,2–5,0 Sangat Baik.

## Versi yang diuji

Python 3.13, Streamlit 1.67, pandas 3.0, Altair 6.3, Orange 3.41.
