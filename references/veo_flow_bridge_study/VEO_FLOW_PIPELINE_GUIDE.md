# Pipeline Hibrida AGY Studio dan Google Flow Veo 3.1 (Micro Frame-Filler)

Dokumen ini merangkum pembaruan v10 saat memadukan studio lokal di `studio_kit/` dengan Veo 3.1 lewat `chrome-devtools-mcp`. Fokusnya bergeser dari generator transisi penuh menjadi **pengisi celah frame singkat (micro frame-filler)**. Dengan begitu, hasil visual tetap alami dan kredit akun Google AI Pro tidak terbuang sia-sia.

*(Catatan penulisan: dokumen ini memakai laras semiformal netral karena belum ada contoh tulisan pribadi pengguna untuk kalibrasi suara.)*

## 1. Peta Alur Kerja Micro Frame-Filler

```text
[Fase 0: Router Transisi & Continuity Gate]
   ├── WHIP / CRASH / ROLL / Beda Dunia ---> slide_ramp_engine.py (Opsi 2 Gratis $0)
   ├── Perpanjang Klip (`extend_handle`) -> [Fase 1A: First-Frame Only (0,5-1,5s)]
   └── Sama Subjek/Ruang (`inbetween`) ----> [Fase 1B: Boundary Frame + Cek Skor]
                                                    |
                                           [Fase 2: Gerbang Izin Kredit User]
                                                    | (ACC User)
                                           [Fase 3: Chrome MCP ke Google Flow]
                                                    | (Unduh MP4 Veo)
                                           [Fase 4: Deteksi Hard-Cut & Potong Bersih]
                                                    |
                                           [Fase 5: Tipografi Spasial & Audio 5-Stem]
                                                    |
                                           [Fase 6: Audit Kualitas & Laporan Detail]
```

## 2. Penjelasan Detail Tiap Fase

### Fase 0: Router Transisi & Continuity Gate (`route_transition_engine` & `check_filler_eligibility`)
Skrip `studio_kit/veo_bridge.py` memeriksa kelayakan pasangan klip sebelum Anda memakai satu kredit Flow pun. Transisi kamera fisik (`the_whip`, `the_crash`, `the_roll`) serta `the_set` tanpa perubahan cahaya ekstrem diselesaikan lokal secara gratis. Setelah itu, `check_filler_eligibility` menghitung skor kemiripan warna, pencahayaan, dan tumpang tindih tepi antara kedua frame batas supaya dua klip dari subjek dan ruangan berbeda langsung ditolak sebelum memicu halusinasi properti palsu. Sebagai ganti, **Opsi 2** berupa whip-zoom aliran optis enam frame di `slide_ramp_engine.py` langsung disiapkan.

### Fase 1: Mode Ekstraksi & Audit Prompt (`prepare_bridge`)
Veo 3.1 hanya aktif pada dua pola kerja. Pertama, `extend_handle` memakai **satu frame awal** (`clip_b=None`) untuk memperpanjang klip sepanjang `0,5` sampai `1,5` detik. Kedua, `inbetween_filler` atau `motion_vector_bridge` memakai dua frame dari subjek atau ruang yang sama untuk mengambil jendela `0,35` sampai `1,0` detik. Fungsi `validate_filler_prompt` langsung menyaring frasa efek sulap yang sering merusak gambar agar instruksi terkunci penuh pada gerak kamera fisik.

### Fase 2: Gerbang Persetujuan Kredit (`credit_gate`)
Kredit Flow tidak pernah terpakai diam-diam. Agen menunjukkan `endpoints_preview.jpg`, skor kelayakan `continuity_score`, pilihan **Opsi 2** lokal, serta estimasi kredit (`veo_3_1_lite` 10, `veo_3_1_fast` 20, `veo_3_1_quality` 100) sebelum tombol Generate diklik.

### Fase 3: Eksekusi Chrome MCP (`--autoConnect`) pada Sesi Pre-Login
Konfigurasi global `chrome-devtools-mcp` memakai `--autoConnect` untuk menyambung ke Chrome dengan remote debugging aktif. Agen memastikan Flow ada di mode **Video (Veo 3.1)**, bukan **Image (Nano Banana)**, lalu mengunggah frame dan menunggu izin Anda sebelum mengunduh MP4. Prosesnya singkat.

### Fase 4: Deteksi Hard-Cut Internal & Penjahitan Mulus (`detect_internal_hard_cuts` & `stitch_bridge`)
Skrip tidak lagi meremas seluruh video delapan detik hasil Flow secara paksa. Setelah memangkas frame diam di ujung, `stitch_bridge` langsung memeriksa potensi hard-cut internal lewat `detect_internal_hard_cuts`. Jika ada lompatan gambar di tengah klip AI, sistem mengeluarkan peringatan `REJECT_INTERNAL_CUT` serta menyarankan peralihan ke **Opsi 2** lokal. Pada mode `extend_handle`, hanya jendela awal sebelum batas `1,5` detik yang dipotong sebelum disatukan dengan `.cube` LUT. Warnanya tetap menyatu.

### Fase 5 & 6: Tipografi Terukur, Audio 5-Stem, dan Audit Akhir
Overlay tipografi ditaruh di ruang negatif atau rotoscope teraudit `rotoscope_engine.audit_matte_video` setelah pelat warna bersih selesai. Tata suara 5-stem disusun lewat `studio_kit/sound_engine.py`. Lembar `seam_audit_sheet.jpg` dan hasil `studio_kit/acoustic_audit.py` diperiksa langsung lewat `read_file`. Hasil akhirnya terverifikasi.
