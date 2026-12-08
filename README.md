# Dapur Kita: web pesan UMKM di AWS

Proyek **AWS Academy Lab Projects – Showcase** (AWS Academy Cloud Foundations, Modul 9: Arsitektur Cloud).
Dibuat oleh M Zaki Mubarrak, Teknik Komputer, Universitas Syiah Kuala.

Web pemesanan sederhana untuk warung kecil yang tetap bisa dipakai saat satu server mati.
"Dapur Kita" beserta menu dan harganya adalah contoh rekaan.

| Menu | Struk |
|---|---|
| ![Halaman menu](docs/img/menu.jpg) | ![Struk pesanan](docs/img/struk.jpg) |

## Fitur
- Pilih menu dan jumlah tanpa membuat akun
- Total dihitung di server, pesanan disimpan di DynamoDB
- Struk dengan kode pesanan dan tombol kirim lewat WhatsApp
- Tanpa pembayaran online dan tanpa data pribadi

## Arsitektur

```mermaid
flowchart LR
  U[Pembeli] -->|HTTP| ALB[Application Load Balancer]
  subgraph ASG[Auto Scaling: min 2, maks 4]
    A[EC2 di us-east-1a]
    B[EC2 di us-east-1b]
  end
  ALB --> A
  ALB --> B
  A --> D[(DynamoDB umkm-orders)]
  B --> D
  S3[(S3: kode web)] -.diunduh saat server baru.-> ASG
  CW[CloudWatch alarm] -.memantau.-> ALB
```

| Layanan | Fungsi |
|---|---|
| EC2 (t3.micro, Amazon Linux 2023) | Menjalankan web Python |
| Launch Template | Cetakan server; server baru memasang web sendiri |
| Auto Scaling | Menjaga minimal 2 server, maksimal 4, target CPU 50% |
| Application Load Balancer | Membagi pengunjung ke server yang sehat (cek `/health`) |
| VPC, subnet, security group | 2 Availability Zone; server hanya menerima trafik dari load balancer |
| DynamoDB | Menyimpan pesanan, point-in-time recovery aktif |
| S3 | Menyimpan kode web (versioning) dan log akses |
| CloudWatch | Alarm jika ada server tidak sehat |
| IAM (LabInstanceProfile) | Izin server ke S3 dan DynamoDB |
| EBS | Disk server, terenkripsi |

## Isi repo

| Folder | Isi |
|---|---|
| `app/` | Kode web (`app.py`) |
| `infra/` | Script pasang, update, hapus, dan setup server |
| `tests/` | Tes lokal tanpa AWS |
| `docs/` | Hasil pengujian dan gambar |
| `presentasi/` | PPT showcase |

## Cara pasang
Butuh AWS Academy Learner Lab (region `us-east-1`).

1. Start Lab, buka AWS Console, lalu CloudShell.
2. Unggah folder repo ini (repo privat: unduh ZIP dari GitHub, lalu **Actions > Upload file** dan `unzip`).
3. Jalankan:

```bash
bash infra/setup.sh     # pasang dari nol
bash infra/update.sh    # pasang perubahan kode
bash infra/cleanup.sh   # hapus semua resource proyek
```

> **Catatan:** `setup.sh`, `update.sh`, dan `cleanup.sh` dirapikan dari perintah yang dipakai saat proyek dibangun bertahap.
> Versi gabungan di repo ini belum dijalankan dari nol.

## Mengubah nama, menu, dan nomor WhatsApp
Edit `NAMA`, `MENU`, dan `WA` di bagian atas `app/app.py`, lalu jalankan `bash infra/update.sh`.

## Tes lokal

```bash
pip install playwright && playwright install chromium
python tests/test.py
```

## Keterbatasan
- Masih HTTP; CloudFront ditolak oleh izin Learner Lab
- Nomor WhatsApp penjual belum diisi, pembeli memilih kontak sendiri
- Penjual belum punya halaman daftar pesanan
- Penambahan server saat CPU tinggi belum diuji dengan beban
- Belum ada snapshot EBS (server tidak menyimpan data)
- Memakai role bawaan lab, belum izin seminimal mungkin
- Web hanya aktif selama sesi Learner Lab berjalan

Hasil tes ada di [docs/pengujian.md](docs/pengujian.md).
