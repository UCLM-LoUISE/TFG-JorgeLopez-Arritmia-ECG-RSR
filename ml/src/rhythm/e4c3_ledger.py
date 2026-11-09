"""New E4-C3 transaction journal. No historical budget, retry or refund."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sqlite3

from .e4c3_planning import canonical, digest, require, MAX_ENSEMBLES, MAX_MEMBERS


def utc():
    return datetime.now(timezone.utc).isoformat()


class CampaignLedger:
    def __init__(self, path, protocol_hash, jobs, *, ensemble_limit=MAX_ENSEMBLES, member_limit=MAX_MEMBERS):
        self.path=Path(path)
        require(not self.path.is_symlink(),'e4c3_ledger_symlink')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        require(type(ensemble_limit) is int and 0<ensemble_limit<=MAX_ENSEMBLES and
                type(member_limit) is int and 0<member_limit<=MAX_MEMBERS,'e4c3_budget_limits')
        require(len({j['job_id']for j in jobs})==len(jobs),'e4c3_duplicate_jobs')
        self.db=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS operations(job_id TEXT PRIMARY KEY,sequence INTEGER UNIQUE NOT NULL,
            identity TEXT NOT NULL,job_json TEXT NOT NULL,status TEXT NOT NULL,
            reserved INTEGER NOT NULL DEFAULT 0,attempted_members INTEGER NOT NULL DEFAULT 0,
            result_json TEXT,started TEXT,finished TEXT);
            CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            utc TEXT NOT NULL,job_id TEXT,event TEXT NOT NULL,detail TEXT NOT NULL);''')
        expected={'protocol_sha256':protocol_hash,'plan_sha256':digest(jobs),
                  'ensemble_limit':ensemble_limit,'member_limit':member_limit,'jobs':len(jobs)}
        with self.transaction():
            old=dict(self.db.execute('SELECT key,value FROM metadata'))
            if old:
                require(old=={key:canonical(value)for key,value in expected.items()},'e4c3_ledger_identity_mismatch')
                actual=list(self.db.execute('SELECT job_id,identity FROM operations ORDER BY sequence'))
                require([(r['job_id'],r['identity'])for r in actual]==[(j['job_id'],digest(j))for j in jobs],
                        'e4c3_ledger_plan_changed')
            else:
                self.db.executemany('INSERT INTO metadata VALUES(?,?)',[(k,canonical(v))for k,v in expected.items()])
                self.db.executemany('INSERT INTO operations(job_id,sequence,identity,job_json,status) VALUES(?,?,?,?,?)',
                    [(j['job_id'],index,digest(j),canonical(j),'PENDING')for index,j in enumerate(jobs)])
        self.ensemble_limit,self.member_limit=ensemble_limit,member_limit

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    @contextmanager
    def exclusive_run(self):
        fd=os.open(str(self.path)+'.run.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)

    def event(self, job_id, name, detail):
        self.db.execute('INSERT INTO events(utc,job_id,event,detail) VALUES(?,?,?,?)',
                        (utc(),job_id,name,canonical(detail)))

    def recover_interrupted(self):
        """Called only holding exclusive_run. Reserved work never auto-retries."""
        with self.transaction():
            rows=list(self.db.execute("SELECT * FROM operations WHERE status='RESERVED'"))
            for row in rows:
                result={'job_id':row['job_id'],'status':'INTERRUPTED','predicted_class':None,
                        'reason':'process_interrupted_after_durable_reservation','member_forwards':row['attempted_members']}
                self.db.execute('UPDATE operations SET status=?,result_json=?,finished=? WHERE job_id=?',
                    ('INTERRUPTED',canonical(result),utc(),row['job_id']))
                self.event(row['job_id'],'INTERRUPTED',result)
        return len(rows)

    def reserve(self, job):
        with self.transaction():
            row=self.db.execute('SELECT * FROM operations WHERE job_id=?',(job['job_id'],)).fetchone()
            require(row is not None and row['identity']==digest(job),'e4c3_job_identity_mismatch')
            if row['status']!='PENDING':
                return False
            consumed=self.db.execute('SELECT COALESCE(SUM(reserved),0) FROM operations').fetchone()[0]
            require(consumed+1<=self.ensemble_limit and 3*(consumed+1)<=self.member_limit,'e4c3_budget_exhausted')
            self.db.execute("UPDATE operations SET status='RESERVED',reserved=1,started=? WHERE job_id=?",(utc(),job['job_id']))
            self.event(job['job_id'],'RESERVED',{'ensemble_units':1,'member_units':3})
        return True

    def before_member(self, job_id, member_index):
        """Persist an attempt immediately before its actual call, conservatively."""
        with self.transaction():
            row=self.db.execute('SELECT * FROM operations WHERE job_id=?',(job_id,)).fetchone()
            require(row is not None and row['status']=='RESERVED' and row['attempted_members']==member_index
                    and type(member_index) is int and 0<=member_index<3,'e4c3_member_sequence')
            self.db.execute('UPDATE operations SET attempted_members=attempted_members+1 WHERE job_id=?',(job_id,))
            self.event(job_id,'MEMBER_ATTEMPT',{'index':member_index,'seed':(42,43,44)[member_index]})

    def finish(self, job_id, result):
        require(result.get('job_id')==job_id and result.get('status')in('COMPLETED','FAILED','INTERRUPTED'),
                'e4c3_result_contract')
        with self.transaction():
            row=self.db.execute('SELECT * FROM operations WHERE job_id=?',(job_id,)).fetchone()
            require(row is not None and row['status']=='RESERVED','e4c3_operation_not_reserved')
            require(result.get('member_forwards',row['attempted_members'])==row['attempted_members'],'e4c3_member_counter_mismatch')
            if result['status']=='COMPLETED':
                require(row['attempted_members']==3 and result.get('predicted_class')in('N','AFIB')and
                        len(result.get('members',[]))==3,'e4c3_partial_ensemble_forbidden')
            else:
                require(result.get('predicted_class')is None,'e4c3_failure_not_N')
            self.db.execute('UPDATE operations SET status=?,result_json=?,finished=? WHERE job_id=?',
                            (result['status'],canonical(result),utc(),job_id))
            self.event(job_id,result['status'],{'member_forwards':row['attempted_members']})

    def rows(self):
        result=[]
        for row in self.db.execute('SELECT * FROM operations ORDER BY sequence'):
            payload=json.loads(row['result_json'])if row['result_json']else {'status':row['status'],'predicted_class':None}
            result.append({**json.loads(row['job_json']),**payload,'reserved_ensemble_units':row['reserved'],
                'reserved_member_units':3*row['reserved'],'member_forwards':row['attempted_members']})
        return result

    def state(self):
        counts=dict(self.db.execute('SELECT status,COUNT(*) FROM operations GROUP BY status'))
        reserved,attempted=self.db.execute('SELECT COALESCE(SUM(reserved),0),COALESCE(SUM(attempted_members),0) FROM operations').fetchone()
        return {'planned':sum(counts.values()),'status_counts':counts,'reserved_ensembles':reserved,
            'reserved_members':reserved*3,'member_call_attempts':attempted,'ensemble_ceiling':self.ensemble_limit,
            'member_ceiling':self.member_limit,'automatic_retry':False}

    def export(self, path):
        """Derived snapshot; SQLite result transaction is the durable authority."""
        path=Path(path);temporary=path.with_suffix(path.suffix+'.tmp')
        require(not path.is_symlink()and not temporary.is_symlink(),'e4c3_export_symlink')
        with temporary.open('w',encoding='utf-8')as stream:
            for row in self.rows():stream.write(canonical(row)+'\n')
            stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)

    def close(self):
        self.db.close()
