# Claudex MCP

**Koordinator Handoff & Peninjauan AI Agent**

<p align="center"><img src="docs/images/promo-hero.jpeg" alt="Claudex MCP v1.6.0 — planner, reviewer, dan coding worker terhubung melalui antrean tugas lokal" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

Rencanakan · Kode · Tinjau · Ulangi. Claudex MCP mengoordinasikan seorang planner/reviewer dan seorang coding worker melalui antrean tugas lokal yang persisten. Pemilik menyampaikan rencana sekali, memantau progres di dasbor secara langsung, dan turun tangan hanya saat keputusan diperlukan.

## Mengapa Claudex MCP ada

Satu chat AI yang menulis kode lalu menilai pekerjaannya sendiri adalah lingkaran yang lemah: konteks yang sama yang menghasilkan bug juga yang menentukan apakah ia lolos. Memisahkan pekerjaan ke dua agent menyelesaikannya, tetapi handoff antar-chat rapuh — rencana tersalin, commit hilang, peninjauan yang diam-diam tak pernah terjadi.

Claudex MCP ada untuk membuat pemisahan itu tahan lama:

- **Pisahkan pelaksana dari penilai.** Agent yang menulis kode bukan agent yang menyetujuinya.
- **Bekukan rencana sebelum pekerjaan dimulai.** Kriteria penerimaan dikunci saat tugas dibuat, sehingga cakupan tidak melenceng di tengah jalan.
- **Tinjau pekerjaan yang di-commit, bukan klaim di chat.** Reviewer memeriksa diff Git yang sebenarnya dan bukti yang dilampirkan.
- **Bertahan setelah restart.** Keadaan antrean, lease, dan ledger rencana disimpan di disk. Klien ditutup bukan berarti proyek hilang.
- **Manusia tetap memegang kendali.** Pemilik menyetujui rencana dan menjawab keputusan; agent menunggu alih-alih menebak.

## Agent yang didukung

Klien agent mana pun yang dapat mendaftarkan **server MCP stdio lokal** dapat bergabung dengan proyek sebagai planner/reviewer atau coding worker. ID agent di bawah adalah nilai yang dikirim ke `configure_agents`:

| Agent | ID Agent | Peran umum |
| --- | --- | --- |
| Claude Code | `claude-code` | Planner/reviewer atau coding worker |
| Codex | `codex` | Planner/reviewer (notifikasi push) atau coding worker |
| GitHub Copilot CLI | `copilot-cli` | Coding worker |
| Cursor | `cursor` | Planner/reviewer atau coding worker |
| OpenCode | `opencode` | Coding worker |

<p align="center"><img src="docs/images/promo-roles.jpeg" alt="Coding worker Claude Code dan chat reviewer Codex bertukar submit_report dan submit_review melalui server Claudex MCP" width="100%"></p>

Kedua peran dapat memakai agent yang sama atau berbeda pada komputer dan profil pengguna yang sama. Lihat [Dukungan agent dan sesi](docs/AGENT-SUPPORT.md) untuk catatan tiap klien.

## Alur kerja

<p align="center"><img src="docs/images/promo-workflow.jpeg" alt="Owner, reviewer, server, dan coding agent dengan hasil PASSED, SEND REPORT, FAIL, dan NEEDS_HUMAN" width="100%"></p>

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

- **PASSED** — pekerjaan yang di-commit memenuhi setiap kriteria; tugas disetujui.
- **SEND REPORT** — worker melakukan commit, melampirkan bukti, dan mengirim untuk ditinjau.
- **FAIL** — reviewer mengembalikan instruksi perbaikan terarah; worker memperbaiki dan mengirim ulang.
- **NEEDS_HUMAN** — reviewer meneruskan keputusan kepada pemilik dan tidak menebak.

Reviewer dapat melihat tangkapan layar PNG/JPEG yang sudah di-commit. Bukti MP4, WebM, PDF, dan TXT dilampirkan sebagai path berkas dalam Git; reviewer harus membukanya dengan alat yang sesuai sebelum menyatakan telah meninjaunya. Hanya reviewer Codex yang terhubung ke chat dapat menerima notifikasi push; klien lain memeriksa antrean. Mode siaga tidak dapat menjaga aplikasi agent yang sudah keluar. Setelah tersambung kembali, periksa antrean dan keadaan Git; pengambilalihan lease worker yang kedaluwarsa memerlukan konfirmasi pemilik.

## Fitur utama

- **Dua peran yang jelas.** Seorang planner/reviewer dan seorang coding worker per proyek Git, masing-masing pada agent mana pun yang didukung.
- **Rencana yang tersimpan.** Rencana dan keputusan pemilik dicatat beserta sumbernya; setiap tugas membekukan kriteria dan salinan rencananya sendiri.
- **Peninjauan berbasis bukti.** Worker melakukan commit dan mengirim laporan; reviewer memeriksa diff commit dan bukti, lalu memberi PASS, FAIL beserta instruksi perbaikan terarah, atau meminta keputusan pemilik.
- **Dasbor yang mudah dibaca.** Tampilan Simple untuk progres dan keputusan, Advanced untuk rincian teknis. ID pendek seperti `MEKO-PHASE-1-A7K2`.
- **Siaga dan pemulihan.** Antrean tetap ada setelah klien berhenti; worker yang tersambung menunggu tugas atau review tanpa panggilan model berulang.

## Mulai menggunakan

**Persyaratan:** Git, Python 3.10+, dan dua sesi agent dengan dukungan MCP lokal. Node.js 20.19+ atau 22.12+ hanya diperlukan untuk membangun ulang dasbor.

1. Pasang server:

   ```powershell
   git clone https://github.com/shaarur/Claudex-MCP.git
   cd Claudex-MCP
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Di **kedua** klien agent pilihan, daftarkan server MCP **stdio** bernama `claudex-mcp`. Isi command dengan path absolut `<Claudex-MCP>\.venv\Scripts\python.exe` dan argument dengan path absolut `<Claudex-MCP>\global_server.py`. Gunakan komputer, profil pengguna, dan lingkungan Python yang sama untuk kedua klien. Ganti `<Claudex-MCP>` dengan lokasi repo yang sebenarnya. Di macOS/Linux, gunakan `<Claudex-MCP>/.venv/bin/python`.

3. Buka **akar Git proyek yang akan dikerjakan** pada kedua sesi. Sertakan path absolut proyek itu di setiap panggilan MCP. Planner/reviewer memanggil `handoff_preflight`, lalu `configure_agents` dengan ID agent pilihan, rencana lengkap yang disetujui pemilik, dan sumbernya. Periksa catatan melalui `get_plan_ledger`.

4. Planner membuat tugas melalui `create_planned_task` (instruksi, kriteria penerimaan, dan fase). Worker memanggil `wait_for_task`, mengambil tugas, menulis kode, melakukan commit, memeriksa `report_preflight`, lalu memanggil `submit_report`. Reviewer memanggil `wait_for_review_task`, mengambil peninjauan, memeriksa `get_git_diff` dan bukti, lalu memanggil `submit_review`. Jika FAIL, worker memperbaiki sesuai instruksi dan mengirim ulang. Jika PASS, worker kembali siaga.

5. Lihat dasbor di [http://127.0.0.1:8766](http://127.0.0.1:8766). Dasbor berjalan saat server MCP tersambung. Untuk menjalankannya secara terpisah, gunakan `python service.py start`; periksa dengan `python service.py status` dan hentikan dengan `python service.py stop`. Pemilik dapat menjawab pertanyaan tertunda di dasbor. `get_owner_report` menyediakan laporan progres yang mudah dibaca beserta path gambar atau berkas.

## Plugin Claude Code

Plugin dalam repo ini menambahkan skill worker dan reviewer serta menu onboarding interaktif. Jalankan di Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

<p align="center"><img src="docs/images/promo-before-after.jpeg" alt="Menu AskUserQuestion plugin Claudex MCP dengan opsi worker, reviewer, status, dan standby" width="100%"></p>

Selanjutnya gunakan `/claudexmcp` untuk worker atau `/reviewclaudexmcp` untuk reviewer. Daftarkan server MCP secara terpisah seperti langkah di atas.

## Dasbor

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Dasbor Claudex MCP v1.6.0" width="100%"></p>

Tugas menggunakan ID pendek seperti `MEKO-PHASE-1-A7K2`. Tampilan Simple menunjukkan proyek, progres, pekerjaan selesai, dan keputusan; Advanced menampilkan lease, percobaan ulang, dan rincian teknis.

## Lokasi data

Data tugas dan rencana tersimpan secara lokal di `%LOCALAPPDATA%\cc-handoff\projects` pada Windows. Jangan commit keadaan runtime, cache, atau konfigurasi lokal.

## Rilis dan dokumentasi

- [Changelog v1.6.0](CHANGELOG.md)
- [Dukungan agent dan sesi](docs/AGENT-SUPPORT.md)
- [Cakupan v1.6.0 yang disetujui pemilik](docs/OWNER-PLAN-1.6.md)
- [Lisensi MIT](LICENSE)
