# Claudex MCP

<p align="center">
  <img src="docs/images/dashboard-v15.jpeg" alt="Papan pemuka Claudex MCP" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a>
</p>

**Penyelaras Handoff & Ulasan AI Agent** — pelayan MCP setempat yang menghubungkan
agent kod AI anda dengan chat reviewer melalui queue tempatan yang tahan lama,
dilengkapi papan pemuka read-only secara langsung.

## Kenapa Claudex MCP wujud

Kalau anda kerja dengan AI coding agent setiap hari, anda tahu rutinnya: agent
edit kod, anda suruh dia report apa yang dia buat, anda tampal report tu ke chat
lain untuk review, reviewer jumpa masalah, anda tampal balik feedbacknya...
semuanya manual, dan semuanya bercampur dalam memori satu chat sampai context
jadi "sup".

Claudex MCP buang kerja relau tu:

- **Anda tak lagi jadi orang tengah.** Worker submit report terhadap commit Git
  yang sebenar; reviewer baca diff yang benar-benar dicommit dan jawab PASS atau
  FAIL dengan bukti. Tiada apa ditampal manual.
- **Satu memori bersih untuk satu task.** Task tinggal dalam queue tempatan,
  bukan dalam context chat. Memory session dah bertukar jadi sup? Buka chat
  baharu dalam folder yang sama, standby, dan sambung dari titik kerja terakhir.
- **Akauntabiliti sebenar.** Setiap verdict berasaskan diff yang dicommit, jejak
  audit disimpan, dan lease lock pastikan dua agent takkan edit task yang sama
  secara serentak.
- **Pantau semua di satu tempat.** Papan pemuka read-only tunjuk setiap projek,
  lock, verdict dan gerbang kelulusan — di desktop atau telefon anda.

Dibina untuk pasangan Claude Code (cc-haha) sebagai worker dan Codex Desktop
sebagai reviewer — tapi queue-nya agent-agnostic.

## Ciri-ciri

- **Task board berkriteria terkunci** — planner kunci kriteria penerimaan dan
  snapshot plan; worker claim lease dan report terhadap Git head.
- **Ulasan berbukti sebenar** — reviewer baca diff committed sebenar dan
  screenshot yang disemak sha256, kemudian pulangkan PASS / FAIL (baiki
  terskop) / NEEDS_HUMAN.
- **Papan pemuka read-only** — gambaran keseluruhan queue, lock, sejarah review
  dan projek di `127.0.0.1:8766`, layout desktop dan mobile.
- **Pantau dari telefon** — QR Tailsala satu klik, akses tailnet berkunci token.
- **Skill operator (plugin Claude Code)** — `/claudexmcp` tanya apa yang anda
  nak (menu chips), kemudian jalankan aliran betul: wait, resume, discard,
  status, stop.
- **Agent-agnostic** — berfungsi dengan mana-mana coding agent yang support MCP.

## Cara ia berfungsi

1. Planner cipta task dengan kriteria terkunci dan snapshot plan.
2. Worker claim lease, edit kod dengan tool biasa, commit, dan submit report
   terhadap Git head (pilihan: sertakan screenshot yang dicommit).
3. Pelayan maklumkan chat reviewer yang terikat; reviewer baca diff sebenar dan
   pulangkan PASS dengan bukti, atau FAIL dengan baiki terskop.
4. `wait_for_review` / `wait_for_instruction` kekalkan worker tersedia tanpa
   panggilan model; worker hanya berhenti pada hasil eksplisit atau gerbang owner.

## Pemasangan

Keperluan: Python 3.10+, Git, Node 18+ (hanya untuk bina semula dashboard).

```powershell
git clone https://github.com/shaarur/Claudex-MCP.git
cd Claudex-MCP
python -m pip install -r requirements.txt
python -m unittest -q test_v2 test_evidence_review test_images test_global_wait test_queue test_setup test_dashboard test_instruction_wait test_service test_notification_delivery
npm install && npx vite build   # frontend dashboard
```

Daftar pelayan dalam MCP client anda dengan
`claudex-mcp` → `global_server.py` (stdio). Untuk projek baharu: buka Git root,
ikat chat planner dengan `auto_bind_codex_chat` (atau `bind_codex_thread`),
kemudian `create_task` dan `claim_task` sebagai worker.

## Papan pemuka

```powershell
python service.py start     # diuruskan di 127.0.0.1:8766, buka browser sekali
python service.py status
python service.py backup    # zip keadaan queue
python service.py stop      # stop eksplisit ialah satu-satunya cara ia padam
```

GET/HEAD sahaja, SQLite dibuka `mode=ro`, token lease disunting.
Endpoint: `/api/queue`, `/api/diff` (diff yang direview), `/api/image`
(screenshot report yang dicommit sahaja, disemak sha256) dan `/api/tailscale`
(pengesanan Tailscale tempatan untuk QR telefon).

## Pantau dari telefon (Tailscale)

Pasang [Tailscale](https://tailscale.com/download) di PC dan telefon anda
(akaun sama), kemudian klik ikon telefon di Topbar dashboard: ia kesan IP
Tailscale setempat dan papar QR yang membuka `http://<ip-tailscale>:8766`
di telefon anda. Klien tailnet mesti bawa token yang dicetak oleh
`python service.py start`; loopback di PC tak perlu token.

## Guna dengan agent lain

Queue ini agent-agnostic: mana-mana MCP client boleh jadi worker atau planner —
daftar pelayan dan panggil `create_task` / `claim_task` / `submit_report` /
`submit_review` seperti biasa. Notifikasi chat dan auto-binding terbina untuk
Codex Desktop melalui CLI `codex`; reviewer lain boleh poll queue secara manual
(`get_task_status` / `get_git_diff` → `submit_review`).

Agent yang boleh jadi worker (syarat: MCP client stdio + tool terminal dan
edit fail — tiada integrasi khas diperlukan):

| Agent | Jenis | MCP |
|---|---|---|
| Claude Code (cc-haha) | CLI | pasangan rujukan |
| Cline | VS Code / JetBrains / CLI | ya (stdio) |
| Roo Code | VS Code (fork Cline) | ya (stdio) |
| OpenCode | CLI | ya (stdio) |
| Cursor | IDE | ya |
| Windsurf (Cascade) | IDE | ya (stdio) |
| OpenHands | coding agent | ya |
| Warp | CLI | ya |
| GitHub Copilot agent | coding agent | ya |
| Junie · Kiro · Trae AI | IDE agents | ya (didokumenkan) |

Satu folder Git = satu task queue, diambil secara giliran: lease lock benarkan
satu worker aktif per task, dan beberapa task boleh beratur — tapi kerjakan
secara berurutan supaya keadaan kekal bersih.

## Skill operator (plugin Claude Code)

Pasang skill terbina dalam Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Kemudian taip `/claudexmcp` sahaja (atau sebut "run claudex") — ia tanya apa
yang anda nak dengan menu boleh klik dan jalankan aliran betul:

| Arahan | Fungsi |
|---|---|
| `/claudexmcp` | Tanya mod (menu chips: wait / run / discard / stop) |
| `/waitclaudexmcp` | Mula worker dan standby untuk arahan baharu |
| `/runclaudexmcp` | Sambung task yang berhenti separuh jalan |
| `/discardclaudexmcp` | Buang arahan lama, kemudian standby |
| `/statusclaudexmcp` | Laporan status read-only (worker, lease, verdict, dashboard) |
| `/stopclaudexmcp` | Matikan worker & dashboard serta-merta |

## Model keselamatan

- Pelayan tidak pernah edit fail projek; worker yang buat, melalui tool sendiri.
- Tulisan terhad kepada queue di `%LOCALAPPDATA%\cc-handoff\projects`.
- Tulisan Git: hanya baseline commit kosong dalam `prepare_project` (opt-in eksplisit).
- Reviewer nampak diff yang dicommit dan screenshot disemak sha256; tiada lain.
- Notifikasi ke thread Codex yang terikat melalui CLI `codex`; binding yang
  kabur ditolak, tidak pernah diteka.
- Akses klien dikawal kepada loopback dan tailnet (100.64/10) dengan token
  untuk klien tailnet; lain semua ditolak, dan Host header bukan-IP ditolak.

## Dokumentasi

- `CLAUDEX-HANDOVER.md` — seni bina, peta kod, validasi, sempadan operasi.
- `CHAT-HANDOFF.md` — aliran operasi (prompt worker, pemulihan, bukti).

## Versi

`VERSION` menyimpan versi keluaran; hook pre-commit setempat naikkan nombor
patch pada setiap commit projek (aktifkan dengan
`git config --local core.hooksPath .githooks`). Tag `v*` auto-terbitkan
GitHub Release dengan mesej tag sebagai nota.

## Lesen

[MIT](LICENSE)
