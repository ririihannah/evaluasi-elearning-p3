"""
Dashboard Evaluasi Penyelenggaraan E-Learning Platform Pembayaran Pemerintah Tahun 2026
Kerja sama Pusdiklat Anggaran dan Perbendaharaan (BPPK) dengan
Direktorat Sistem Pembayaran, Direktorat Jenderal Perbendaharaan.

Sumber data: keluaran workflow Orange (data/processed/*.csv) yang diolah dari
hasil ekspor evaluasi penyelenggaraan pada LMS (export_30 s.d. export_34).
Ruang lingkup: data kuantitatif saja, yaitu skor ekspektasi dan kenyataan
skala 1-5 pada lima butir evaluasi penyelenggaraan.
"""
import hashlib
import io
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

T_START = time.perf_counter()

st.set_page_config(
    page_title="Evaluasi E-Learning Platform Pembayaran Pemerintah 2026",
    page_icon=":bar_chart:",
    layout="wide",
)

DATA_DIR = Path(__file__).parent / "data" / "processed"
FILES = {
    "fakta_likert": DATA_DIR / "fakta_likert.csv",
    "rekap_likert": DATA_DIR / "rekap_likert.csv",
}

# Label singkat untuk grafik (nama lengkap tetap diambil dari data)
LABEL_SINGKAT = {
    "B1": "Materi",
    "B2": "Penyelenggara",
    "B3": "Bahan ajar",
    "B4": "Metode",
    "B5": "Kuis/evaluasi",
}

# Skala kategori yang dipakai pada laporan evaluasi penyelenggaraan
SKALA_KATEGORI = [
    (1.0, 1.8, "TIDAK BAIK"),
    (1.8, 2.6, "KURANG BAIK"),
    (2.6, 3.4, "CUKUP"),
    (3.4, 4.2, "BAIK"),
    (4.2, 5.0, "SANGAT BAIK"),
]

# Warna (palet tervalidasi: biru = Kenyataan, abu-abu = Ekspektasi/acuan)
C_KENYATAAN = "#257de0"
C_EKSPEKTASI = "#8a8a8a"
C_SKOR = {"3": "#84b9f3", "4": "#338ced", "5": "#1757ac"}


def kategori(nilai: float) -> str:
    if pd.isna(nilai):
        return "-"
    if nilai < 1.8:
        return "TIDAK BAIK"
    if nilai < 2.6:
        return "KURANG BAIK"
    if nilai < 3.4:
        return "CUKUP"
    if nilai < 4.2:
        return "BAIK"
    return "SANGAT BAIK"


def angka(x: float, desimal: int = 2) -> str:
    """Format angka gaya Indonesia (koma desimal)."""
    if pd.isna(x):
        return "-"
    return f"{x:,.{desimal}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def persen(x: float, desimal: int = 1) -> str:
    return f"{angka(x, desimal)}%"


def bertanda(x: float, desimal: int = 2) -> str:
    return ("+" if x >= 0 else "") + angka(x, desimal)


@st.cache_data(show_spinner="Memuat data...")
def load_data(versi: str):
    fl = pd.read_csv(FILES["fakta_likert"])
    rl = pd.read_csv(FILES["rekap_likert"])
    for df in (fl, rl):
        df["Label"] = df["Kode_Butir"].map(LABEL_SINGKAT).fillna(df["Nama_Butir"].str[:30])
        df["Butir"] = df["Kode_Butir"] + " " + df["Label"]
    return fl, rl


def data_hash() -> str:
    h = hashlib.sha256()
    for p in FILES.values():
        h.update(p.read_bytes())
    return h.hexdigest()[:10]


# ------------------------------------------------------------------ data
missing = [p.name for p in FILES.values() if not p.exists()]
if missing:
    st.error("File data tidak ditemukan: " + ", ".join(missing)
             + ". Jalankan workflow Orange agar folder data/processed terisi.")
    st.stop()

VERSI = data_hash()
T_LOAD0 = time.perf_counter()
fakta_l, rekap_l_orange = load_data(VERSI)
T_LOAD = (time.perf_counter() - T_LOAD0) * 1000

# ------------------------------------------------------------------ sidebar
st.sidebar.header("Filter")
opsi_l = sorted(fakta_l["Butir"].unique())
pilih_l = st.sidebar.multiselect("Butir evaluasi (skala 1-5)", opsi_l, default=opsi_l)
tampil_detail = st.sidebar.checkbox("Tampilkan tabel data detail", value=False)

st.sidebar.divider()
st.sidebar.caption(
    f"Sumber: keluaran workflow Orange ({len(fakta_l)} jawaban dari "
    f"{fakta_l['Kode_Butir'].nunique()} butir). Versi data: `{VERSI}`."
)

if not pilih_l:
    st.warning("Pilih minimal satu butir pada panel filter.")
    st.stop()

fl = fakta_l[fakta_l["Butir"].isin(pilih_l)].copy()

# ------------------------------------------------------------------ agregasi
rekap = (fl.groupby(["Kode_Butir", "Butir", "Nama_Butir"], as_index=False)
           .agg(Jumlah_Responden=("Kenyataan", "size"),
                Rata_Ekspektasi=("Ekspektasi", "mean"),
                Rata_Kenyataan=("Kenyataan", "mean"),
                Rata_Gap=("Gap", "mean"),
                Kenyataan_di_bawah_5=("Kenyataan", lambda s: int((s < 5).sum())),
                Gap_negatif=("Gap", lambda s: int((s < 0).sum())))
           .sort_values("Kode_Butir"))
rekap["Kategori"] = rekap["Rata_Kenyataan"].apply(kategori)
rekap["Tingkat_Kesesuaian_Persen"] = rekap["Rata_Kenyataan"] / rekap["Rata_Ekspektasi"] * 100

# Prioritas perbaikan: rata-rata kenyataan terendah -> skor di bawah 5 terbanyak -> gap terkecil
prioritas = (rekap.assign(_k=rekap["Rata_Kenyataan"].round(6), _g=rekap["Rata_Gap"].round(6))
                  .sort_values(["_k", "Kenyataan_di_bawah_5", "_g"], ascending=[True, False, True])
                  .drop(columns=["_k", "_g"])
                  .reset_index(drop=True))
prioritas.insert(0, "Peringkat", range(1, len(prioritas) + 1))

E_all = fl["Ekspektasi"].mean()
K_all = fl["Kenyataan"].mean()
G_all = K_all - E_all
n_resp = int(rekap["Jumlah_Responden"].max())
top_box_k = (fl["Kenyataan"] == 5).mean() * 100

# ------------------------------------------------------------------ header
st.title("Evaluasi Penyelenggaraan E-Learning Platform Pembayaran Pemerintah")
st.caption(
    "Tahun 2026 · Kerja sama Pusdiklat Anggaran dan Perbendaharaan (BPPK) dengan "
    "Direktorat Sistem Pembayaran, Ditjen Perbendaharaan · Data kuantitatif hasil evaluasi penyelenggaraan"
)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Responden per butir", f"{n_resp}")
k2.metric("Rata-rata ekspektasi", angka(E_all))
k3.metric("Rata-rata kenyataan", angka(K_all), delta=f"{bertanda(G_all)} vs ekspektasi")
k4.metric("Tingkat kesesuaian", persen(K_all / E_all * 100, 2),
          help="Rata-rata kenyataan ÷ rata-rata ekspektasi × 100")
k5.metric("Kenyataan bernilai 5", persen(top_box_k),
          help="Persentase jawaban kenyataan dengan skor 5 (skor tertinggi)")

with st.container(border=True):
    st.markdown(
        f"**Kategori keseluruhan: {kategori(K_all)}** · rata-rata kenyataan {angka(K_all)} "
        f"pada skala 1-5 · gap rata-rata {bertanda(G_all)} (kenyataan − ekspektasi)"
    )

tab1, tab2, tab3, tab4 = st.tabs(
    ["Ringkasan per butir", "Sebaran skor & prioritas", "Kualitas data & unduhan", "Metodologi"])

# ------------------------------------------------------------------ tab 1
with tab1:
    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.subheader("Ekspektasi vs kenyataan per butir")
        long = rekap.melt(id_vars=["Butir", "Nama_Butir"], value_vars=["Rata_Ekspektasi", "Rata_Kenyataan"],
                          var_name="Ukuran", value_name="Nilai")
        long["Ukuran"] = long["Ukuran"].map({"Rata_Ekspektasi": "Ekspektasi", "Rata_Kenyataan": "Kenyataan"})
        long["Nilai_teks"] = long["Nilai"].apply(lambda v: angka(v, 2))
        lo = max(1.0, min(long["Nilai"].min() - 0.05, 4.8))
        sumbu = alt.Scale(domain=[round(lo, 1), 5.0])
        urutan = list(rekap["Butir"])
        garis = alt.Chart(rekap).mark_rule(color="#c9c9c9", strokeWidth=2).encode(
            y=alt.Y("Butir:N", sort=urutan, title=None),
            x=alt.X("Rata_Ekspektasi:Q", scale=sumbu),
            x2="Rata_Kenyataan:Q",
        )
        titik = alt.Chart(long).mark_circle(size=170, opacity=1, stroke="white", strokeWidth=2).encode(
            y=alt.Y("Butir:N", sort=urutan, title=None),
            x=alt.X("Nilai:Q", scale=sumbu, title="Rata-rata skor (skala 1-5)",
                    axis=alt.Axis(labelExpr="replace(format(datum.value, '.2f'), '.', ',')", grid=True)),
            color=alt.Color("Ukuran:N", scale=alt.Scale(domain=["Ekspektasi", "Kenyataan"],
                                                        range=[C_EKSPEKTASI, C_KENYATAAN]),
                            legend=alt.Legend(title=None, orient="top")),
            tooltip=[alt.Tooltip("Nama_Butir:N", title="Butir"), alt.Tooltip("Ukuran:N"),
                     alt.Tooltip("Nilai_teks:N", title="Rata-rata")],
        )
        st.altair_chart((garis + titik).properties(height=alt.Step(52)), width="stretch")
        st.caption(f"Sumbu dimulai dari {angka(round(lo, 1), 1)} agar selisih kecil terlihat; "
                   "panjang garis abu-abu = gap (kenyataan − ekspektasi).")
    with c2:
        st.subheader("Temuan utama")
        n_pos = int((rekap["Rata_Gap"] > 0).sum())
        k_min = rekap["Rata_Kenyataan"].min()
        terendah = rekap[rekap["Rata_Kenyataan"].round(4) == round(k_min, 4)]["Butir"].tolist()
        k_max = rekap["Rata_Kenyataan"].max()
        tertinggi = rekap[rekap["Rata_Kenyataan"].round(4) == round(k_max, 4)]["Butir"].tolist()
        kats = rekap["Kategori"].unique().tolist()
        if len(kats) == 1:
            kal_kat = f"Semua {len(rekap)} butir terpilih berkategori **{kats[0]}**"
        else:
            kal_kat = "Kategori per butir: " + ", ".join(
                f"{b} ({k})" for b, k in zip(rekap["Butir"], rekap["Kategori"]))
        maks5 = int(rekap["Kenyataan_di_bawah_5"].max())
        butir5 = ", ".join(rekap.loc[rekap["Kenyataan_di_bawah_5"] == maks5, "Butir"]) if maks5 else "-"
        n_neg = int(rekap["Gap_negatif"].sum())
        sebar_neg = ", ".join(f"{b} ({int(v)})" for b, v in zip(rekap["Butir"], rekap["Gap_negatif"]) if v > 0)
        p1 = prioritas.iloc[0]
        kalimat = [
            f"{kal_kat}; rata-rata kenyataan berkisar {angka(k_min)}–{angka(k_max)}.",
            f"Kenyataan melampaui ekspektasi pada **{n_pos} dari {len(rekap)}** butir (gap positif).",
            f"Kenyataan tertinggi: {', '.join(tertinggi)} ({angka(k_max)}); "
            f"terendah: {', '.join(terendah)} ({angka(k_min)}).",
            f"Jawaban kenyataan di bawah 5 paling banyak pada {butir5} ({maks5} jawaban per butir).",
            f"Gap negatif (kenyataan < ekspektasi) hanya {n_neg} dari {len(fl)} jawaban "
            f"({persen(n_neg / len(fl) * 100)})" + (f", tersebar pada {sebar_neg}." if n_neg else "."),
            f"Prioritas perbaikan pertama: **{p1['Butir']}** (kenyataan {angka(p1['Rata_Kenyataan'])}, "
            f"gap {bertanda(p1['Rata_Gap'])}, {int(p1['Kenyataan_di_bawah_5'])} jawaban di bawah 5).",
        ]
        st.markdown("\n".join(f"- {k}" for k in kalimat))

    st.subheader("Rekapitulasi data evaluasi penyelenggaraan")
    tampil = pd.DataFrame({
        "No": range(1, len(rekap) + 1),
        "Butir": rekap["Nama_Butir"],
        "Rata-rata ekspektasi": rekap["Rata_Ekspektasi"].apply(angka),
        "Rata-rata kenyataan": rekap["Rata_Kenyataan"].apply(angka),
        "Gap": rekap["Rata_Gap"].apply(bertanda),
        "Kategori": rekap["Kategori"],
    })
    baris_total = pd.DataFrame([{"No": "", "Butir": "RATA-RATA", "Rata-rata ekspektasi": angka(E_all),
                                 "Rata-rata kenyataan": angka(K_all),
                                 "Gap": bertanda(G_all), "Kategori": kategori(K_all)}])
    st.dataframe(pd.concat([tampil.astype(str), baris_total.astype(str)], ignore_index=True),
                 hide_index=True, width="stretch")
    st.caption("Gap dihitung dari nilai rata-rata sebelum pembulatan, sehingga dapat berbeda 0,01 "
               "dari selisih angka yang sudah dibulatkan.")

# ------------------------------------------------------------------ tab 2
with tab2:
    st.subheader("Sebaran jawaban per butir")
    ukuran = st.radio("Tampilkan skor", ["Kenyataan", "Ekspektasi"], horizontal=True)
    seb = (fl.groupby(["Butir", "Nama_Butir", ukuran]).size().reset_index(name="Jumlah"))
    seb["Skor"] = seb[ukuran].astype(int).astype(str)
    seb["Persen"] = seb["Jumlah"] / seb.groupby("Butir")["Jumlah"].transform("sum") * 100
    seb["Persen_teks"] = seb["Persen"].apply(persen)
    skor_ada = sorted(seb["Skor"].unique())
    bar = alt.Chart(seb).mark_bar(stroke="white", strokeWidth=2).encode(
        y=alt.Y("Butir:N", sort=list(rekap["Butir"]), title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("Persen:Q", stack="normalize", title="Proporsi jawaban",
                axis=alt.Axis(format="%")),
        color=alt.Color("Skor:N", sort=skor_ada,
                        scale=alt.Scale(domain=skor_ada, range=[C_SKOR.get(s, "#cce3fd") for s in skor_ada]),
                        legend=alt.Legend(title="Skor", orient="top")),
        order=alt.Order("Skor:N", sort="ascending"),
        tooltip=[alt.Tooltip("Nama_Butir:N", title="Butir"), "Skor:N", "Jumlah:Q",
                 alt.Tooltip("Persen_teks:N", title="Persen")],
    )
    st.altair_chart(bar.properties(height=alt.Step(44)), width="stretch")
    piv = seb.pivot_table(index="Butir", columns="Skor", values="Jumlah", fill_value=0)
    piv = piv.reindex(list(rekap["Butir"]))
    piv.columns = [f"Skor {c}" for c in piv.columns]
    st.dataframe(piv, width="stretch")
    top_box = (fl[ukuran] == 5).mean() * 100
    st.caption(f"{persen(top_box)} jawaban {ukuran.lower()} bernilai 5. Sebaran yang sangat terpusat "
               "di nilai tertinggi (efek plafon) membuat selisih antarbutir kecil.")

    st.subheader("Prioritas perbaikan per butir")
    st.dataframe(pd.DataFrame({
        "Peringkat": prioritas["Peringkat"],
        "Butir": prioritas["Nama_Butir"],
        "Rata-rata kenyataan": prioritas["Rata_Kenyataan"].apply(angka),
        "Gap": prioritas["Rata_Gap"].apply(bertanda),
        "Jawaban kenyataan di bawah 5": prioritas["Kenyataan_di_bawah_5"].astype(int),
        "Kategori": prioritas["Kategori"],
    }), hide_index=True, width="stretch")
    st.caption("Urutan prioritas: rata-rata kenyataan terendah, lalu jumlah jawaban di bawah 5 terbanyak, "
               "lalu gap terkecil. Semua butir tetap berkategori SANGAT BAIK; peringkat ini menunjukkan "
               "ruang perbaikan relatif, bukan kinerja yang buruk." if len(kats) == 1 and kats[0] == "SANGAT BAIK"
               else "Urutan prioritas: rata-rata kenyataan terendah, lalu jumlah jawaban di bawah 5 terbanyak, "
                    "lalu gap terkecil.")

# ------------------------------------------------------------------ tab 3
with tab3:
    st.subheader("Pemeriksaan kualitas data")
    cek = []
    per_butir = fakta_l.groupby("Kode_Butir").size()
    cek.append(("Jumlah respons sama di setiap butir",
                per_butir.nunique() == 1, ", ".join(f"{k}={v}" for k, v in per_butir.items())))
    nul = int(fakta_l[["Ekspektasi", "Kenyataan"]].isna().sum().sum())
    cek.append(("Tidak ada nilai kosong pada kolom Ekspektasi dan Kenyataan", nul == 0, f"{nul} nilai kosong"))
    rentang = fakta_l[["Ekspektasi", "Kenyataan"]].stack()
    cek.append(("Skor berada pada rentang 1-5", bool(rentang.between(1, 5).all()),
                f"min {int(rentang.min())}, maks {int(rentang.max())}"))
    gab = rekap_l_orange.merge(
        fakta_l.groupby("Kode_Butir").agg(K=("Kenyataan", "mean"), E=("Ekspektasi", "mean"),
                                          N=("Kenyataan", "size")).reset_index(),
        on="Kode_Butir")
    cocok = bool(((gab["Rata_Kenyataan"] - gab["K"]).abs() < 1e-4).all()
                 and ((gab["Rata_Ekspektasi"] - gab["E"]).abs() < 1e-4).all())
    cek.append(("Rekonsiliasi: rata-rata dashboard = rekap Orange", cocok,
                f"{len(gab)} butir dibandingkan"))
    cocok_n = bool((gab["Jumlah_Responden"] == gab["N"]).all())
    cek.append(("Rekonsiliasi: jumlah responden dashboard = rekap Orange", cocok_n,
                f"{len(gab)} butir dibandingkan"))
    st.dataframe(pd.DataFrame(
        [{"Pemeriksaan": a, "Hasil": "Lolos" if b else "Perlu dicek", "Keterangan": c} for a, b, c in cek]),
        hide_index=True, width="stretch")

    st.subheader("Unduh rekapitulasi")
    out_l = rekap[["Kode_Butir", "Nama_Butir", "Jumlah_Responden", "Rata_Ekspektasi", "Rata_Kenyataan",
                   "Rata_Gap", "Tingkat_Kesesuaian_Persen", "Kategori"]].round(4)
    out_p = prioritas[["Peringkat", "Kode_Butir", "Nama_Butir", "Rata_Kenyataan", "Rata_Gap",
                       "Kenyataan_di_bawah_5", "Kategori"]].round(4)
    d1, d2 = st.columns(2)
    d1.download_button("Rekap skala 1-5 (CSV)", out_l.to_csv(index=False).encode("utf-8"),
                       "rekap_skala_2026.csv", "text/csv")
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            out_l.to_excel(xw, sheet_name="Rekap skala", index=False)
            out_p.to_excel(xw, sheet_name="Prioritas perbaikan", index=False)
        d2.download_button("Rekap lengkap (Excel)", buf.getvalue(), "rekap_evaluasi_2026.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except ModuleNotFoundError:
        d2.caption("Unduhan Excel memerlukan paket openpyxl.")

    if tampil_detail:
        st.subheader("Data detail (fakta)")
        st.dataframe(fl[["Kode_Butir", "Nama_Butir", "Ekspektasi", "Kenyataan", "Gap"]],
                     hide_index=True, width="stretch", height=300)

# ------------------------------------------------------------------ tab 4
with tab4:
    st.subheader("Definisi dan rumus")
    st.markdown(
        "- **Ekspektasi**: tingkat kepentingan/harapan peserta terhadap butir (skala 1-5).\n"
        "- **Kenyataan**: persepsi peserta atas pelaksanaan butir (skala 1-5).\n"
        "- **Gap** = Kenyataan − Ekspektasi (per jawaban, lalu dirata-rata per butir).\n"
        "- **Tingkat kesesuaian (%)** = rata-rata Kenyataan ÷ rata-rata Ekspektasi × 100.\n"
        "- **Kenyataan bernilai 5 (%)** = jumlah jawaban kenyataan dengan skor 5 ÷ jumlah jawaban × 100.\n"
        "- **Prioritas perbaikan**: butir diurutkan dari rata-rata kenyataan terendah, lalu jumlah "
        "jawaban kenyataan di bawah 5 terbanyak, lalu gap terkecil.\n"
        "- **Kategori** ditentukan dari rata-rata Kenyataan dengan skala berikut:"
    )
    st.dataframe(pd.DataFrame([{"Rentang rata-rata": f"{angka(a, 1)} ≤ x {'<' if b < 5 else '≤'} {angka(b, 1)}",
                                "Kategori": k} for a, b, k in SKALA_KATEGORI]),
                 hide_index=True, width="content")
    st.subheader("Alur data")
    st.markdown(
        "1. Ekspor hasil evaluasi dari LMS (5 file: export_30 s.d. export_34).\n"
        "2. Workflow Orange: gabung (append), telaah, validasi, pilih kolom/baris, join referensi butir, "
        "konstruksi fitur (Gap, Kategori, Tingkat_Kesesuaian_Persen), agregasi.\n"
        "3. Simpan keluaran ke `data/processed/` (fakta_likert.csv dan rekap_likert.csv), "
        "unggah ke repositori GitHub.\n"
        "4. Streamlit Community Cloud membaca repositori dan menampilkan dashboard ini."
    )
    st.caption("Kolom Uraian (komentar terbuka) tidak digunakan karena portofolio dibatasi pada data kuantitatif.")

# ------------------------------------------------------------------ footer / monitoring
T_TOTAL = (time.perf_counter() - T_START) * 1000
st.divider()
st.caption(f"Waktu proses halaman: {angka(T_TOTAL, 0)} ms (muat data {angka(T_LOAD, 0)} ms) · "
           f"Versi data {VERSI} · Dashboard dibangun dengan Streamlit dari keluaran Orange.")
