# Claudex MCP

<p align="center">
  <img src="docs/images/dashboard-v15.jpeg" alt="Dasbor Claudex MCP" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a>
</p>

**Koordinator Handoff & Review AI Agent** — server MCP lokal yang menghubungkan
coding agent AI Anda dengan chat reviewer melalui antrean lokal yang tahan
lama, dilengkapi dasbor read-only secara langsung.

## Mengapa Claudex MCP ada

Kalau Anda bekerja dengan AI coding agent setiap hari, Anda tahu rutinnya:
agent mengedit kode, Anda minta dia laporan, Anda tempel laporannya ke chat
lain untuk direview, reviewer menemukan masalah, Anda tempel balik
masukannya... semuanya manual, dan semuanya bercampur dalam memori satu chat
sampai konteksnya jadi "sup".

Claudex MCP menghapus kerja perantara itu:

- **Anda tidak lagi jadi kurir.** Worker mengirim laporan terhadap commit Git
  yang sebenarnya; reviewer membaca diff yang benar-benar di-commit dan
  menjawab PASS atau FAIL dengan bukti. Tidak ada yang ditempel manual.
- **Satu memori bersih untuk satu task.** Task tinggal di antrean lokal,
  bukan di konteks chat. Memori sesi sudah jadi sup? Buka chat baru di folder
  yang sama, standby, dan lanjutkan dari titik kerja terakhir.
- **Akuntabilitas nyata.** Setiap verdict berdasarkan diff yang di-commit,
  jejak audit tersimpan, dan lease lock memastikan dua agent tidak pernah
  mengedit task yang sama secara bersamaan.
- **Pantau semuanya di satu tempat.** Dasbor read-only menampilkan setiap
  proyek, lock, verdict, dan gerbang persetujuan — di desktop atau ponsel Anda.

Dibangun untuk pasangan Claude Code (cc-haha) sebagai worker dan Codex
Desktop sebagai reviewer — tapi antreannya agent-agnostic.

## Fitur

- **Task board dengan kriteria terkunci** — planner mengunci kriteria
  penerimaan dan snapshot plan; worker mengambil lease dan melapor terhadap
  Git head.
- **Review berbasis bukti nyata** — reviewer membaca diff yang benar-benar
  di-commit dan screenshot yang diverifikasi sha256, lalu mengembalikan
  PASS / FAIL (perbaikan terskop) / NEEDS_HUMAN.
- **Dasbor read-only** — ringkasan antrean, lock, riwayat review, dan proyek
  di `127.0.0.1:8766`, layout desktop dan mobile.
- **Pantau dari ponsel** — QR Tailscale satu klik, akses tailnet berbasis token.
- **Skill operator (plugin Claude Code)** — `/claudexmcp` menanyakan apa yang
  Anda mau (menu chips), lalu menjalankan alur yang tepat: wait, resume,
  discard, status, stop.
- **Agent-agnostic** — bekerja dengan agent coding mana pun yang mendukung MCP.

## Cara kerjanya

1. Planner membuat task dengan kriteria terkunci dan snapshot plan.
2. Worker mengambil lease, mengedit kode dengan tool-nya sendiri, commit, dan
   mengirim laporan terhadap Git head (opsional: sertakan screenshot yang
   di-commit).
3. Server memberi tahu chat reviewer yang terikat; reviewer membaca diff
   sebenarnya dan mengembalikan PASS dengan bukti, atau FAIL dengan perbaikan
   terskop.
4. `wait_for_review` / `wait_for_instruction` menjaga worker tetap tersedia
   tanpa panggilan model; worker hanya berhenti pada hasil eksplisit atau
   gerbang owner.

## Instalasi

Kebutuhan: Python 3.10+, Git, Node 18+ (hanya untuk membangun ulang dasbor).

```powershell
git clone https://github.com/shaarur/Claudex-MCP.git
cd Claudex-MCP
python -m pip install -r requirements.txt
python -m unittest -q test_v2 test_evidence_review test_images test_global_wait test_queue test_setup test_dashboard test_instruction_wait test_service test_notification_delivery
npm install && npx vite build   # frontend dasbor
```

Daftarkan server di MCP client Anda dengan
`claudex-mcp` → `global_server.py` (stdio). Untuk proyek baru: buka Git root,
ikat chat planner dengan `auto_bind_codex_chat` (atau `bind_codex_thread`),
lalu `create_task` dan `claim_task` sebagai worker.

## Dasbor

```powershell
python service.py start     # dikelola di 127.0.0.1:8766, membuka browser sekali
python service.py status
python service.py backup    # zip kondisi antrean
python service.py stop      # stop eksplisit adalah satu-satunya cara mematikannya
```

GET/HEAD saja, SQLite dibuka `mode=ro`, token lease disunting.
Endpoint: `/api/queue`, `/api/diff` (diff yang direview), `/api/image`
(hanya screenshot laporan yang di-commit, diverifikasi sha256) dan
`/api/tailscale` (deteksi Tailscale lokal untuk QR ponsel).

## Pantau dari ponsel (Tailscale)

Pasang [Tailscale](https://tailscale.com/download) di PC dan ponsel Anda
(akun sama), lalu klik ikon ponsel di Topbar dasbor: dia mendeteksi IP
Tailscale lokal dan menampilkan QR yang membuka `http://<ip-tailscale>:8766`
di ponsel Anda. Klien tailnet wajib membawa token yang dicetak oleh
`python service.py start`; loopback di PC tidak perlu token.

## Menggunakan dengan agent lain

Antrean ini agent-agnostic: MCP client mana pun bisa menjadi worker atau
planner — daftarkan server dan panggil `create_task` / `claim_task` /
`submit_report` / `submit_review` seperti biasa. Notifikasi chat dan
auto-binding dibangun untuk Codex Desktop melalui CLI `codex`; reviewer lain
bisa polling antrean secara manual (`get_task_status` / `get_git_diff` →
`submit_review`).

Agent yang bisa menjadi worker (syarat: MCP client stdio + tool terminal dan
edit file — tidak perlu integrasi khusus):

| Agent | Jenis | MCP |
|---|---|---|
| Claude Code (cc-haha) | CLI | pasangan referensi |
| Cline | VS Code / JetBrains / CLI | ya (stdio) |
| Roo Code | VS Code (fork Cline) | ya (stdio) |
| OpenCode | CLI | ya (stdio) |
| Cursor | IDE | ya |
| Windsurf (Cascade) | IDE | ya (stdio) |
| OpenHands | coding agent | ya |
| Warp | CLI | ya |
| GitHub Copilot agent | coding agent | ya |
| Junie · Kiro · Trae AI | IDE agents | ya (terdokumentasi) |

Satu folder Git = satu antrean task, dikerjakan bergiliran: lease lock
mengizinkan satu worker aktif per task, dan beberapa task bisa mengantre —
tapi kerjakan berurutan agar kondisinya tetap bersih.

## Skill operator (plugin Claude Code)

Pasang skill bawaan ke Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Lalu cukup ketik `/claudexmcp` (atau bilang "run claudex") — dia menanyakan
yang Anda mau dengan menu klik dan menjalankan alur yang tepat:

| Perintah | Fungsi |
|---|---|
| `/claudexmcp` | Menanyakan mode (menu chips: wait / run / discard / stop) |
| `/waitclaudexmcp` | Memulai worker dan standby untuk instruksi baru |
| `/runclaudexmcp` | Melanjutkan task yang berhenti di tengah jalan |
| `/discardclaudexmcp` | Membuang instruksi lama, lalu standby |
| `/statusclaudexmcp` | Laporan status read-only (worker, lease, verdict, dasbor) |
| `/stopclaudexmcp` | Mematikan worker & dasbor seketika |

## Model keamanan

- Server tidak pernah mengedit file proyek; worker yang melakukannya,
  melalui tool-nya sendiri.
- Penulisan terbatas pada antrean di `%LOCALAPPDATA%\cc-handoff\projects`.
- Penulisan Git: hanya baseline commit kosong di `prepare_project`
  (opt-in eksplisit).
- Reviewer hanya melihat diff yang di-commit dan screenshot terverifikasi
  sha256; tidak ada yang lain.
- Notifikasi ke thread Codex yang terikat melalui CLI `codex`; binding yang
  ambigu ditolak, tidak pernah ditebak.
- Akses klien dibatasi ke loopback dan tailnet (100.64/10) dengan token untuk
  klien tailnet; sisanya ditolak, dan Host header non-IP ditolak.

## Dokumentasi

- `CLAUDEX-HANDOVER.md` — arsitektur, peta kode, validasi, batas operasi.
- `CHAT-HANDOFF.md` — alur operasional (prompt worker, pemulihan, bukti).

## Versi

`VERSION` menyimpan versi rilis; hook pre-commit lokal menaikkan nomor patch
pada setiap commit proyek (aktifkan dengan
`git config --local core.hooksPath .githooks`). Tag `v*` otomatis menerbitkan
GitHub Release dengan pesan tag sebagai catatan.

## Lisensi

[MIT](LICENSE)
