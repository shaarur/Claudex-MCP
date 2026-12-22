"""Run an isolated HTML task with cc-haha coding and Codex reviewing."""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import global_server as g

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / ('html-demo-' + uuid.uuid4().hex[:8])
TASK = 'simple-html-1'
CRITERIA = ['index.html is a valid standalone HTML document with a title and language',
            'Page has a heading and short welcome message',
            'Page has responsive styling and works without external resources']
PROMPT = ('Create index.html only. Make a simple, attractive responsive welcome page in Malay '
          'for a personal project. Include a title, lang attribute, heading and short welcome message. '
          'Use inline CSS and no external resources.')


def run(args, cwd, prompt=None, timeout=240):
    return subprocess.run(args, cwd=cwd, input=prompt, text=True, encoding='utf-8', errors='replace',
                          capture_output=True, timeout=timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)


def main():
    ROOT.mkdir()
    repo = ROOT / 'site'
    repo.mkdir()
    for args in [('init', '-q'), ('config', 'user.name', 'HTML Handoff Trial'),
                 ('config', 'user.email', 'trial@localhost'), ('config', 'core.autocrlf', 'false')]:
        g.git(repo, *args)
    (repo / 'README.md').write_text('# HTML trial\n', encoding='utf-8')
    g.git(repo, 'add', 'README.md')
    g.git(repo, '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=NUL', 'commit', '-qm', 'Initialize trial')
    path = str(repo)
    g.create_task(path, TASK, PROMPT, CRITERIA)
    sidecar = Path(os.environ['LOCALAPPDATA']) / 'Programs/Claude Code Haha/resources/app.asar.unpacked/src-tauri/binaries/claude-sidecar-x86_64-pc-windows-msvc.exe'
    codex = shutil.which('codex')
    if not sidecar.is_file() or not codex:
        raise RuntimeError('cc-haha sidecar or Codex CLI missing')
    config = ROOT / 'review-mcp.json'
    config.write_text(json.dumps({'command': sys.executable, 'args': ['-X', 'utf8', str(HERE / 'global_server.py')]}), encoding='utf-8')
    for attempt in range(3):
        w = g.claim_task(path, TASK, 'worker', 'cc-haha-controller')
        if not w:
            raise RuntimeError('Worker claim unavailable')
        instruction = ('Work only in the current disposable Git project. Create or edit index.html only. '
                       'Do not commit. Do not use other tools or delegate. Task: ' + w['next_prompt'] +
                       '\nAcceptance criteria: ' + json.dumps(CRITERIA, ensure_ascii=False))
        print('cc-haha coding', flush=True)
        result = run([str(sidecar), 'cli', '--app-root', str(sidecar.parent), '-p', '--tools', 'Read,Write,Edit',
                      '--allowedTools', 'Read,Write,Edit', '--permission-mode', 'dontAsk', '--disable-slash-commands',
                      '--no-computer-use', '--no-chrome', '--no-session-persistence', '--output-format', 'json'], repo, instruction)
        (ROOT / f'worker-{attempt}.log').write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
        if result.returncode or not (repo / 'index.html').is_file():
            raise RuntimeError('cc-haha did not create index.html; inspect local worker log')
        changed = g.git(repo, 'status', '--porcelain', '--untracked-files=all').splitlines()
        if any(line[3:] != 'index.html' for line in changed):
            raise RuntimeError('Unexpected project changes; stopping')
        if changed:
            g.git(repo, 'add', '--', 'index.html')
            g.git(repo, '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=NUL', 'commit', '-qm', 'Implement welcome page')
        head = g.git(repo, 'rev-parse', 'HEAD').strip()
        g.submit_report(path, TASK, w['lease_token'], uuid.uuid4().hex, head, 'HTML welcome page', 'Git scope and snapshot checked')
        print('Codex reviewing', flush=True)
        prompt = ('Review the HTML task using handoff MCP. Project path ' + path + ', task ID ' + TASK + '. '
                  'Call claim_task as reviewer, then get_git_diff with its lease token. Inspect the actual diff '
                  'against every criterion. Submit PASS with evidence keyed by each exact criterion, or FAIL '
                  'with a concrete repair next_prompt. Stop after submit_review. Do not edit files or delegate.')
        cmd = [codex, 'exec', '--ignore-user-config', '--ephemeral', '--sandbox', 'read-only', '-C', path,
               '-c', 'mcp_servers.handoff.command=' + json.dumps(sys.executable),
               '-c', 'mcp_servers.handoff.args=' + json.dumps(['-X', 'utf8', str(HERE / 'global_server.py')]),
               '-c', 'mcp_servers.handoff.required=true', '-c', 'mcp_servers.handoff.default_tools_approval_mode="approve"',
               '-c', 'mcp_servers.handoff.enabled_tools=["claim_task","get_git_diff","submit_review","get_task_status"]', '-']
        result = run(cmd, repo, prompt)
        (ROOT / f'reviewer-{attempt}.log').write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
        status = g.get_task_status(path, TASK)
        print(status['status'], flush=True)
        if status['status'] == 'PASSED':
            (ROOT / 'RESULT.json').write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
            print('HTML:', repo / 'index.html', flush=True)
            return
        if status['status'] != 'INSTRUCTION_READY':
            raise RuntimeError('Review did not complete; inspect local reviewer log')
    raise RuntimeError('Retry limit reached')


if __name__ == '__main__':
    main()
