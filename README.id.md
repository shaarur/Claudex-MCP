# Claudex MCP

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Dasbor Claudex MCP v1.6.0" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

**Rencanakan · Kode · Tinjau · Ulangi.** Claudex MCP mengoordinasikan seorang planner/reviewer dan seorang coding worker melalui antrean tugas lokal yang persisten. Pemilik menyampaikan rencana sekali, memantau progres secara langsung di dasbor, lalu mengambil keputusan saat diperlukan.

## Fitur utama

- **Dua peran per proyek Git.** Pilih planner/reviewer dan coding worker dari Claude Code, Codex, GitHub Copilot CLI, Cursor, atau OpenCode melalui koneksi MCP lokal.
- **Rencana yang tersimpan.** Catat seluruh rencana dan keputusan pemilik beserta sumbernya. Setiap tugas menyimpan kriteria penerimaan dan salinan rencana saat dibuat.
- **Peninjauan berbasis bukti.** Worker melakukan commit dan mengirim laporan. Reviewer memeriksa diff commit dan bukti yang tersedia, lalu memberi PASS, FAIL beserta instruksi perbaikan terarah, atau meminta keputusan pemilik.
- **Dasbor yang mudah dibaca.** Tampilan Simple menunjukkan proyek, progres, pekerjaan selesai, dan keputusan tertunda. Advanced menampilkan rincian teknis. ID tugas pendek, misalnya `MEKO-PHASE-1-A7K2`.
- **Siaga dan pemulihan.** Antrean tetap ada setelah klien berhenti. Worker yang masih tersambung dapat menunggu tugas atau review tanpa panggilan model berulang.

## Mulai menggunakan

**Persyaratan:** Git, Python 3.10+, dan dua sesi agent dengan dukungan MCP lokal. Node.js 20.19+ atau 22.12+ hanya diperlukan untuk membangun ulang dasbor.

1. Pasang server:

   ```powershell
   git clone https://github.com/shaarur/Claudex-MCP.git
   cd Claudex-MCP
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Di **kedua** klien agent, daftarkan server MCP **stdio** bernama `claudex-mcp`. Isi command dengan path absolut `<Claudex-MCP>\.venv\Scripts\python.exe` dan argument dengan `<Claudex-MCP>\global_server.py`. Ganti `<Claudex-MCP>` dengan lokasi repo yang sebenarnya. Kedua klien harus menggunakan komputer, profil pengguna, dan lingkungan Python yang sama. Di macOS/Linux, gunakan `<Claudex-MCP>/.venv/bin/python`.

3. Buka **akar Git proyek yang akan dikerjakan** pada kedua sesi. Sertakan path absolut proyek itu di setiap panggilan MCP. Planner/reviewer memanggil `handoff_preflight`, lalu `configure_agents` dengan ID agent pilihan (`claude-code`, `codex`, `copilot-cli`, `cursor`, atau `opencode`), rencana lengkap yang disetujui pemilik, dan sumbernya. Periksa catatan melalui `get_plan_ledger`.

4. Planner membuat tugas melalui `create_planned_task` dengan instruksi, kriteria penerimaan, dan fase. Worker memanggil `wait_for_task`, mengambil tugas, mengerjakan kode, melakukan commit, memeriksa `report_preflight`, lalu memanggil `submit_report`. Reviewer memanggil `wait_for_review_task`, mengambil peninjauan, memeriksa `get_git_diff` dan bukti, lalu memanggil `submit_review`. Jika FAIL, worker memperbaiki dan mengirim laporan ulang. Jika PASS, worker kembali siaga.

5. Lihat dasbor di [http://127.0.0.1:8766](http://127.0.0.1:8766). Dasbor berjalan saat server MCP tersambung. Untuk menjalankannya secara terpisah, gunakan `python service.py start`; periksa dengan `python service.py status` dan hentikan dengan `python service.py stop`. Pemilik dapat menjawab pertanyaan tertunda di dasbor. `get_owner_report` menyediakan laporan progres yang mudah dibaca beserta path gambar atau berkas.

Plugin Claude Code dalam repo ini menyediakan skill worker dan reviewer. Jalankan di Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Selanjutnya gunakan `/claudexmcp` untuk worker atau `/reviewclaudexmcp` untuk reviewer. Daftarkan server MCP secara terpisah seperti langkah di atas.

## Alur kerja

```text
Rencana dan keputusan pemilik
             ↓
Planner/reviewer → tugas dengan kriteria tetap
             ↓
Coding worker → commit Git + laporan + bukti
             ↓
Planner/reviewer → PASS / FAIL / keputusan pemilik
             ↓
Dasbor + laporan pemilik; worker menunggu tugas berikutnya
```

Reviewer dapat melihat tangkapan layar PNG/JPEG yang sudah di-commit. Bukti MP4, WebM, PDF, dan TXT dilampirkan sebagai path berkas dalam Git; reviewer harus membukanya dengan alat yang sesuai sebelum menyatakan telah meninjaunya. Hanya reviewer Codex yang terhubung ke chat dapat menerima notifikasi push; klien lain memeriksa antrean. Mode siaga tidak dapat menjaga aplikasi agent yang sudah keluar. Setelah tersambung kembali, periksa antrean dan keadaan Git; pengambilalihan lease worker yang kedaluwarsa memerlukan konfirmasi pemilik.

Data tugas dan rencana tersimpan secara lokal di `%LOCALAPPDATA%\cc-handoff\projects` pada Windows. Jangan commit database runtime, cache, atau konfigurasi lokal.

## Rilis dan dokumentasi

- [Changelog v1.6.0](CHANGELOG.md)
- [Dukungan agent dan sesi](docs/AGENT-SUPPORT.md)
- [Cakupan v1.6.0 yang disetujui pemilik](docs/OWNER-PLAN-1.6.md)
- [Lisensi MIT](LICENSE)
