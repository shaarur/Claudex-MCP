# Claudex MCP

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Dashboard Claudex MCP v1.6.0" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

**Rancang · Kod · Semak · Ulang.** Claudex MCP menyelaraskan seorang planner/reviewer dan seorang coding worker melalui giliran tugasan setempat yang kekal. Owner beri rancangan sekali, ikuti kemajuan secara langsung dalam dashboard, dan buat keputusan apabila diperlukan.

## Fungsi utama

- **Dua peranan untuk setiap projek Git.** Pilih planner/reviewer dan coding worker daripada Claude Code, Codex, GitHub Copilot CLI, Cursor atau OpenCode melalui sambungan MCP setempat.
- **Rancangan yang tersimpan.** Rekod semua rancangan dan keputusan owner bersama sumbernya. Setiap tugasan menyimpan kriteria penerimaan dan salinan rancangan ketika tugasan dibuat.
- **Semakan berdasarkan bukti.** Worker commit kod dan hantar laporan. Reviewer semak diff commit serta bukti yang tersedia, kemudian beri PASS, FAIL dengan arahan pembaikan khusus, atau minta keputusan owner.
- **Dashboard mudah difahami.** Paparan Simple menunjukkan projek, kemajuan, tugasan siap dan keputusan yang ditunggu. Advanced memaparkan butiran teknikal. ID ringkas seperti `MEKO-PHASE-1-A7K2`.
- **Standby dan sambung semula.** Giliran tugasan kekal walaupun klien tertutup. Worker yang masih bersambung boleh menunggu tugasan atau review tanpa panggilan model berulang.

## Mula guna

**Keperluan:** Git, Python 3.10+ dan dua sesi agent yang menyokong MCP setempat. Node.js 20.19+ atau 22.12+ hanya diperlukan untuk membina semula dashboard.

1. Pasang server:

   ```powershell
   git clone https://github.com/shaarur/Claudex-MCP.git
   cd Claudex-MCP
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Dalam **kedua-dua** klien agent, daftarkan server MCP jenis **stdio** bernama `claudex-mcp`. Tetapkan command kepada laluan mutlak `<Claudex-MCP>\.venv\Scripts\python.exe` dan argument kepada `<Claudex-MCP>\global_server.py`. Ganti `<Claudex-MCP>` dengan laluan sebenar repo ini. Kedua-dua klien mesti menggunakan komputer, profil pengguna dan persekitaran Python yang sama. Di macOS/Linux, gunakan `<Claudex-MCP>/.venv/bin/python`.

3. Buka **akar Git projek yang hendak dikerjakan** dalam kedua-dua sesi. Sertakan laluan mutlak projek itu dalam setiap panggilan MCP. Planner/reviewer panggil `handoff_preflight`, kemudian `configure_agents` dengan ID agent pilihan (`claude-code`, `codex`, `copilot-cli`, `cursor` atau `opencode`), rancangan penuh yang dipersetujui owner dan sumbernya. Semak rekod dengan `get_plan_ledger`.

4. Planner cipta tugasan melalui `create_planned_task` dengan arahan, kriteria penerimaan dan fasa. Worker panggil `wait_for_task`, claim tugasan, tulis kod, commit, semak `report_preflight` dan panggil `submit_report`. Reviewer panggil `wait_for_review_task`, claim semakan, periksa `get_git_diff` dan bukti, kemudian panggil `submit_review`. Jika FAIL, worker baiki ikut arahan dan hantar semula. Jika PASS, worker kembali standby.

5. Lihat dashboard di [http://127.0.0.1:8766](http://127.0.0.1:8766). Ia bermula apabila server MCP bersambung. Untuk jalankan secara berasingan, guna `python service.py start`; semak dengan `python service.py status` dan hentikan dengan `python service.py stop`. Owner boleh jawab soalan tertunda dalam dashboard. `get_owner_report` menyediakan laporan kemajuan yang mudah dibaca serta laluan imej atau fail.

Plugin Claude Code dalam repo ini menyediakan skill worker dan reviewer. Jalankan dalam Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Selepas itu guna `/claudexmcp` untuk worker atau `/reviewclaudexmcp` untuk reviewer. Daftarkan server MCP secara berasingan seperti langkah di atas.

## Aliran kerja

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

Reviewer boleh melihat screenshot PNG/JPEG yang sudah di-commit. Bukti MP4, WebM, PDF dan TXT disertakan sebagai laluan fail dalam Git; reviewer perlu membukanya dengan tool yang sesuai sebelum mengatakan bahan itu telah disemak. Hanya reviewer Codex yang diikat pada chat boleh menerima notifikasi push; klien lain memeriksa giliran tugasan. Standby tidak dapat mengekalkan aplikasi agent yang sudah keluar. Selepas sambung semula, semak giliran tugasan dan keadaan Git; lease worker yang tamat memerlukan pengesahan owner sebelum diambil alih.

Data tugasan dan rancangan disimpan setempat di `%LOCALAPPDATA%\cc-handoff\projects` pada Windows. Jangan commit database runtime, cache atau konfigurasi setempat.

## Keluaran dan rujukan

- [Changelog v1.6.0](CHANGELOG.md)
- [Sokongan agent dan sesi](docs/AGENT-SUPPORT.md)
- [Skop v1.6.0 yang diluluskan owner](docs/OWNER-PLAN-1.6.md)
- [Lesen MIT](LICENSE)
