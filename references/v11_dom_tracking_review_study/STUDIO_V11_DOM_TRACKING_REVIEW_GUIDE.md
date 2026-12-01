# Panduan Studio v11: DOM Video Lokal, Object Tracker 2D, dan Review Viewer

Pembaruan v11 lahir dari audit dua puluh repositori video dan animasi di GitHub (`motlab`, `reanimate`, `motion-design-skill`, `anidoodle`, `video-use`, serta jajaran pustaka dari `@laeshaai`). Daripada menumpuk dependensi baru atau melanggar prinsip seratus persen lokal gratis, studio hanya mengambil tiga pola berimbal hasil tertinggi untuk dirakit langsung ke `studio_kit/`.

*(Catatan penulisan: dokumen ini memakai laras semiformal netral karena belum ada contoh tulisan pribadi pengguna untuk kalibrasi suara.)*

## 1. Alasan Seleksi Arsitektur (Audit 20 Repo)

Sebagian besar alat populer di daftar tersebut sebenarnya sudah tersedia di studio kita, mulai dari GSAP `3.15.1`, Three.js `r186`, HyperFrames `0.9.84`, sampai rotoscope GPU `RVM` dan `SAM 2.1 Tiny`. Beberapa lainnya membawa syarat yang bertabrakan dengan aturan lokal di Windows 11. Misalnya, `video-use` mewajibkan kunci berbayar ElevenLabs Scribe untuk transkripsi, sedangkan `reanimate` masih memakai Bun tanpa dukungan uji Windows. Pada kasus lain, `motion-design-skill` mengarahkan ekspor ke server cloud `Creator MCP`.

Atas dasar itu, tiga celah fungsional dipilih untuk dibangun bersih di PC lokal memakai Python `3.11`, OpenCV `5.0`, `faster-whisper`, `librosa`, serta FFmpeg yang sudah terpasang. Nol paket berat tambahan.

## 2. Pilar A: Rough-Cut & DOM Video Lokal (`studio_kit/takes_dom.py`)

Menyunting beberapa *take* berbicara yang panjang terasa lambat bila setiap detik video harus dibuka berulang kali. `takes_dom.py` meniru efisiensi pola "DOM untuk video" agar agent membaca peta percakapan dulu sebelum meninjau gambar:

1. **Deteksi jeda & pengisi (`analyze_take`):** Memisahkan suara mono 16 kHz dengan FFmpeg, mencari jeda hening lewat `librosa.effects.split`, dan memberi penanda kata pengisi (`um`, `eh`, `hmm`) lewat `faster-whisper` `int8`.
2. **Peta ringkas `takes_packed.md` (`build_takes_packed_md`):** Menggabungkan aliran kata per detik bersama penanda `[GAP]` dan `[FILLER]` serta tabel segmen aktif. Pengedit lalu memilih bagian bersih tanpa memindai video penuh.
3. **Inspeksi visual `timeline_view.png` (`render_timeline_view`):** Merender filmstrip visual beserta gelombang suara, pita merah jeda hening, dan label kata pada titik potongan yang meragukan.
4. **Ekspor rough-cut halus (`render_rough_cut`):** Memotong dan menyambung segmen pilihan dalam satu pass `filter_complex` FFmpeg dengan mikro-fade audio `30 ms` pada tiap sambungan.

## 3. Pilar B: Frame-Annotation Review Viewer (`studio_kit/review_viewer.py`)

Menjelaskan revisi visual lewat chat sering berujung tebak-tebakan koordinat. Dengan satu perintah `python studio_kit/review_viewer.py video.mp4`, peladen lokal terbuka di `127.0.0.1` memakai streaming HTTP `Range`. Anda dapat melompat frame demi frame lewat papan ketik, menggambar kotak atau menaruh titik klik di kanvas video, lalu menyimpannya ke `selection.json`.

Setiap catatan di `selection.json` langsung dibagi ke tiga antrean kerja. Catatan tata letak (`revise_layout`, `use_opsi_2`, `cut_here`) menjadi daftar revisi agent. Titik `sam2_include` maupun `sam2_exclude` otomatis terkonversi ke koordinat kerja `960px` untuk `rotoscope_engine.py sam2`, sedangkan kotak bertanda `track_object` langsung siap masuk ke pelacak gerak. Alurnya ringkas.

## 4. Pilar C: Pelacak Objek 2D (`studio_kit/motion_tracker.py`)

Menaruh label teks atau `object_beat_callout` pada benda bergerak kini tidak selalu memaksa rotoscope berat. Fungsi `track_point_or_bbox` memakai `calcOpticalFlowPyrLK` dengan cek konsistensi maju-mundur serta `estimateAffinePartial2D` RANSAC di OpenCV untuk mengikuti posisi, skala, dan rotasi objek. Keluarannya berisi `keyframe_rig_tracks` yang siap dibaca `studio_kit/keyframe_rig.js` plus lembar inspeksi `track_qa_sheet.jpg`. Semuanya berjalan offline.
