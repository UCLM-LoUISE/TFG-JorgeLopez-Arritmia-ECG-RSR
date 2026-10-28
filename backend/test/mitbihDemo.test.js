const test=require('node:test'), assert=require('node:assert/strict'),path=require('node:path');
const demo=require('../src/research/mitbihDemo'),a=require('../src/research/libraryAuthority');
const {localDevelopment}=require('../src/research/localDevelopment');
const root=path.resolve(__dirname,'../..');
const id=demo.identity(root), now=Date.parse('2026-10-28T12:00:00Z');
const grant=()=>({schema:'mitbih_fcn_demo_go/1.0.0',campaign_id:'mitbih-demo-fcn42-epoch14-v1',purpose:'local_software_demonstration_only',approved:true,revoked:false,author:'Artificial test only',issued_at:'2026-10-28T11:00:00Z',expires_at:'2026-10-28T13:00:00Z',policy_sha256:id.policyHash,runtime_sha256:id.runtime});
test('local visual policy permits exactly36 development rows, no expiry, no new inference grant',()=>{
 const local=a.readLocalAuthority(root);assert.equal(local.authorized,true);assert.equal(local.grant.records.length,36);assert.equal(local.grant.expires_at,null);
 for(const r of local.ctx.catalog.records){const q={record_id:r.record_id,channel:0,start_tick:0,count:3600,annotations:true};if(['train','validation'].includes(r.split))a.validateRequest(q,local.grant,local.ctx.catalog);else assert.throws(()=>a.validateRequest(q,local.grant,local.ctx.catalog));}
 assert.equal(demo.createDemo({repoRoot:root}).capabilities().reason,'GO_PENDING');
});
test('GO positive and all material authority failures; no weights or operations',()=>{
 demo.validateGrant(grant(),id,now);
 for(const mutation of [g=>g.approved=false,g=>g.revoked=true,g=>g.runtime_sha256='0'.repeat(64),g=>g.policy_sha256='0'.repeat(64),g=>g.expires_at='2026-10-28T12:00:00Z',g=>g.campaign_id='issue142-real-c142-fcn42-epoch14-v1',g=>g.purpose='scientific_freeze',g=>g.freeze_decision='APPROVED',g=>g.issued_at='2026-10-28T14:00:00Z',g=>g.expires_at='2027-01-01T00:00:00Z']){const g=grant();mutation(g);assert.throws(()=>demo.validateGrant(g,id,now));}
});
test('local boundary rejects remote binding/peer/Host/Origin/proxies/CSRF and accepts browser loopback',()=>{
 const req=()=>({socket:{remoteAddress:'127.0.0.1',localAddress:'127.0.0.1',server:{address:()=>({address:'127.0.0.1'})}},headers:{host:'localhost:4000',origin:'http://localhost:5173'},method:'POST',is:()=> 'application/json'});
 const check=r=>{let next=false,status;localDevelopment(r,{status:s=>{status=s;return {json:()=>{}}},set:()=>{}},()=>next=true);return [next,status];};
 assert.deepEqual(check(req()),[true,undefined]);
 for(const change of [r=>r.socket.remoteAddress='192.168.1.2',r=>r.socket.server.address=()=>({address:'0.0.0.0'}),r=>r.headers.host='attacker.test',r=>r.headers.origin='https://evil.test',r=>r.headers.origin='null',r=>r.headers['x-forwarded-for']='127.0.0.1',r=>r.headers['sec-fetch-site']='cross-site',r=>r.is=()=>false]){const r=req();change(r);assert.deepEqual(check(r),[false,403]);}
});
test('no GO rejects activation before worker creation and preserves absent campaign state',async()=>{
 const service=demo.createDemo({repoRoot:root});await assert.rejects(service.load());await service.close();
 assert.equal(require('node:fs').existsSync(path.join(root,'private/mitbih-demo/campaign-v1')),false);
});
