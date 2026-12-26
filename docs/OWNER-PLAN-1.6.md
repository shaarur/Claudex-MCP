# Skop owner Claudex MCP 1.6.0

Dokumen ini merangkum keputusan owner sepanjang perbincangan reka bentuk 1.6.0.
Ia menjadi rujukan semasa menulis plan projek dan kriteria task. Keputusan
owner yang baharu perlu ditambah dengan sumber perbincangannya; jangan
menggugurkan keputusan lama tanpa arahan owner.

## Tujuan

- Satu planner + reviewer dan satu coding worker bagi setiap projek. Owner
  memberi arahan serta idea; kedua-dua agent berkongsi queue dan plan yang
  direkod tanpa owner menyalin prompt atau report antara chat.
- Mulakan dengan lima client yang ramai guna: Claude Code, Codex, GitHub
  Copilot CLI, Cursor tempatan dan OpenCode. Kedua-dua peranan boleh dipilih
  daripada client tersebut; setiap peranan perlu berada dalam sesi berasingan.
- Worker membuat kod mengikut skop, menghantar report, membaiki apabila FAIL,
  dan kembali standby selepas PASS. Reviewer memutuskan PASS/FAIL sendiri
  berdasarkan kriteria dan bukti. Keputusan luar skop atau perubahan penting
  diminta daripada owner, bukan direka oleh agent.
- Plan perlu merangkumi semua arahan, perbincangan, idea dan keputusan owner.
  Plan dan keputusan baharu mesti kekal selepas restart; setiap task menyimpan
  snapshot kriteria dan plan semasa task dibuat.

## Bukti dan laporan

- Reviewer perlu boleh menyemak kod, imej/screenshot, video dan bahan lain
  apabila tool yang sesuai tersedia. Jika sumber berada di luar client,
  reviewer boleh memasang atau menyambung MCP tambahan yang diperlukan.
  Kegagalan membuka bahan mesti dilaporkan; jangan mendakwa ia telah disemak.
- Report antara agent boleh teknikal. Report kepada owner perlu teratur,
  terperinci tetapi mudah difahami: arahan asal, progres, hasil semakan,
  keputusan, langkah seterusnya dan bukti visual. Paparkan screenshot apabila
  boleh; jika tidak, beri laluan atau pautan fail yang tepat.
- Keputusan reviewer dan arahan pembaikan sampai kepada worker melalui queue;
  owner boleh melihat progres dalam dashboard dan `get_owner_report`.

## Dashboard dan operator

- Kekalkan rupa dashboard asal. Tunjukkan secara live projek mana sedang
  coding, menunggu review, perlu keputusan owner atau sudah lengkap.
- Simple ialah paparan lalai untuk owner baru; Advanced pilihan untuk butiran
  teknikal. Hindari ID panjang pada paparan utama. Task baharu guna format
  `<PROJEK>-PHASE-<N>-<4 AKSARA>`, contohnya `MEKO-PHASE-1-A7K2`.
- Plugin perlu menyenaraikan task, membenarkan owner memilih ID untuk padam,
  meminta pengesahan, memberitahu hasil padam, lalu kembali standby.
- Gunakan `AskUserQuestion` jika tersedia, tool pertanyaan setara jika ada,
  atau pilihan bernombor dalam chat. Diam bukan persetujuan.
- Ruang keputusan dashboard membolehkan owner menjawab soalan tertunda terus.
  Jawapan masuk ke queue dan plan berversi. Status kesihatan agent menunjukkan
  signal terakhir, lease tamat dan pemulihan yang diperlukan tanpa mendakwa
  aplikasi luaran pasti masih berjalan.

## Had yang perlu kelihatan

- Queue, plan dan report 1.6.0 kekal selepas client berhenti. Panggilan standby
  boleh menunggu tanpa model call ketika sesi client masih terbuka. Ia tidak
  boleh mengekalkan proses GUI/CLI yang sudah keluar atau memulihkan sesi model
  yang ditamatkan. Tiada launcher automatik yang telah disahkan untuk lima
  client. Lease worker tamat memerlukan pengesahan owner bahawa proses lama
  sudah berhenti sebelum worker lain mengambil alih.
- Hanya reviewer Codex mempunyai notifikasi push ke chat terikat. Client lain
  menggunakan polling queue. Pemasangan MCP tambahan dibuat melalui client,
  bukan oleh server Claudex. Video/PDF dilampirkan sebagai path fail Git;
  kandungannya mesti dibuka oleh tool reviewer yang sesuai.
- `get_owner_report` dan dashboard menyediakan report untuk owner; penghantaran
  push automatik ke setiap platform chat owner belum tersedia. Pengimportan
  seluruh sejarah chat daripada kelima-lima client juga belum tersedia;
  planner perlu merekod plan lengkap melalui `configure_agents` dan
  `append_plan_decision`.
