"""Rename the installed handoff MCP entries without changing their commands."""
import json
import os
import shutil
import tempfile
import tomllib
from datetime import datetime
from pathlib import Path

home = Path.home()
claude = home / '.claude.json'
codex = home / '.codex' / 'config.toml'
server = Path(__file__).with_name('global_server.py').resolve()
originals = {p: p.read_bytes() for p in (claude, codex)}
data = json.loads(originals[claude].decode('utf-8'))
servers = data['mcpServers']
config = tomllib.loads(originals[codex].decode('utf-8'))['mcp_servers']

for entries in (servers, config):
    old = entries.get('handoff')
    if old is None:
        if 'claudex-mcp' not in entries:
            raise SystemExit('Neither MCP entry exists')
        old = entries['claudex-mcp']
    if 'claudex-mcp' in entries and entries['claudex-mcp'] != old:
        raise SystemExit('Conflicting Claudex Mcp configuration')
    if not any(Path(arg).resolve() == server for arg in old.get('args', []) if arg.endswith('.py')):
        raise SystemExit('MCP entry points to a different server')

if 'handoff' in servers:
    servers['claudex-mcp'] = servers.pop('handoff')
claude_new = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
codex_new = originals[codex].replace(b'[mcp_servers.handoff]', b'[mcp_servers.claudex-mcp]', 1)
tomllib.loads(codex_new.decode('utf-8'))
updates = {claude: claude_new, codex: codex_new}
stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
for path, content in updates.items():
    if content == originals[path]:
        continue
    if path.read_bytes() != originals[path]:
        raise SystemExit('Configuration changed during migration')
    backup = path.with_name(path.name + '.claudex-backup-' + stamp)
    shutil.copy2(path, backup)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(content)
        temp = f.name
    os.replace(temp, path)
    print('Updated:', path, 'Backup:', backup)
