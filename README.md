# Percubaan cc-haha ↔ Codex

Matlamat: cc-haha buat coding menggunakan tetapan provider sedia ada; Codex membaca perubahan sebenar dan memberi arahan pembaikan melalui MCP. Pengguna tidak perlu copy-paste hasil antara kedua-duanya.

Folder ini ialah prototaip untuk projek contoh sahaja. Ia tidak disambungkan kepada mekochat 1.7.0.

## Keputusan pengesahan

- 23 ujian automatik lulus, termasuk MCP STDIO sebenar, queue restart, claim serentak, stale lease, retry cap, snapshot berubah dan pemisahan tools worker/reviewer.
- [Percubaan AI sebenar: cc-haha coding → Codex review → PASS](trials/20261222-005943-live-58090c/RESULT.md).
- [Ujian pembaikan AI sebenar: Codex FAIL → cc-haha baiki → Codex PASS](trials/20261222-010121-live-repair-e78d6d/RESULT.md). Fail awal sengaja disediakan tanpa docstring sebagai fixture ujian; keputusan review dan pembaikan seterusnya dibuat oleh agent sebenar.
- Ujian offline turut membuktikan scan gagal → pembaikan → review FAIL → pembaikan → PASS.
- Percubaan AI pertama mendedahkan keperluan permission tool MCP dalam sesi non-interactive; tetapan invocation telah dibetulkan dan percubaan berikutnya lulus.

## Cara guna

- Buka `Jalankan Percubaan.cmd` untuk satu percubaan AI sebenar. Pastikan cc-haha sedang berjalan dan provider sedia ada berfungsi. Codex CLI menggunakan login ChatGPT sedia ada.
- Buka `Uji Tanpa AI.cmd` untuk ujian dan simulasi tanpa panggilan model.
- Setiap percubaan mencipta folder baharu di `trials/`. Baca `RESULT.md` dalam folder itu untuk keputusan dan sejarah ringkas. `result.json` menyimpan evidence review dan commit.

Percubaan AI menggunakan kuota/kos provider cc-haha dan akaun Codex. Semakan queue dan simulasi tidak memanggil model. Tiada model tertentu dipaksa oleh runner; pemilihan mengikuti runtime masing-masing. Kos tepat bergantung pada provider dan akaun, bukan dianggarkan oleh prototaip ini.

## Apa yang sudah dibina

1. cc-haha mengambil satu tugas dari MCP, mengubah `greeting.py`, kemudian menyerahkan hasil.
2. Server membuat checkpoint Git dan menjalankan lima semakan tingkah laku serta pemeriksaan sintaks terhad. Agent tidak boleh mereka keputusan scan.
3. Jika scan lulus, controller memanggil Codex. Codex membaca fail pada commit sebenar, diff dan kriteria penerimaan.
4. Codex menghantar PASS atau arahan pembaikan. FAIL kembali kepada cc-haha secara automatik. Had: dua pembaikan selepas cubaan asal.
5. Queue menyimpan status, versi report, lease dan sejarah. Tugas yang sudah selesai tidak memanggil model lagi.

SQLite WAL digunakan untuk state. MCP menggunakan STDIO, tanpa port rangkaian. Worker dan reviewer mendapat set tools yang berbeza. Codex tiada tool MCP untuk mengubah kod. Kebenaran tool reviewer hanya diberikan pada invocation percubaan; tetapan global aplikasi tidak diubah.

## Batas percubaan

- Projek contoh hanya satu fungsi greeting. Penulisan hanya kepada `greeting.py` melalui MCP. Ini sengaja kecil supaya sambungan boleh dibuktikan dahulu.
- Adapter scan menggunakan subset Python yang terhad, bukan pelaksana ujian generik untuk projek sebenar.
- Satu tugas berjalan pada satu masa. Sokongan 2–3 kerja perlu queue/worktree berasingan sebelum penggunaan sebenar; jangan jalankan dua writer pada folder sama.
- Integrasi menggunakan CLI yang dibekalkan cc-haha dan Codex CLI. Ia tidak menaip ke chat GUI atau mengawal sesi desktop sedia ada. cc-haha perlu kekal terbuka jika CLI menggunakan proxy lokal aplikasi.
- Belum memasang jadual 15 minit, toast Windows atau sambungan global MCP. `tick` disediakan sebagai entry point untuk scheduler kemudian.
- Lease 5 minit diperbaharui controller setiap 20 saat; satu invocation dihadkan kira-kira 4 minit. Reviewer yang crash boleh diambil semula secara terhad. Writer yang hilang lease berhenti pada NEEDS_HUMAN supaya writer kedua tidak dimulakan secara senyap.
- Laluan kelulusan manusia ada pada queue dan diuji, tetapi projek greeting ini tiada protected paths. Mapping protected paths, skop mekochat, checks sebenar dan recovery manusia untuk projek tersebut masih perlu disediakan.
- Local tools bukan sandbox terhadap pengguna/proses yang sengaja mengubah database atau fail secara langsung. Jangan anggap ini pengasingan keselamatan untuk kod tidak dipercayai.
- Log runtime disimpan setempat untuk diagnosis. Jangan berkongsi log mentah tanpa semakan; gunakan `RESULT.md` atau `result.json`.

## Arahan terminal

Jalankan dari folder ini:

```powershell
python -m unittest -v
python trial.py demo
python trial.py live
python trial.py status --trial "C:\path\to\trial"
python trial.py tick --trial "C:\path\to\trial"
```

`tick` hanya membuat satu handoff yang diperlukan. Ia keluar tanpa panggilan model jika tiada tugas yang sedia. Status NEEDS_HUMAN tidak diulang secara automatik. Untuk percubaan baharu selepas pembetulan setup, jalankan `live` tanpa `--trial`; folder lama dikekalkan.

Python 3.13, Git dan `mcp==1.29.0` telah tersedia pada komputer semasa. `requirements.txt` merekod versi SDK yang diuji. Launcher mencari pemasangan cc-haha standard Windows dan `codex` pada PATH.

## Rujukan

- [Tetapan MCP dan terminal cc-haha](https://cchaha.ai/en/desktop/settings/)
- [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)
- [Konfigurasi MCP Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
- [MCP Python SDK v1.29.0](https://github.com/modelcontextprotocol/python-sdk/tree/v1.29.0)
