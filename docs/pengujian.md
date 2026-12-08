# Hasil pengujian (8 Desember 2026)

Diuji pada server yang berjalan di Learner Lab, lewat AWS CloudShell.

| Yang diuji | Hasil |
|---|---|
| Ganti server ke versi baru (naik ke 4, kembali ke 2) | 110 request sukses, 0 gagal |
| 2 Mie Aceh + 1 Kopi Sanger | Total Rp52.000 |
| Pesanan kosong | Ditolak (400) |
| 20 kali membuka web | 9 dilayani us-east-1a, 11 us-east-1b |
| Satu server di-terminate | Pengganti sehat setelah 148 detik; 109 request sukses, 6 gagal |
| Pesanan setelah server di-terminate | 4 pesanan tes tetap tersimpan |

Pemulihan tidak tanpa gangguan: sebagian request gagal sebelum load balancer menandai server mati.

## Pengaturan saat diuji
- Health check: `/health` tiap 10 detik, 2 kali sukses/gagal
- Auto Scaling: min 2, maks 4, health check ELB, masa tenggang 90 detik
- Alarm: `UnHealthyHostCount` >= 1 selama 60 detik
- Server: t3.micro, IMDSv2 wajib, EBS terenkripsi
