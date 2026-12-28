## Festa Berau untuk Windows

Festa berjalan di komputer Anda sendiri, jadi berita diambil lewat koneksi internet Anda. Hasilnya lengkap, termasuk Berau Terkini dan Prokal yang memblokir server cloud.

### Pilih salah satu

**A. Aplikasi lengkap — `FestaBerau-Windows.zip`** (disarankan)
1. Unduh, lalu klik kanan → **Extract All** (misalnya ke `Documents` atau `D:\`).
2. Buka folder `FestaBerau`, jalankan **`FestaBerau.exe`**.
3. Jika muncul "Windows protected your PC", klik **More info → Run anyway** (aplikasi belum ditandatangani digital).

Tidak perlu internet untuk instalasi, tetapi ukuran unduhan lebih besar.

**B. Launcher kecil — `Jalankan-Festa.bat`**
1. Unduh, simpan di folder yang Anda pilih, lalu klik dua kali.
2. Pertama kali akan mengunduh Python dan paket (beberapa menit, butuh internet). Berikutnya cepat dan otomatis memakai versi Festa terbaru.
3. Festa terbuka di browser. Biarkan jendela hitam tetap terbuka selama memakai Festa.

### Data Anda (portabel)
- **Aplikasi .exe:** database artikel dan hasil verifikasi analis disimpan di folder `data` di dalam folder `FestaBerau` (di sebelah `FestaBerau.exe`).
- **Launcher .bat:** semua file (Python, kode, data) disimpan di folder `FestaBerau` di sebelah file `.bat`. Simpan `.bat` dan folder itu bersama-sama.
- Mudah dipindah atau dicadangkan: cukup salin foldernya.
- Jika folder tidak bisa ditulisi (misalnya di `Program Files`), data otomatis disimpan di `%LOCALAPPDATA%\FestaBerau`.

### Memperbarui aplikasi .exe
Ekstrak zip versi baru **menimpa folder `FestaBerau` yang lama** (pilih "Replace"). Folder `data` tidak ikut tertimpa, jadi data Anda tetap aman. Jika mengekstrak ke folder baru, salin folder `data` dari folder lama ke folder baru.

### Menghapus
Hapus folder `FestaBerau` (dan file `.bat` jika memakai launcher).

Fitur Gemini memerlukan API key Gemini milik Anda sendiri.
