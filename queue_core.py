"""Small durable, single-project queue. Only the local controller creates phases."""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


class QueueError(ValueError):
    pass


SCHEMA = '''
    CREATE TABLE IF NOT EXISTS phase (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at REAL, status TEXT, detail TEXT);
    CREATE TABLE IF NOT EXISTS receipts (key TEXT PRIMARY KEY, request TEXT, response TEXT);
    CREATE TABLE IF NOT EXISTS notifications (report_id TEXT PRIMARY KEY, data TEXT NOT NULL);
'''


class Queue:
    def __init__(self, path, clock=time.time):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=45)
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @contextmanager
    def transaction(self):
        with self.connect() as db:
            # Another server process may have deleted this db while ours held a cached Queue;
            # sqlite3.connect would silently recreate an empty file, so re-ensure the schema.
            db.executescript(SCHEMA)
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT data FROM phase WHERE id=1').fetchone()
            yield db, json.loads(row[0]) if row else None

    @staticmethod
    def public(p):
        return {**{k: v for k, v in p.items() if k != 'lease_token'}, 'max_retries': None} if p else None

    def save(self, db, p, detail):
        p['updated_at'] = self.clock()
        db.execute('INSERT OR REPLACE INTO phase VALUES(1, ?)', (json.dumps(p),))
        db.execute('INSERT INTO events(at,status,detail) VALUES(?,?,?)',
                   (self.clock(), p['status'], detail))
        return self.public(p)

    def create(self, phase_id, prompt, criteria, metadata=None):
        if not criteria or len(set(criteria)) != len(criteria):
            raise QueueError('Acceptance criteria must be nonempty and unique')
        with self.transaction() as (db, p):
            if p:
                raise QueueError('This trial already has a phase; use a new trial directory')
            p = dict(phase_id=phase_id, status='INSTRUCTION_READY', prompt=prompt,
                     next_prompt=prompt, criteria=criteria, failure_count=0, max_retries=None,
                     phase_version=0, report_id=None, report=None, lease_token=None,
                     lease_owner=None, lease_until=0, recovery_count=0,
                     created_at=self.clock())
            if metadata:
                p.update(metadata)
            self.new_instruction(p)
            return self.save(db, p, 'Created phase')

    @staticmethod
    def new_instruction(p):
        """Each new instruction gets a fresh ID so a reconnected worker can skip work it already handled."""
        p['instruction_after'] = p.get('instruction_id')
        p['instruction_id'] = uuid.uuid4().hex
        return p['instruction_id']

    def _assign_instruction_id(self):
        """Give an idle legacy task one stable ID, atomically, so it can be acknowledged."""
        with self.transaction() as (db, p):
            if p and p['status'] == 'INSTRUCTION_READY' and not p.get('instruction_id'):
                self.new_instruction(p)
                db.execute('UPDATE phase SET data=? WHERE id=1', (json.dumps(p),))
            return p

    def instruction_status(self, last_instruction_id=''):
        """The next instruction for a waiting worker, or the state that ends this wait."""
        with self.connect() as db:
            row = db.execute('SELECT data FROM phase WHERE id=1').fetchone()
        p = json.loads(row[0]) if row else None
        if not p:
            return {'status': 'MISSING'}
        if p['status'] == 'INSTRUCTION_READY' and not p.get('instruction_id'):
            p = self._assign_instruction_id()
        current = p.get('instruction_id')
        view = {'status': p['status'], 'instruction_id': current, 'phase_id': p.get('phase_id'),
                'failure_count': p.get('failure_count', 0), 'max_retries': None,
                'approval_reason': p.get('approval_reason'),
                'repair': p['status'] == 'INSTRUCTION_READY' and p.get('failure_count', 0) > 0}
        if p.get('stop_requested'):
            return dict(view, status='STOP')
        if p.get('drain_requested'):
            # The worker calls this only when idle, so a pending drain means: exit cleanly.
            return dict(view, status='STOP', drain=True)
        if p['status'] == 'INSTRUCTION_READY':
            # A task from before instruction IDs exists: hand it out once rather than forever.
            if current is None:
                return dict(view, instruction=p.get('next_prompt'))
            if current != last_instruction_id:
                return dict(view, instruction=p.get('next_prompt'))
            return dict(view, status='ALREADY_HANDLED')
        if p['status'] in ('PASSED', 'STOPPED'):
            # Idle after success: keep waiting for new work instead of returning immediately.
            return dict(view, status='WAITING')
        return view

    def send_instruction(self, prompt='', stop=False, drain=False, criteria=None, base_commit=None,
                         context=None, required_images=None, require_images=False):
        """Planner-side delivery to an idle task, or a stop request. A busy worker is never preempted.

        drain=true asks the worker to finish its current step, submit, and exit cleanly
        without taking new work. New work after a review is a fresh phase: pass criteria
        and the current Git baseline so stale frozen criteria, retry counts and report
        history are not reused. The previous phase is archived and stays readable through
        get_handoff_status.
        """
        with self.transaction() as (db, p):
            if not p or p['status'] not in ('INSTRUCTION_READY', 'STOPPED', 'PASSED'):
                if not p:
                    raise QueueError('Create the task first')
                if not stop and not drain:
                    raise QueueError('Task is busy or waiting for a decision; deliver the instruction after it waits')
            if stop:
                p['stop_requested'] = True
                if p['status'] == 'INSTRUCTION_READY':
                    p['status'] = 'STOPPED'
                return self.save(db, p, 'Stop requested by planner')
            if drain:
                p['drain_requested'] = True
                return self.save(db, p, 'Drain requested by planner')
            if not prompt.strip():
                raise QueueError('Provide the instruction')
            if p['status'] == 'PASSED':
                if (not criteria or not all(c.strip() for c in criteria)
                        or len(set(criteria)) != len(criteria) or not base_commit):
                    raise QueueError('New work after PASS needs explicit criteria and the current Git baseline')
                previous = {k: p.get(k) for k in ('prompt', 'criteria', 'base_commit', 'failure_count', 'report_id',
                                                'report', 'review', 'plan_snapshot', 'plan_hash', 'plan_version',
                                                'required_images', 'require_images')}
                p['history'] = (p.get('history') or []) + [previous]
                p.update(criteria=list(criteria), base_commit=base_commit, failure_count=0, report_id=None,
                         report=None, review=None, fetched_images=[], evidence_only_review=False,
                         evidence_review_used=False, expired_state=None,
                         required_images=list(required_images or []), require_images=require_images)
                for key in ('plan_snapshot', 'plan_hash', 'plan_version'):
                    p[key] = (context or {}).get(key)
                p.pop('previous_evidence_review', None)
            p.update(status='INSTRUCTION_READY', prompt=prompt[:4000], next_prompt=prompt[:4000], stop_requested=False)
            p.pop('approval_reason', None)
            self.new_instruction(p)
            return self.save(db, p, 'New instruction from planner')

    def status(self):
        with self.transaction() as (_, p):
            return self.public(p)

    def events(self):
        with self.connect() as db:
            return [dict(id=r[0], at=r[1], status=r[2], detail=r[3]) for r in
                    db.execute('SELECT id,at,status,detail FROM events ORDER BY id')]

    @staticmethod
    def notification_read(db, report_id):
        row = db.execute('SELECT data FROM notifications WHERE report_id=?', (report_id,)).fetchone()
        return json.loads(row[0]) if row else None

    @staticmethod
    def notification_write(db, report_id, data):
        db.execute('INSERT OR REPLACE INTO notifications VALUES(?,?)', (report_id, json.dumps(data)))

    def notification_status(self, report_id):
        with self.connect() as db:
            return self.notification_read(db, report_id)

    def notification_begin(self, report_id, legacy=None):
        with self.transaction() as (db, p):
            if not p or p.get('report_id') != report_id or p['status'] != 'READY_FOR_REVIEW':
                return None
            data = self.notification_read(db, report_id)
            if data and data['state'] == 'sending' and self.clock() - data['started_at'] > 60:
                data['state'] = 'unknown'
                self.notification_write(db, report_id, data)
            if data is None and legacy is not None:
                data = {'state': 'queued' if legacy.get('queued') or legacy.get('delivered') else 'unknown',
                        'attempts': 1, 'result': legacy}
                self.notification_write(db, report_id, data)
            if data and (data['state'] != 'failed' or data['attempts'] >= 3
                         or data.get('retry_at', 0) > self.clock()):
                return None
            data = {'state': 'sending', 'attempts': (data or {}).get('attempts', 0) + 1,
                    'started_at': self.clock()}
            self.notification_write(db, report_id, data)
            return data

    def notification_finish(self, report_id, result):
        with self.transaction() as (db, _):
            data = self.notification_read(db, report_id)
            if not data:
                return
            state = ('queued' if result.get('queued') or result.get('delivered') else
                     'failed' if result.get('safe_to_retry') else 'unknown')
            if data['state'] not in ('acknowledged', 'completed'):
                data['state'] = state
            data['result'] = result
            if state == 'failed':
                data['retry_at'] = self.clock() + 15 * data['attempts']
            self.notification_write(db, report_id, data)

    def notification_ack(self, db, report_id, state):
        data = self.notification_read(db, report_id)
        if data:
            data['state'] = state
            data[state + '_at'] = self.clock()
            self.notification_write(db, report_id, data)

    @staticmethod
    def clear_lease(p):
        p.update(lease_token=None, lease_owner=None, lease_until=0)

    def check(self, p, token, state=None):
        if not p or not token or p['lease_token'] != token or p['lease_until'] <= self.clock():
            raise QueueError('Lease is missing, expired or belongs to an old worker')
        if state and p['status'] != state:
            raise QueueError('Wrong phase state')

    def recover(self):
        with self.transaction() as (db, p):
            if (p and p['status'] == 'NEEDS_HUMAN' and isinstance(p.get('max_retries'), int)
                    and p['failure_count'] > p['max_retries'] and not p.get('evidence_only_review')
                    and not p.get('stop_requested')):
                last = db.execute('SELECT detail FROM events ORDER BY id DESC LIMIT 1').fetchone()
                if last and last[0] in ('Review: FAIL', 'Report accepted; scan failed'):
                    p.update(status='INSTRUCTION_READY', max_retries=None)
                    self.new_instruction(p)
                    return self.save(db, p, 'Resumed after removal of the repair limit')
            if p and p['status'] in ('IN_REVIEW', 'IN_PROGRESS') and p['lease_until'] <= self.clock():
                expired_state = p['status']
                p['recovery_count'] += 1
                # A writer must be stopped by the controller before a human resumes it.
                p['status'] = ('READY_FOR_REVIEW' if p['status'] == 'IN_REVIEW'
                               and p['recovery_count'] <= 2 else 'NEEDS_HUMAN')
                if p['status'] == 'NEEDS_HUMAN':
                    p['next_prompt'] = ('Inspect the existing work and Git state before continuing. '
                                        'Do not overwrite existing changes. The previous run ended '
                                        'unexpectedly; fix and resubmit for review.')
                    self.new_instruction(p)
                p['expired_state'] = expired_state
                if p['status'] == 'READY_FOR_REVIEW':
                    notice = self.notification_read(db, p.get('report_id'))
                    if notice and notice['state'] == 'acknowledged':
                        if notice['attempts'] >= 3:
                            p['status'] = 'NEEDS_HUMAN'
                        else:
                            notice.update(state='failed', retry_at=self.clock())
                            self.notification_write(db, p['report_id'], notice)
                self.clear_lease(p)
                self.save(db, p, 'Expired lease recovered')
            return self.public(p)

    def claim(self, role, owner):
        states = {'worker': ('INSTRUCTION_READY', 'IN_PROGRESS'),
                  'reviewer': ('READY_FOR_REVIEW', 'IN_REVIEW')}
        if role not in states or not owner:
            raise QueueError('Invalid role or owner')
        self.recover()
        with self.transaction() as (db, p):
            before, after = states[role]
            if not p or p['status'] != before:
                return None
            p.pop('expired_state', None)
            p.update(status=after, lease_owner=owner, lease_token=uuid.uuid4().hex,
                     lease_until=self.clock() + (14400 if role == 'worker' else 300),
                     last_heartbeat_at=self.clock())
            if role == 'reviewer':
                p['fetched_images'] = []
                self.notification_ack(db, p.get('report_id'), 'acknowledged')
            self.save(db, p, 'Claimed by ' + owner)
            return p

    def heartbeat(self, token):
        with self.transaction() as (db, p):
            self.check(p, token)
            p['lease_until'] = self.clock() + (14400 if p['status'] == 'IN_PROGRESS' else 300)
            p['last_heartbeat_at'] = self.clock()
            db.execute('UPDATE phase SET data=? WHERE id=1', (json.dumps(p),))

    def with_lease(self, token, state, action):
        with self.transaction() as (_, p):
            self.check(p, token, state)
            return action(p)

    def image_fetched(self, token, path):
        with self.transaction() as (db, p):
            self.check(p, token, 'IN_REVIEW')
            fetched = set(p.get('fetched_images', []))
            fetched.add(path)
            p['fetched_images'] = sorted(fetched)
            db.execute('UPDATE phase SET data=? WHERE id=1', (json.dumps(p),))

    def bounce(self, p, prompt):
        p['failure_count'] += 1
        # Reviewer can diff prev_head..new_head instead of re-reading the whole history.
        p['previous_head'] = (p.get('report') or {}).get('head')
        p['next_prompt'] = prompt
        p['status'] = 'INSTRUCTION_READY'
        self.new_instruction(p)
        self.clear_lease(p)

    @staticmethod
    def receipt(db, key, request):
        row = db.execute('SELECT request,response FROM receipts WHERE key=?', (key,)).fetchone()
        if row:
            if row[0] != request:
                raise QueueError('Idempotency key reused with different content')
            return json.loads(row[1])

    def report(self, token, submission_id, scan, request=None):
        if not submission_id or len(submission_id) > 100:
            raise QueueError('Invalid submission ID')
        encoded = json.dumps([token, request if request is not None else scan], sort_keys=True)
        key = 'report:' + submission_id
        with self.transaction() as (db, p):
            old = self.receipt(db, key, encoded)
            if old:
                return old
            self.check(p, token, 'IN_PROGRESS')
            result = scan() if callable(scan) else scan
            self.check(p, token, 'IN_PROGRESS')
            p.update(report_id=uuid.uuid4().hex, phase_version=p['phase_version'] + 1, report=result)
            if result.get('passed') is True:
                p['status'] = 'READY_FOR_REVIEW'
                self.clear_lease(p)
            else:
                self.bounce(p, 'Fix the scan failure within the original scope: ' + str(result.get('errors', 'check failed'))[:3000])
            response = self.save(db, p, 'Report accepted; scan ' + ('passed' if result.get('passed') else 'failed'))
            db.execute('INSERT INTO receipts VALUES(?,?,?)', (key, encoded, json.dumps(response)))
            return response

    def review(self, token, report_id, verdict, evidence, next_prompt):
        if verdict not in ('PASS', 'FAIL', 'BLOCKED'):
            raise QueueError('Invalid verdict')
        encoded = json.dumps([token, report_id, verdict, evidence, next_prompt], sort_keys=True)
        key = 'review:' + str(report_id) + ':' + token
        with self.transaction() as (db, p):
            old = self.receipt(db, key, encoded)
            if old:
                return old
            self.check(p, token, 'IN_REVIEW')
            if p['report_id'] != report_id:
                raise QueueError('Stale report ID')
            if verdict == 'PASS':
                if set(evidence) != set(p['criteria']) or not all(isinstance(v, str) and v.strip() for v in evidence.values()):
                    raise QueueError('PASS requires evidence for every frozen criterion')
                required = set(p.get('required_images', []))
                if p.get('require_images') or p.get('evidence_only_review'):
                    required.update(i['path'] for i in p['report'].get('images', []))
                if required - set(p.get('fetched_images', [])):
                    raise QueueError('Fetch required report images before PASS')
                if p['report'].get('protected'):
                    p.update(status='AWAITING_HUMAN_APPROVAL',
                             approval_reason='Protected changes require owner approval',
                             approval_resume_state='PASSED', approval_request_id=uuid.uuid4().hex)
                else:
                    p['status'] = 'PASSED'
                self.clear_lease(p)
            elif verdict == 'FAIL':
                if not next_prompt.strip():
                    raise QueueError('FAIL requires a concrete repair instruction')
                self.bounce(p, next_prompt[:4000])
            else:
                # A blocked review report goes back
                # to the worker for another round instead of parking in NEEDS_HUMAN.
                self.bounce(p, (next_prompt or 'Review blocked this report; address the review notes and resubmit for review.')[:4000])
            p['review'] = dict(verdict=verdict, evidence=evidence, next_prompt=next_prompt)
            self.notification_ack(db, report_id, 'completed')
            response = self.save(db, p, 'Review: ' + verdict)
            db.execute('INSERT INTO receipts VALUES(?,?,?)', (key, encoded, json.dumps(response)))
            return response

    def attach_evidence(self, expected_report_id, update_report):
        with self.transaction() as (db, p):
            if not p or p['status'] != 'NEEDS_HUMAN' or p['report_id'] != expected_report_id:
                raise QueueError('Expected the current report in NEEDS_HUMAN')
            if p.get('evidence_review_used') or not p.get('review') or not p.get('report'):
                raise QueueError('Evidence-only review is unavailable for this task')
            previous = {'report_id': p['report_id'], 'review': p['review']}
            report = update_report(p['report'])
            p.update(report=report, report_id=uuid.uuid4().hex,
                     phase_version=p['phase_version'] + 1, status='READY_FOR_REVIEW',
                     evidence_only_review=True, evidence_review_used=True,
                     previous_evidence_review=previous, review=None)
            self.clear_lease(p)
            return self.save(db, p, 'Evidence attached for visual review; coding retry count unchanged')

    def human_decision(self, approve, note, expected_request_id=None):
        with self.transaction() as (db, p):
            if not p or p['status'] != 'AWAITING_HUMAN_APPROVAL' or not note.strip():
                raise QueueError('No pending human approval, or missing note')
            if expected_request_id is not None and p.get('approval_request_id') != expected_request_id:
                raise QueueError('Owner question changed; refresh before answering')
            resume = p.pop('approval_resume_state', 'PASSED')
            p['status'] = resume if approve else 'NEEDS_HUMAN'
            p['owner_decision'] = {'approved': bool(approve), 'note': note[:2000],
                                   'request_id': p.get('approval_request_id'), 'at': self.clock()}
            return self.save(db, p, 'Human decision: ' + note[:500])

    def request_approval(self, reason):
        if not reason.strip():
            raise QueueError('Explain the owner decision needed')
        with self.transaction() as (db, p):
            if not p or p['status'] != 'INSTRUCTION_READY':
                raise QueueError('Owner approval can be requested before a worker claims the task')
            p.update(status='AWAITING_HUMAN_APPROVAL', approval_resume_state='INSTRUCTION_READY',
                     approval_reason=reason[:2000], approval_request_id=uuid.uuid4().hex)
            return self.save(db, p, 'Owner approval requested')

    def reviewer_request_approval(self, token, reason):
        if not reason.strip():
            raise QueueError('Explain the owner decision needed')
        with self.transaction() as (db, p):
            self.check(p, token, 'IN_REVIEW')
            p.update(status='AWAITING_HUMAN_APPROVAL', approval_resume_state='READY_FOR_REVIEW',
                     approval_reason=reason[:2000], approval_request_id=uuid.uuid4().hex)
            self.clear_lease(p)
            return self.save(db, p, 'Reviewer requested owner decision')

    def resume_stopped_worker(self, note):
        if not note.strip():
            raise QueueError('A recovery note is required')
        with self.transaction() as (db, p):
            if not p or p['status'] != 'NEEDS_HUMAN' or p.get('expired_state') != 'IN_PROGRESS':
                raise QueueError('No expired worker to resume')
            p.update(status='INSTRUCTION_READY', expired_state=None,
                     next_prompt='Inspect the existing work and Git state before continuing. '
                                 'Do not overwrite existing changes. ' + note[:2000])
            return self.save(db, p, 'Owner confirmed previous worker stopped')
