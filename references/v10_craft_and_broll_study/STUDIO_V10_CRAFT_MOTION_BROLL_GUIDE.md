# Panduan Craft Studio v10: Veo Frame-Filler, Variasi Motion Roto, dan Pipeline B-Roll

Pembaruan v10 merapikan tiga celah yang muncul di lapangan: borosnya kredit Flow Veo, penempatan teks rotoscope yang terasa dipaksakan, serta B-roll tanpa gerbang konfirmasi. Seluruh skrip tambahan berjalan di `studio_kit/`. Nol biaya baru.

*(Catatan penulisan: dokumen ini memakai laras semiformal netral karena belum ada contoh tulisan pribadi pengguna untuk kalibrasi suara.)*

## 1. Mengembalikan Veo 3.1 sebagai Micro Frame-Filler

Kasus bengkel cuci mobil memberi pelajaran yang sangat jelas. Memasukkan dua klip dari orang dan ruangan berbeda ke `Frames to Video` memaksa Veo mengarang adegan delapan detik. Model lalu memunculkan properti palsu, memotong klip di tengah, dan meregangkan sisa frame sampai terasa lembek.

### Tiga Kasus Pemakaian yang Sah
Modul `studio_kit/veo_bridge.py` kini membatasi Veo 3.1 hanya untuk pengisi celah frame singkat:

1. **Perpanjangan ujung klip (`extend_handle`):** Memakai bingkai awal saja saat klip asli kurang panjang untuk menahan ketukan vokal. Kita hanya memotong `0,5` sampai `1,5` detik pertama sebelum gerak kamera AI mulai meleset.
2. **Pengisi jeda antarsudut (`inbetween_filler`):** Menjembatani dua potongan yang berbagi subjek atau ruang fisik yang sama, misalnya panel mobil kotor menuju bersih dari sudut serupa.
3. **Jembatan vektor gerak (`motion_vector_bridge`):** Mengisi gerak kamera yang hilang di antara dua shot dengan arah dorongan dan jangkar permukaan yang seragam.

### Penjaga Kualitas di `veo_bridge.py`
Sebelum kredit Flow dipakai, `check_filler_eligibility` menghitung kemiripan histogram warna, luminositas, dan tumpang tindih tepi di antara kedua frame batas secara lokal sebelum mengizinkan pemakaian kredit. Jika dua klip berasal dari dunia berbeda tanpa jangkar fisik, sistem langsung menyarankan **Opsi 2** berupa whip-zoom aliran optis enam frame dan kilatan cahaya praktis di `slide_ramp_engine.py`. Setelah klip Veo diunduh, `detect_internal_hard_cuts` memeriksa lonjakan perbedaan antar-frame supaya klip patah tidak ikut terkompres ke hasil akhir. Instruksinya tetap bersih lewat `validate_filler_prompt`.

## 2. Kreativitas Motion, Kebersihan Roto, dan Opsi 2

Menaruh judul di belakang subjek memang memberi kedalaman gambar yang menarik. Namun teknik ini cepat terasa membosankan bila muncul di setiap beat. Masalah lain muncul saat subjek memenuhi layar atau pinggiran matte terlihat transparan akibat lampu belakang.

### Lima Pola Rotasi Penempatan Teks
Agar ritme visual tetap segar, `beat_sheet.py` memantau rotasi lima pola berikut:

- **Depth Sandwich (`depth_sandwich`):** Judul di belakang subjek dengan anjuran maksimal dua kali per 30 detik.
- **Ruang Negatif (`negative_space_anchor`):** Teks duduk bersih di sudut atau saku bahu kosong tanpa tertutup tubuh.
- **Belah Kiri-Kanan Wajah (`face_clearing_split`):** Frasa pendek dibagi rata di sisi kiri dan kanan objek utama.
- **Callout Aksi & Ketukan (`object_beat_callout`):** Label singkat yang menempel dekat gerak alat atau aksen SFX tertentu.
- **Jeda Bersih (`breather_minimal`):** Satu baris tipis tanpa grafis berat supaya mata penonton beristirahat.

Setiap potongan rotoscope wajib mencantumkan `narrative_source`, mulai dari konteks ucapan, geometri adegan, sampai ketukan lagu. Sebelum mengedit proyek baru, agen juga wajib menanyakan tingkat intensitas motion pilihan Anda. Opsinya meliputi `balanced_5_pattern`, `hero_hook_only`, atau `minimal_no_roto`.

### Audit Matte dan Laporan Detail Pasca-Kerja
Fungsi `evaluate_matte_quality` dan `audit_matte_video` di `studio_kit/rotoscope_engine.py` mendeteksi tiga cacat utama pada alpha matte, termasuk pinggiran hantu (`GHOSTED_MATTE`), subjek di atas 65% bidang (`CRAMPED_NEGATIVE_SPACE`), serta kedipan antar-frame (`TEMPORAL_FLICKER`). Tumpang tindih kecil hingga 30% masih ditoleransi untuk teks di belakang subjek asalkan huruf tetap terbaca nyaman. Setelah render selesai, agen melaporkan temuan audit tersebut beserta daftar **Opsi 2** supaya Anda bebas menukar penempatannya kapan saja. Hasilnya terkontrol.

## 3. Pipeline B-Roll Terstruktur dan Anti-Overuse

Mengacu pada panduan Frame.io Insider, StudioBinder, serta Rule of Six milik Walter Murch, B-roll wajib menggerakkan cerita visualnya sendiri tanpa melupakan ekspresi pembicara ketika puncak emosi dalam sebuah narasi tiba di layar. B-roll bukan sekadar pelapis asal-asalan. Porsi emosi tetap utama.

### Tujuh Kategori B-Roll Fungsional
Modul `studio_kit/broll_planner.py` memetakan tujuh peran B-roll berikut ke dalam skrip dua kolom:

| Kategori | Fungsi Naratif | Rentang Tahan Wajar |
| :--- | :--- | :--- |
| `establishing` | Memperkenalkan lokasi baru atau pergantian bab | `2,0` sampai `6,0` detik |
| `ambient_atmospheric` | Membangun suasana dan memberi ruang napas | `2,0` sampai `8,0` detik |
| `cutaway` | Menambah konteks paralel atau memadatkan waktu | `1,5` sampai `4,5` detik |
| `insert_macro` | Menyorot detail tangan, alat, atau bukti fisik | `1,5` sampai `4,0` detik |
| `process_action` | Memperlihatkan tahapan kerja saat narasi berjalan | `2,0` sampai `6,0` detik |
| `reaction_breather` | Menampilkan ekspresi manusia atau reaksi alami | `1,5` sampai `4,0` detik |
| `archival_graphic_match` | Menyajikan dokumen, UI aplikasi, stok, atau jembatan aksi | `1,8` sampai `5,0` detik |

### Aturan Anti-Overuse dan Urutan Sumber
Sistem memasang empat pagar pembatas lunak supaya video tidak berubah menjadi slideshow acak:
1. Potongan B-roll ditahan minimal `1,5` detik agar mata sempat membaca gambar, kecuali montase cepat yang sengaja ditandai.
2. Empat B-roll berturut-turut tanpa kembali ke wajah atau jangkar utama memicu peringatan.
3. Proporsi total B-roll disesuaikan dengan genre, misalnya `20%` hingga `40%` untuk talking head atau `30%` hingga `55%` untuk editorial kreator.
4. Sumber dicari berurutan mulai dari rekaman mentah Anda (`user_raw_footage`), diagram lokal (`local_diagram_ui`), stok gratis (`free_stock_fetcher`), dan terakhir `veo_frame_filler_last_resort`.

Sebelum memotong klip atau mengunduh stok, `build_broll_spotting_plan` menulis JSON serta tabel AV dua kolom (`broll_spotting_plan.md`) lengkap dengan **Opsi 2**. Gerbang konfirmasi tetap terkunci sampai Anda menyetujuinya lewat `approve_broll_plan`. Eksekusi edit tidak berjalan sebelum itu.
