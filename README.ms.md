# Claudex MCP

**Penyelaras Handoff & Semakan AI Agent**

<p align="center"><img src="docs/images/promo-hero.jpeg" alt="Claudex MCP v1.6.0 — planner, reviewer dan coding worker bersambung melalui giliran tugasan setempat" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

Rancang · Kod · Semak · Ulang. Claudex MCP menyelaraskan seorang planner/reviewer dan seorang coding worker melalui giliran tugasan setempat yang kekal. Owner beri rancangan sekali, ikuti kemajuan dalam dashboard secara langsung, dan turun tangan hanya apabila keputusan diperlukan.

## Kenapa Claudex MCP wujud

Satu chat AI yang menulis kod dan kemudian menilai kerjanya sendiri ialah gelung yang lemah: konteks yang sama yang menghasilkan bug juga yang menentukan sama ada ia lulus. Memisahkan kerja kepada dua agent menyelesaikannya, tetapi handoff antara chat rapuh — rancangan tersalin, commit hilang, semakan yang senyap-senyap tidak pernah berlaku.

Claudex MCP wujud untuk menjadikan pemisahan itu kekal:

- **Asingkan pelaksana daripada penilai.** Agent yang menulis kod bukan agent yang meluluskannya.
- **Bekukan rancangan sebelum kerja bermula.** Kriteria penerimaan dikunci semasa tugasan dicipta, jadi skop tidak boleh tersasar di tengah jalan.
- **Semak kerja yang di-commit, bukan dakwaan chat.** Reviewer memeriksa diff Git sebenar dan bukti yang dilampirkan.
- **Kekal selepas restart.** Keadaan giliran, lease dan ledger rancangan disimpan di cakera. Klien ditutup tidak bermakna projek hilang.
- **Kekalkan kawalan manusia.** Owner meluluskan rancangan dan menjawab keputusan; agent menunggu dan tidak meneka.

## Agent yang disokong

Mana-mana klien agent yang boleh mendaftarkan **server MCP stdio setempat** boleh menyertai projek sebagai planner/reviewer atau coding worker. ID agent di bawah ialah nilai yang dihantar ke `configure_agents`:

| Agent | ID Agent | Peranan biasa |
| --- | --- | --- |
| Claude Code | `claude-code` | Planner/reviewer atau coding worker |
| Codex | `codex` | Planner/reviewer (notifikasi push) atau coding worker |
| GitHub Copilot CLI | `copilot-cli` | Coding worker |
| Cursor | `cursor` | Planner/reviewer atau coding worker |
| OpenCode | `opencode` | Coding worker |

<p align="center"><img src="docs/images/promo-roles.jpeg" alt="Coding worker Claude Code dan chat reviewer Codex bertukar submit_report dan submit_review melalui server Claudex MCP" width="100%"></p>

Kedua-dua peranan boleh menggunakan agent yang sama atau berbeza pada komputer dan profil pengguna yang sama. Lihat [Sokongan agent dan sesi](docs/AGENT-SUPPORT.md) untuk nota setiap klien.

## Aliran kerja

<p align="center"><img src="docs/images/promo-workflow.jpeg" alt="Owner, reviewer, server dan coding agent dengan hasil PASSED, SEND REPORT, FAIL dan NEEDS_HUMAN" width="100%"></p>

```text
Rancangan dan keputusan owner
             ↓
Planner/reviewer → tugasan dengan kriteria tetap
             ↓
Coding worker → commit Git + laporan + bukti
             ↓
Planner/reviewer → PASS / FAIL / keputusan owner
             ↓
Dashboard + laporan owner; worker tunggu tugasan baharu
```

- **PASSED** — kerja yang di-commit memenuhi setiap kriteria; tugasan diluluskan.
- **SEND REPORT** — worker commit, lampirkan bukti dan hantar untuk semakan.
- **FAIL** — reviewer pulangkan arahan pembaikan khusus; worker baiki dan hantar semula.
- **NEEDS_HUMAN** — reviewer menaikkan keputusan kepada owner dan tidak meneka.

Reviewer boleh melihat screenshot PNG/JPEG yang sudah di-commit. Bukti MP4, WebM, PDF dan TXT disertakan sebagai laluan fail dalam Git; reviewer perlu membukanya dengan tool yang sesuai sebelum mengatakan bahan itu telah disemak. Hanya reviewer Codex yang diikat pada chat boleh menerima notifikasi push; klien lain memeriksa giliran tugasan. Standby tidak dapat mengekalkan aplikasi agent yang sudah keluar. Selepas sambung semula, semak giliran tugasan dan keadaan Git; lease worker yang tamat memerlukan pengesahan owner sebelum diambil alih.

## Fungsi utama

- **Dua peranan yang jelas.** Seorang planner/reviewer dan seorang coding worker bagi setiap projek Git, setiap satu pada mana-mana agent yang disokong.
- **Rancangan yang tersimpan.** Rancangan dan keputusan owner direkod bersama sumbernya; setiap tugasan membekukan kriteria dan salinan rancangannya sendiri.
- **Semakan berdasarkan bukti.** Worker commit dan hantar laporan; reviewer semak diff commit dan bukti, kemudian beri PASS, FAIL dengan arahan pembaikan khusus, atau minta keputusan owner.
- **Dashboard mudah difahami.** Paparan Simple untuk kemajuan dan keputusan, Advanced untuk butiran teknikal. ID pendek seperti `MEKO-PHASE-1-A7K2`.
- **Standby dan pemulihan.** Giliran tugasan kekal walaupun klien tertutup; worker yang bersambung menunggu tugasan atau review tanpa panggilan model berulang.

## Mula guna

**Keperluan:** Git, Python 3.10+ dan dua sesi agent yang menyokong MCP setempat. Node.js 20.19+ atau 22.12+ hanya diperlukan untuk membina semula dashboard.

1. Pasang server:

   ```powershell
   git clone https://github.com/shaarur/Claudex-MCP.git
   cd Claudex-MCP
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Dalam **kedua-dua** klien agent pilihan, daftarkan server MCP **stdio** bernama `claudex-mcp`. Tetapkan command kepada laluan mutlak `<Claudex-MCP>\.venv\Scripts\python.exe` dan argument kepada laluan mutlak `<Claudex-MCP>\global_server.py`. Gunakan komputer, profil pengguna dan persekitaran Python yang sama untuk kedua-dua klien. Ganti `<Claudex-MCP>` dengan laluan sebenar repo ini. Di macOS/Linux, gunakan `<Claudex-MCP>/.venv/bin/python`.

3. Buka **akar Git projek yang hendak dikerjakan** dalam kedua-dua sesi. Sertakan laluan mutlak projek itu dalam setiap panggilan MCP. Planner/reviewer panggil `handoff_preflight`, kemudian `configure_agents` dengan ID agent pilihan, rancangan penuh yang dipersetujui owner dan sumbernya. Semak rekod dengan `get_plan_ledger`.

4. Planner cipta tugasan melalui `create_planned_task` (arahan, kriteria penerimaan dan fasa). Worker panggil `wait_for_task`, claim tugasan, tulis kod, commit, semak `report_preflight` dan panggil `submit_report`. Reviewer panggil `wait_for_review_task`, claim semakan, periksa `get_git_diff` dan bukti, kemudian panggil `submit_review`. Jika FAIL, worker baiki ikut arahan dan hantar semula. Jika PASS, worker kembali standby.

5. Lihat dashboard di [http://127.0.0.1:8766](http://127.0.0.1:8766). Ia bermula apabila server MCP bersambung. Untuk jalankan secara berasingan, guna `python service.py start`; semak dengan `python service.py status` dan hentikan dengan `python service.py stop`. Owner boleh jawab soalan tertunda dalam dashboard. `get_owner_report` menyediakan laporan kemajuan yang mudah dibaca serta laluan imej atau fail.

## Plugin Claude Code

Plugin dalam repo ini menambah skill worker dan reviewer serta menu onboarding interaktif. Jalankan dalam Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

<p align="center"><img src="docs/images/promo-before-after.jpeg" alt="Menu AskUserQuestion plugin Claudex MCP dengan pilihan worker, reviewer, status dan standby" width="100%"></p>

Selepas itu guna `/claudexmcp` untuk worker atau `/reviewclaudexmcp` untuk reviewer. Daftarkan server MCP secara berasingan seperti langkah di atas.

## Dashboard

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Dashboard Claudex MCP v1.6.0" width="100%"></p>

Tugasan menggunakan ID ringkas seperti `MEKO-PHASE-1-A7K2`. Paparan Simple menunjukkan projek, kemajuan, tugasan siap dan keputusan; Advanced memaparkan lease, cubaan semula dan butiran teknikal.

## Lokasi data

Data tugasan dan rancangan disimpan setempat di `%LOCALAPPDATA%\cc-handoff\projects` pada Windows. Jangan commit keadaan runtime, cache atau konfigurasi setempat.

## Keluaran dan rujukan

- [Changelog v1.6.0](CHANGELOG.md)
- [Sokongan agent dan sesi](docs/AGENT-SUPPORT.md)
- [Skop v1.6.0 yang diluluskan owner](docs/OWNER-PLAN-1.6.md)
- [Lesen MIT](LICENSE)
