"""Durable, fail-closed offline budget ledger. Completed work is never repeated."""
from __future__ import annotations
import json
import sqlite3
import time
from pathlib import Path
from ml.src.rhythm.e5b_data import digest, require

LIMITS={'calibrator':112,'proportional':32,'candidate':2080}


class Ledger:
    def __init__(self,path,manifest_hash,limits=None):
        self.db=sqlite3.connect(path,timeout=30)
        self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (id INTEGER PRIMARY KEY CHECK(id=1), manifest TEXT, limits TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, status TEXT, cost INTEGER, input_hash TEXT, result TEXT, error TEXT, elapsed_seconds REAL, metadata TEXT)')
        limits=dict(limits or LIMITS);self.limits=limits
        encoded=json.dumps(limits,sort_keys=True)
        row=self.db.execute('SELECT manifest,limits FROM meta WHERE id=1').fetchone()
        if row:require(row==(manifest_hash,encoded),'ledger manifest or limits mismatch')
        else:self.db.execute('INSERT INTO meta VALUES(1,?,?)',(manifest_hash,encoded))
        self.db.commit()

    def run(self,job_id,kind,inputs,fn,metadata=None):
        require(kind in self.limits,'unknown budget kind');h=digest(inputs)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            old=self.db.execute('SELECT status,input_hash,result,error FROM jobs WHERE id=?',(job_id,)).fetchone()
            if old:
                require(old[1]==h,'job input changed')
                if old[0] in ('completed','failed'):
                    return json.loads(old[2]) if old[2] else {'status':'not_estimable','reason':old[3]}
                # A previous interrupted reservation is spent, not silently retried.
                self.db.execute("UPDATE jobs SET status='failed',error='interrupted_reservation' WHERE id=?",(job_id,))
                return {'status':'not_estimable','reason':'interrupted_reservation'}
            used=self.db.execute('SELECT coalesce(sum(cost),0) FROM jobs WHERE kind=?',(kind,)).fetchone()[0]
            require(used+1<=self.limits[kind],'budget exhausted: '+kind)
            self.db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?)',
                (job_id,kind,'reserved',1,h,None,None,None,json.dumps(dict(metadata or {},inputs=inputs),sort_keys=True)))
        started=time.perf_counter()
        try:
            result=fn();encoded=json.dumps(result,sort_keys=True,allow_nan=False)
            status='failed' if isinstance(result,dict) and result.get('status')=='not_estimable' else 'completed'
            error=result.get('reason') if status=='failed' else None
        except Exception as exc:
            result={'status':'not_estimable','reason':f'{type(exc).__name__}: {exc}'}
            encoded=json.dumps(result,sort_keys=True);status='failed';error=result['reason']
        with self.db:
            self.db.execute('UPDATE jobs SET status=?,result=?,error=?,elapsed_seconds=? WHERE id=?',
                            (status,encoded,error,time.perf_counter()-started,job_id))
        return result

    def export(self):
        rows=self.db.execute('SELECT id,kind,status,cost,input_hash,result,error,elapsed_seconds,metadata FROM jobs ORDER BY id').fetchall()
        output=[]
        for row in rows:
            value=dict(zip(['id','kind','status','cost','input_hash','result','error','elapsed_seconds','metadata'],row))
            value['result']=json.loads(value['result']) if value['result'] else None
            value['metadata']=json.loads(value['metadata']);value['result_hash']=digest(value['result'])
            output.append(value)
        return output

    def close(self):
        self.db.execute('PRAGMA wal_checkpoint(TRUNCATE)');self.db.close()


def evidence_directory(root,relative,*,create=False):
    root=Path(root).resolve();rel=Path(relative)
    require(not rel.is_absolute() and '..' not in rel.parts,'unsafe evidence path')
    require(rel.is_relative_to('private/e5b-comite-expertos') and len(rel.parts)>2,'outside E5B evidence')
    p=root/rel;require(p.resolve()==p.absolute(),'evidence symlink')
    if create:p.mkdir(parents=True,exist_ok=False)
    else:require(p.is_dir(),'missing evidence directory')
    return p


def write_new(path,value):
    with Path(path).open('x') as stream:
        json.dump(value,stream,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2);stream.write('\n')
