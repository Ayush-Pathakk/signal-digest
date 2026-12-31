import test from 'node:test';
import assert from 'node:assert/strict';
import {dayInIndia,normalizeDigest,routeFromHash,safeHref,storiesForRoute} from '../src/digest.js';
const base={id:'fixture-only',headline:'Test headline',summary:'Test summary',why_it_matters:'Test context',category:'india',status:'confirmed',score:86,published_at:'2026-12-31T04:00:00Z',impact_tags:['jobs'],sources:[{name:'Source test',url:'https://example.org/report',kind:'primary'}]};
test('India edition date rolls over at midnight IST',()=>{
  assert.equal(dayInIndia(new Date('2026-12-30T18:29:00Z')),'2026-12-30');
  assert.equal(dayInIndia(new Date('2026-12-30T18:30:00Z')),'2026-12-31');
});
test('hash navigation, six routes, unknown fallback',()=>{
  assert.equal(routeFromHash('#global-tech').category,'global_tech');
  assert.equal(routeFromHash('#global-business').category,'global_business');
  assert.equal(routeFromHash('#/india').category,'india');
  assert.equal(routeFromHash('#impact').key,'impact');
  assert.equal(routeFromHash('#watches').category,'watches');
  assert.equal(routeFromHash('#not-real').key,'home');
});
test('reject dangerous links and links with credentials',()=>{
  assert.equal(safeHref('javascript:alert(1)'),null);
  assert.equal(safeHref('https://abc:xyz@example.org'),null);
  assert.equal(safeHref('https://example.org/report'),'https://example.org/report');
});
test('reject invalid schema and unsafe links, remove duplicate IDs, filter by category and impact',()=>{
  assert.throws(()=>normalizeDigest({schema_version:2}));
  const digest=normalizeDigest({schema_version:1,edition:'2026-12-31',status:'complete',stories:[base,base,{...base,id:'invalid',sources:[{name:'Unsafe',url:'javascript:alert(1)',kind:'primary'}]}]});
  assert.equal(digest.status,'partial');
  assert.equal(digest.stories.length,1);
  assert.equal(storiesForRoute(digest.stories,routeFromHash('#india')).length,1);
  assert.equal(storiesForRoute(digest.stories,routeFromHash('#watches')).length,0);
  assert.equal(storiesForRoute(digest.stories,routeFromHash('#impact')).length,1);
});
test('retain coverage, rank order, preserve developing status, no filler in empty edition',()=>{
  const list=Array.from({length:20},(_,i)=>({...base,id:'fixture-'+i,score:i,status:i===19?'developing':'confirmed'}));
  const digest=normalizeDigest({schema_version:1,edition:'2026-12-31',status:'complete',stories:list});
  assert.equal(digest.stories.length,20);
  assert.equal(storiesForRoute(digest.stories,routeFromHash('#india')).length,10);
  assert.equal(storiesForRoute(digest.stories,routeFromHash('#home')).length,15);
  assert.equal(digest.stories[0].score,19);
  assert.equal(digest.stories[0].status,'developing');
  assert.equal(normalizeDigest({schema_version:1,edition:'2026-12-31',stories:[]}).status,'empty');
});
test('preserve verified discovery types and preprint links',()=>{
  const digest=normalizeDigest({schema_version:1,edition:'2026-12-31',status:'partial',stories:[{...base,id:'paper',category:'global_tech',coverage:'additional',feature:'research_paper',sources:[{name:'arXiv',url:'https://arxiv.org/abs/2612.12345',kind:'primary'}]},{...base,id:'fund',category:'global_business',coverage:'additional',feature:'funding_watch'}]});
  assert.equal(digest.stories.find(s=>s.id==='paper').feature,'research_paper');
  assert.equal(digest.stories.find(s=>s.id==='fund').feature,'funding_watch');
});
