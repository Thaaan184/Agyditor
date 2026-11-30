# Peningkatan Fungsional Studio v9

Dokumen ini mencatat empat pembaruan fungsional pada `studio_kit/` hasil evaluasi langsung terhadap alur kerja studio lokal. Penyusunan teks memakai register semiformal netral tanpa kalibrasi contoh tulisan pribadi penulis karena tidak ada berkas rujukan gaya personal yang diberikan.

---

## 1. Auto-Checkpoint, Rollback, dan Compact Storage

Selama proses penyuntingan aktif, skrip `studio_kit/checkpoint_manager.py` menyimpan revisi otomatis di bawah folder `projects/<nama>/checkpoints/` pada drive `D:`. Mode bawaan (`full`) menduplikasi `beat_sheet.json`, profil brand aktif, serta aset media yang dirujuk memakai penyimpanan deduplikasi berbasis hash `SHA-256` (`media_store/`). Dengan cara ini, pengembalian revisi (`restore`) mengembalikan file proyek maupun klip ke kondisi semula secara utuh.

Begitu hasil render selesai, `narrative_composer.py` menjalankan `get_finalization_warning()` untuk menghitung ukuran cadangan media penuh yang tersimpan. Sistem lalu memberi peringatan kepada pengguna untuk meninjau apakah suntingan sudah final. Jika dirasa cukup, pengguna tinggal memanggil perintah `compact` untuk menghapus berkas cadangan media berat (`media_store/`) serta mengalihkan seluruh revisi ke mode `json_only`. Ruang penyimpanan kembali lega.

```powershell
# Simpan manual revisi proyek
python studio_kit\checkpoint_manager.py save --beat-sheet proyek\beat_sheet.json --project proyek

# Kembalikan revisi tertentu secara aman (membuat safety checkpoint dulu)
python studio_kit\checkpoint_manager.py restore --project proyek --rev r002

# Ringkas cadangan proyek selesai menjadi JSON-only
python studio_kit\checkpoint_manager.py compact --project proyek
```

---

## 2. Pencari Stok B-Roll Hibrida dengan Cache Lokal

Modul `studio_kit/stock_fetcher.py` mengintegrasikan pencarian foto dan video gratis tanpa ketergantungan antarmuka web. Sumber publik `Wikimedia Commons` serta `Openverse` langsung berjalan tanpa kunci API. Apabila Anda menaruh `PEXELS_API_KEY` atau `PIXABAY_API_KEY` pada berkas lokal `.env` (otomatis diabaikan git), keduanya ikut aktif secara otomatis.

Seluruh hasil pencarian disimpan di `tools/stock_cache/search_cache/` dengan masa simpan 24 jam, sedangkan aset unduhan masuk ke `tools/stock_cache/media/`. Setiap berkas yang diambil dicatat lengkap beserta nama pembuat, jenis lisensi, serta tautan sumber asli pada `tools/stock_cache/attribution_log.json`. Riwayat atribusi tersimpan rapi.

```powershell
python studio_kit\stock_fetcher.py providers
python studio_kit\stock_fetcher.py search "cinema camera" --providers wikimedia --limit 4
python studio_kit\stock_fetcher.py download "forest" --providers wikimedia --type image
```

---

## 3. Profil Brand Kit, Variabel Fail-Fast, dan Watermark Safe-Zone

Sistem `studio_kit/brand_vars.py` membaca profil JSON dari `studio_kit/brands/` (seperti `default.json`) untuk mengganti seluruh penanda `{{variabel}}` di dalam `beat_sheet.json`. Resolusi variabel berjalan sebelum tahap validasi naskah pada `narrative_composer.py`. Jika ada variabel `{{kunci}}` yang belum diisi, eksekusi langsung berhenti melalui galat eksplisit `UnresolvedBrandVariableError` agar penanda mentah tidak pernah bocor ke layar render.

Apabila opsi watermark pada Brand Kit diaktifkan, fungsi `compute_safe_watermark_rect()` menghitung koordinat penempatan yang berada di dalam kotak aman `safe_zones.py` baik untuk layar vertikal `universal_vertical` (`9:16`) maupun `youtube_16x9`, lalu menyisipkan elemen `#brand-watermark` ke `tactile_scene_kit.html` agar ikut diaudit Playwright. Posisi watermark selalu terjaga.

---

## 4. Ekspresi Prosedural dan Parent Layering di `keyframe_rig.js`

Berkas `studio_kit/keyframe_rig.js` sekarang dilengkapi fungsi ekspresi deterministik `f(t)` yang meniru alur kerja After Effects tanpa pemakaian angka acak `Math.random()`. Penambahan ini mencakup `smoothNoise1D`, `wiggle(t, freq, amp, octaves, seed)`, `posterizeTime(t, fps)`, `valueAtTime`, serta keempat ragam `loopOut` (`cycle`, `pingpong`, `offset`, `continue`).

Fungsi `resolveLayerTree(layers, t, durationS)` menyusun transformasi bertingkat dari induk ke anak (`grandparent -> parent -> child`) meliputi posisi, skala, rotasi, anchor pivot, dan opasitas, disertai pelindung otomatis jika terdeteksi rujukan induk berputar (`cycle`). Seluruh perhitungan bergantung murni pada waktu `t`. Hasilnya konsisten di HyperFrames maupun WeftCut.
