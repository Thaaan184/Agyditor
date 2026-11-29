# Panduan Slide Transition, Creative Speed Ramp, dan Manipulasi Footage Non-Ideal (v6)

Catatan penyusunan: dokumen ini ditulis dengan suara semiformal netral tanpa kalibrasi suara pribadi penulis karena tidak ada contoh tulisan dari pengguna yang dilampirkan.

Teknik *Slide Transition* dari tutorial Gaku Lange (`kmnYxvGxLVE`, `371 detik`, `30 fps`, judul *"Slide Transition TUTORIAL - How to SPEED RAMP Creatively"*) memadukan gerak kamera horizontal dengan lonjakan kecepatan tinggi. Pada cuplikan demonstrasi berdurasi `4,0 detik` (`11,6s` hingga `15,6s`), enam potongan adegan dirangkai rapat tanpa terasa patah. Urutannya berpindah dari bidikan medium *dolly-in* menuju potret dekat, detail sepatu, detail ponsel serta jam tangan, lalu bidikan tubuh penuh sebelum berhenti tenang pada potret akhir.

Pada proyek nyata di lapangan, kendala terbesarnya justru ada di bahan mentah. Banyak rekaman klien diambil secara statis atau memakai kamera genggam yang arah geraknya berlawanan dengan urutan adegan. Modul `studio_kit/slide_ramp_engine.py` dan primitif `AGYMotion.slideSpeedRampState` di `studio_kit/motion_primitives.js` menjawab kendala itu secara lokal. Seluruh proses berjalan tanpa plugin berbayar.

---

## 1. Rumus Empiris dari Bedahan `kmnYxvGxLVE`

Pemeriksaan frame demi frame pada bab *Editing Process* (`04:15` sampai `05:24`) memperlihatkan tiga pilar utama yang membuat transisi Gaku Lange bekerja mulus:

* **Kurva Kecepatan S-Curve Ketat (`5` sampai `6` frame)**: Kecepatan klip dinaikkan dari `100%` menuju puncak `1.000%` hingga `1.500%` khusus pada jendela `5` sampai `6` frame (`~0,17` sampai `0,20 detik` pada `30 fps`). Kurva berbentuk huruf S menjaga awalan terasa alami, memuncak tepat di garis potong, lalu mengerem mulus pada klip berikutnya.
* **Buram Gerak Optical-Flow (*Motion Blur*)**: Pada perbandingan di menit `05:24` (*NO Motion Blur* lawan *WITH Motion Blur*), lonjakan kecepatan `1.000%` tanpa buram gerak tampak bergetar patah. Pemakaian buram gerak berbasis aliran optik tepat pada area percepatan menyamarkan garis sambungan klip.
* **Keselarasan Arah (*Flow-of-Motion*)**: Saat syuting, seluruh perpindahan dijaga pada satu sumbu horizontal yang konsisten, atau direkam dua arah agar editor bebas memilih urutan klip. Pada audio (`10,0s` sampai `17,5s`), setiap pergeseran cukup ditemani satu *directional whoosh* pendek beserta ketukan halus ketika gambar berhenti. Tidak ada dengung sub-bass berkepanjangan.

---

## 2. Empat Teknik Manipulasi untuk Footage yang Tidak Mendukung

Jika bahan rekaman tidak diambil memakai gimbal `60 fps` yang meluncur ke samping, `studio_kit/slide_ramp_engine.py` menyediakan empat lapisan manipulasi lokal. Semuanya telah disesuaikan dengan kapasitas Ryzen 5 5500 dan GTX 1650.

### A. S-Curve Speed Ramp dan Deteksi Arah Otomatis

Fungsi `build_scurve_speed_profile(...)` dan `map_scurve_source_indices(...)` mengintegrasikan profil kecepatan kuintik `1,0x` menuju `10,0x` hingga `15,0x` dalam jendela `ramp_frames` (default `6` frame pada `30 fps`). Sebelum klip disambung, `estimate_dominant_motion_vector(...)` membaca aliran optik cepat untuk membedakan rekaman statis, pan horizontal, atau gerak vertikal. Bila arah gerak rekaman berlawanan dengan alur adegan, engine mendukung pembalikan horizontal (`hflip=True`) atau pembalikan ujung ekor (`auto_reverse_clash=True`). Arah luncur pun kembali searah.

### B. Pengganti Gratis RSMB Berbasis `OpenCV DISOpticalFlow`

Gaku Lange memakai plugin berbayar *ReelSmart Motion Blur* (RSMB) di Premiere Pro. Sebagai pengganti lokal gratis, `apply_optical_flow_rsmb(...)` menghitung vektor gerak per piksel `(dx, dy)` memakai `cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)`. Setelah itu, warna tiap piksel dibaurkan sepanjang lintasan vektor geraknya (`9` hingga `11` sampel dengan `cv2.remap`). Objek yang bergerak cepat menerima tarikan buram akurat, sedangkan bagian latar yang diam tetap tajam.

### C. Synthetic Digital Whip-Slide dan Mirror-Edge Overscan

Rekaman statis yang langsung digeser ke samping akan memunculkan pita hitam kosong di tepi layar. Fungsi `apply_synthetic_whip_slide(...)` mencegah hal tersebut melalui pembesaran kanvas `112%` hingga `120%` (*overscan*), pergeseran sumbu X mengikuti kurva S, pantulan tepi `cv2.BORDER_REFLECT_101`, konvolusi shutter 1D kontinu, serta pemisahan kanal merah-biru tipis (`<= 2,6 px`) di puncak kecepatan. Penggunaan konvolusi shutter 1D kontinu menghilangkan efek bayangan berundak (*stepping*) yang sering muncul pada blur berlapis biasa. Jika sumber beresolusi 4K masuk ke kanvas 1080p atau vertikal `9:16`, margin resolusi berlebih ikut berfungsi sebagai ruang pan kamera virtual.

### D. Full-Window 2.5D Parallax Masking (`mode="full_parallax"`, Default)

Geseran 2D biasa kadang masih terasa datar karena subjek dan latar bergerak dengan kecepatan sama. Untuk meniru kedalaman ruang dari kamera yang meluncur menyamping, kelas `ParallaxSession` memisahkan subjek menggunakan sesi `rembg` (`u2netp`) yang dipakai ulang di seluruh durasi klip yang di-ramp:

1. Masker subjek diekstrak pada resolusi kerja efisien (`short_side = 480 px`). Tepinya lalu dihaluskan memakai erosi `1 px` dan buram lembut untuk membuang garis tepi putih (*halo*).
2. Area kosong di balik subjek pada latar belakang diisi bersih memakai `cv2.inpaint` (*Telea*). Langkah itu mencegah sisa bahu atau kepala ikut menempel saat latar bergeser.
3. Subjek depan digeser **`1,55x` lebih cepat** daripada latar belakang (`1,0x`), masing-masing diberi buram shutter 1D kontinu sebelum disatukan kembali. Efek kedalaman ruang 2.5D langsung terbentuk walaupun rekaman awalnya diam.

Untuk dua klip yang arah geraknya bertabrakan dan sulit disatukan lewat slide horizontal, tersedia fungsi cadangan `render_occlusion_matte_wipe(...)`. Fungsi ini menyapu bidang gelap bertepi lembut dengan dorongan skala berlawanan (`1,00 -> 1,055`) sehingga potongan terasa seperti kamera melintas di balik tiang.

---

## 3. Verifikasi Visual dan Integrasi Studio

Seluruh fungsi telah diuji pada rekaman nyata, lalu direkam dalam lembar bukti empat panel `studio_kit/renders/slide_ramp_proof_sheet.jpg`:

* Panel 1 menampilkan perbandingan berdampingan antara frame bergerak mentah tanpa buram dan hasil `apply_optical_flow_rsmb(...)`.
* Panel 2 menampilkan rekaman statis yang diubah menjadi *Synthetic Whip-Slide* kontinu tanpa pinggiran hitam.
* Panel 3 menampilkan hasil *Full-Window 2.5D Parallax* pada latar ramai beserta sisipan latar bersih hasil *Telea inpaint*.
* Panel 4 menampilkan *Foreground Occlusion Matte Wipe* antara dua klip berlawanan arah.

Fungsi `AGYMotion.slideSpeedRampState(t, tCut)` juga sudah disinkronkan ke seluruh enam starter WeftCut Motifs di `studio_kit/motifs/` dan diuji di `tests/test_option_a_stack.py`. Mode `full_parallax` menjadi standar baku demi kedalaman visual paling merata di seluruh segmen ramp. Mode `seam_parallax` dan `whip_only` tetap tersedia jika proyek membutuhkan waktu render yang lebih singkat.
