"""Update the Claudex Mcp entry in Claude's user configuration; preserve a backup."""
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

config = Path.home() / '.claude.json'
data = json.loads(config.read_text(encoding='utf-8')) if config.exists() else {}
entry = {'command': sys.executable, 'args': ['-X', 'utf8', str(Path(__file__).with_name('global_server.py').resolve())]}
servers = data.setdefault('mcpServers', {})
if 'claudex-mcp' in servers and servers['claudex-mcp'] != entry:
    raise SystemExit('Existing Claudex Mcp points elsewhere; refusing to replace it')
if servers.get('claudex-mcp') == entry and 'handoff' not in servers:
    print('Claudex Mcp already configured globally')
else:
    if config.exists():
        backup = config.with_name(config.name + '.handoff-backup-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        shutil.copy2(config, backup)
        print('Backup:', backup)
    if 'handoff' in servers and servers['handoff'] != entry:
        raise SystemExit('Existing handoff points elsewhere; refusing to replace it')
    servers.pop('handoff', None)
    servers['claudex-mcp'] = entry
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=config.parent, delete=False) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
        temp = f.name
    os.replace(temp, config)
    print('Claudex Mcp configured globally')
