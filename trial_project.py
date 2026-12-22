"""Disposable greeting project. This adapter deliberately cannot target a real app."""
import ast
import json
import subprocess
from pathlib import Path

from queue_core import Queue, QueueError

CRITERIA = ['Trim surrounding whitespace and greet a name',
            'Use friend for empty or whitespace-only names',
            'Preserve Unicode names', 'Include a concise function docstring']
PROMPT = ('Edit greeting.py only. Implement greet(name) for string inputs: trim surrounding '
          'whitespace, return Hello, <name>!; use friend when the trimmed name is empty. '
          'Preserve Unicode. Add a concise function docstring. Use a small pure function, '
          'local variables, str.strip(), conditionals and an f-string; no imports or other functions.')
GOOD_SOURCE = '''def greet(name):
    """Greet a trimmed name, using friend when it is blank."""
    clean = name.strip()
    return f"Hello, {clean if clean else 'friend'}!"
'''


class Trial:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        config = json.loads((self.root / 'trial.json').read_text(encoding='utf-8'))
        if config.get('kind') != 'greeting-handoff-trial-v1':
            raise QueueError('Not a disposable trial')
        self.repo = self.root / 'project'
        if self.repo.resolve() != self.repo or (self.repo / 'greeting.py').resolve() != self.repo / 'greeting.py':
            raise QueueError('Linked project or file is not supported')
        self.base = config['base_commit']
        self.queue = Queue(self.root / 'queue.db')

    @classmethod
    def create(cls, root):
        root = Path(root).resolve()
        if root.exists():
            raise QueueError('Refusing to overwrite an existing trial directory')
        repo = root / 'project'
        repo.mkdir(parents=True)
        (repo / 'greeting.py').write_text('def greet(name):\n    return "TODO"\n', encoding='utf-8')
        (repo / '.gitignore').write_text('__pycache__/\n', encoding='utf-8')
        def git(*args):
            return cls.git_at(repo, *args)
        git('init', '-q')
        git('config', 'user.name', 'Handoff Trial')
        git('config', 'user.email', 'trial@localhost')
        git('config', 'core.autocrlf', 'false')
        git('add', '--', 'greeting.py', '.gitignore')
        git('commit', '-qm', 'Initial disposable trial')
        (root / 'trial.json').write_text(json.dumps({'kind': 'greeting-handoff-trial-v1',
                                                    'base_commit': git('rev-parse', 'HEAD').strip()}, indent=2), encoding='utf-8')
        trial = cls(root)
        trial.queue.create('greeting-v1', PROMPT, CRITERIA)
        return trial

    @staticmethod
    def git_at(repo, *args):
        result = subprocess.run(['git', '-c', 'core.hooksPath=NUL', '-c', 'commit.gpgsign=false',
                                 '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=20)
        if result.returncode:
            raise QueueError('Git failed: ' + result.stderr[:1000])
        return result.stdout

    def git(self, *args):
        return self.git_at(self.repo, *args)

    def write(self, token, path, content):
        if path != 'greeting.py' or len(content.encode('utf-8')) > 12000:
            raise QueueError('Only greeting.py, at most 12 KB, is allowed')
        def action(_):
            target = self.repo / 'greeting.py'
            if target.resolve() != target:
                raise QueueError('Linked file rejected')
            target.write_text(content, encoding='utf-8')
            return {'written': 'greeting.py', 'bytes': len(content.encode('utf-8'))}
        return self.queue.with_lease(token, 'IN_PROGRESS', action)

    @staticmethod
    def scan(source):
        """Validate a tiny expression-only language before evaluating trusted test cases.

        shortcut: this is specific to the greeting trial; use sandboxed project checks
        in a separately reviewed adapter before connecting a real repository.
        """
        try:
            tree = ast.parse(source)
            permitted = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Expr,
                         ast.Constant, ast.Assign, ast.Name, ast.Load, ast.Store, ast.Return,
                         ast.If, ast.IfExp, ast.Compare, ast.Eq, ast.NotEq, ast.BoolOp,
                         ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.JoinedStr,
                         ast.FormattedValue, ast.Call, ast.Attribute)
            nodes = list(ast.walk(tree))
            if len(nodes) > 200 or any(not isinstance(n, permitted) for n in nodes):
                raise ValueError('Trial supports only a small pure greeting function; no imports or loops')
            if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
                raise ValueError('Exactly one function is required')
            fn = tree.body[0]
            if (fn.name != 'greet' or len([n for n in nodes if isinstance(n, ast.FunctionDef)]) != 1
                    or [a.arg for a in fn.args.args] != ['name'] or fn.args.defaults
                    or fn.args.posonlyargs or fn.args.kwonlyargs or fn.args.vararg or fn.args.kwarg
                    or fn.decorator_list or fn.returns or fn.args.args[0].annotation or fn.type_params):
                raise ValueError('Use def greet(name) without annotations, defaults or decorators')
            for n in nodes:
                if isinstance(n, ast.Attribute) and (n.attr != 'strip' or not isinstance(n.value, ast.Name)):
                    raise ValueError('Only local-string .strip() is allowed')
                if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Attribute)
                                                or n.func.attr != 'strip' or n.args or n.keywords):
                    raise ValueError('Only .strip() calls without arguments are allowed')
                if isinstance(n, ast.FormattedValue) and n.format_spec is not None:
                    raise ValueError('Format specifications are not needed in this trial')
            namespace = {'__builtins__': {}}
            exec(compile(tree, '<trial-greeting>', 'exec'), namespace)
            cases = [('Ada', 'Hello, Ada!'), ('  Ada  ', 'Hello, Ada!'), ('', 'Hello, friend!'),
                     (' \t\n ', 'Hello, friend!'), (' 李雷 ', 'Hello, 李雷!')]
            for name, expected in cases:
                actual = namespace['greet'](name)
                if actual != expected:
                    raise ValueError(f'Input {name!r}: expected {expected!r}, got {actual!r}')
            return {'passed': True, 'checks': ['restricted Python syntax', '5 independent behavior cases'], 'errors': ''}
        except Exception as exc:
            return {'passed': False, 'checks': ['syntax and behavior gate'], 'errors': str(exc)[:2000]}

    def checkpoint(self):
        changes = self.git('status', '--porcelain', '--untracked-files=all').splitlines()
        if any(line[3:] != 'greeting.py' for line in changes):
            raise QueueError('Scope violation: only greeting.py may change')
        if changes:
            self.git('add', '--', 'greeting.py')
            self.git('commit', '-qm', 'Trial worker checkpoint')
        head = self.git('rev-parse', 'HEAD').strip()
        files = self.git('diff', '--name-only', self.base, head, '--').splitlines()
        if any(f != 'greeting.py' for f in files):
            raise QueueError('Committed scope violation')
        source = self.git('show', head + ':greeting.py')
        scan = self.scan(source)
        return dict(scan, base=self.base, head=head, changed_files=files,
                    diff_stat=self.git('diff', '--stat', self.base, head, '--'), protected=False)

    def submit(self, token, submission_id, summary):
        if len(summary) > 4000:
            raise QueueError('Summary too long')
        return self.queue.report(token, submission_id, self.checkpoint, request={'summary': summary})

    def assert_current(self, p):
        if self.git('rev-parse', 'HEAD').strip() != p['report']['head'] or self.git('status', '--porcelain'):
            raise QueueError('Project changed after scan; review invalidated')

    def inspect(self, token):
        def action(p):
            self.assert_current(p)
            report = p['report']
            return {'base_commit': report['base'], 'head_commit': report['head'],
                    'source': self.git('show', report['head'] + ':greeting.py'),
                    'diff': self.git('diff', '--no-ext-diff', '--no-textconv', report['base'], report['head'], '--'),
                    'scan': report, 'criteria': p['criteria']}
        return self.queue.with_lease(token, 'IN_REVIEW', action)

    def review(self, token, report_id, verdict, evidence, next_prompt):
        # Check actual snapshot again; the queue then verifies lease and version atomically.
        # External manual edits are detected here, but this is not a filesystem sandbox.
        if self.queue.status()['status'] == 'IN_REVIEW':
            self.inspect(token)
        return self.queue.review(token, report_id, verdict, evidence, next_prompt)
