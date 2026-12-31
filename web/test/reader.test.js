import test from 'node:test';
import assert from 'node:assert/strict';
import {defaultReader,normalizeReader,loadReader,saveReader,recordVisit,updatePreferences,resetPreferences,hasRead,toggleRead,isSaved,toggleBookmark,addWatch,removeWatch,briefing,catchUp,followedStories,estimateReadingSeconds,topicMatches,matchingKeywords,snapshotStory} from '../src/reader.js';
function story(id,extra={}){
  return {id,headline:'Model update',summary:'A source-linked model report.',why_it_matters:'Useful context.',category:'global_tech',status:'confirmed',score:85,published_at:'2026-12-31T08:00:00Z',coverage:'editorial',feature:'news',impact_tags:['developers'],sources:[{name:'Example',kind:'reporting',url:'https://example.com/news/'+id}],...extra};
}
const reader=defaultReader();
test('reader schema rejects invalid preferences, malformed data and hostile links',()=>{
  const prefs=normalizeReader({schema_version:1,onboarded:1,role:'invalid',topics:['models','fake','models'],minutes:999,watchlist:[' NVIDIA ','nvidia','AI agents',''],bookmarks:[story('ok'),story('bad',{sources:[{name:'bad',url:'javascript:alert(1)'}]})],read:['one','one','bad\n'],lastVisit:'2026-02-31'});
  assert.equal(prefs.onboarded,false);assert.equal(prefs.role,'');assert.equal(prefs.minutes,5);
  assert.deepEqual(prefs.topics,['models']);assert.deepEqual(prefs.watchlist,['NVIDIA','AI agents']);assert.deepEqual(prefs.read,['one']);assert.equal(prefs.lastVisit,'');assert.equal(prefs.bookmarks.length,1);
  assert.deepEqual(normalizeReader({schema_version:999}),defaultReader());
});
test('local profiles remain separate; malformed or blocked storage gracefully defaults',()=>{
  const db=new Map();const storage={getItem:k=>db.get(k),setItem:(k,v)=>db.set(k,v)};
  const guest=updatePreferences(reader,{role:'engineer',topics:['models'],minutes:3});
  const account=toggleRead(updatePreferences(reader,{role:'investor',topics:['business'],minutes:10}),story('account-only'));
  assert.ok(saveReader(guest,storage));assert.ok(saveReader(account,storage,'user-123'));
  assert.deepEqual(loadReader(storage),guest);assert.deepEqual(loadReader(storage,'user-123'),account);assert.deepEqual(loadReader(storage,'another-user'),defaultReader());
  assert.deepEqual(loadReader({getItem(){throw Error()}}),defaultReader());
  assert.equal(saveReader(guest,{setItem(){throw Error()}}),false);
  assert.deepEqual(loadReader({getItem:()=>'{broken'}),defaultReader());
});
test('visits stay stable within the same India day and preserve previous visit',()=>{
  const first=recordVisit(reader,'2026-12-29');assert.equal(first.previousVisit,'');
  const next=recordVisit(first,'2026-12-31');assert.equal(next.previousVisit,'2026-12-29');assert.equal(next.lastVisit,'2026-12-31');
  assert.deepEqual(recordVisit(next,'2026-12-31'),next);assert.deepEqual(recordVisit(next,'2026-12-28'),next);
});
test('saving snapshots and marking read handle story aliases and preserve separate state',()=>{
  const base=story('old');const archived={...base,id:'archive',story_ids:['old','new']};
  const kept=toggleBookmark(reader,base);assert.ok(isSaved(kept,archived));assert.equal(kept.bookmarks[0].headline,base.headline);
  const read=toggleRead(kept,archived);assert.ok(hasRead(read,story('new')));assert.equal(read.bookmarks.length,1);
  assert.ok(!hasRead(toggleRead(read,archived),base));assert.equal(toggleBookmark(kept,archived).bookmarks.length,0);
  const reset=resetPreferences(updatePreferences(read,{role:'student',topics:['research'],minutes:10}));
  assert.ok(hasRead(reset,base));assert.ok(isSaved(reset,base));assert.equal(reset.role,'');
});
test('briefing respects interests and estimated budget, omitting read and unfollowed reference facts',()=>{
  const stories=[story('tech'),story('fund',{score:83,category:'global_business'}),story('reference',{category:'watches',coverage:'evergreen',score:100}),...Array.from({length:25},(_,i)=>story('r'+i,{score:60,summary:'word '.repeat(80)}))];
  const profile=updatePreferences(reader,{role:'founder',topics:['business'],minutes:3}),result=briefing(stories,profile);
  assert.equal(result.stories[0].id,'fund');assert.ok(result.seconds<=180);assert.ok(!result.stories.some(s=>s.id==='reference'));assert.ok(result.available>result.stories.length);
  assert.ok(!briefing(stories,toggleRead(profile,stories[1])).stories.some(s=>s.id==='fund'));assert.ok(estimateReadingSeconds(stories[0])>=25);
});
test('watchlist uses whole words and phrases, case insensitively; archive and current are deduplicated',()=>{
  let profile=addWatch(reader,'  Nvidia ');profile=addWatch(profile,'NVIDIA');assert.equal(profile.watchlist.length,1);
  profile=addWatch(profile,'AI agents');
  assert.deepEqual(matchingKeywords(story('one',{headline:'NVIDIA ships AI agents'}),profile.watchlist),['Nvidia','AI agents']);
  assert.deepEqual(matchingKeywords(story('two',{headline:'OpenAI ships tools'}),['AI']),[]);
  const current=story('one',{headline:'NVIDIA ships model'}),archived={...current,id:'old',memory_id:'old',story_ids:['one']};
  assert.equal(followedStories({stories:[current]},{stories:[archived]},profile).length,1);assert.equal(removeWatch(profile,'nvidia').watchlist.length,1);
});
test('catch-up distinguishes first visit, archive coverage and previously marked-read reports',()=>{
  const current=story('now',{headline:'Today’s story'}),previous={...story('older'),first_seen:'2026-12-28'},middle={...story('middle'),first_seen:'2026-12-30'};
  const duplicate={...current,id:'archive-now',memory_id:'archive-now',story_ids:['now'],first_seen:'2026-12-31'};
  const archive={stories:[previous,middle,duplicate]},digest={edition:'2026-12-31',stories:[current]};
  const first=catchUp(digest,archive,reader);assert.equal(first.firstVisit,true);assert.deepEqual(first.stories.map(s=>s.id),['now']);
  const profile=recordVisit(recordVisit(reader,'2026-12-29'),'2026-12-31');
  const result=catchUp(digest,archive,profile);assert.equal(result.archiveAvailable,true);assert.equal(result.archiveCount,3);assert.deepEqual(new Set(result.stories.map(s=>s.id)),new Set(['now','middle']));
  assert.deepEqual(catchUp(digest,archive,toggleRead(profile,duplicate)).stories.map(s=>s.id),['middle']);
  const limited=catchUp(digest,null,profile);assert.equal(limited.archiveAvailable,false);assert.deepEqual(limited.stories.map(s=>s.id),['now']);
});
test('opportunity topic detects career and funding-related reports without inventing jobs',()=>{
  assert.equal(topicMatches(story('job',{impact_tags:['jobs']}),'opportunities'),true);assert.equal(topicMatches(story('fund',{feature:'funding_watch'}),'opportunities'),true);assert.equal(topicMatches(story('other'),'opportunities'),false);assert.equal(snapshotStory(story('bad',{sources:[]})),null);
});

test('full saved list never silently evicts an existing card',()=>{
  const full=normalizeReader({...defaultReader(),bookmarks:Array.from({length:120},(_,i)=>story(String(i)))});
  assert.equal(full.bookmarks.length,120);
  assert.strictEqual(toggleBookmark(full,story('new')),full);
  assert.equal(toggleBookmark(full,full.bookmarks[0]).bookmarks.length,119);
  assert.strictEqual(addWatch(reader,'!!!'),reader);
});
