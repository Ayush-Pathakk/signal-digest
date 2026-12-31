import test from 'node:test';
import assert from 'node:assert/strict';
import {normalizeMemory,normalizeRadar,filterMemory,filterRadar} from '../src/intelligence.js';
import {routeFromHash,storiesForRoute} from '../src/digest.js';
const source={name:'Test source',url:'https://example.com/report',kind:'reporting'};
const report={memory_id:'one',story_ids:['s1'],headline:'Example AI model release',summary:'An example model launch',why_it_matters:'Developer context',category:'global_tech',status:'developing',sources:[source],published_at:'2026-12-31T08:00:00Z',entities:['Example AI'],related:[{id:'two',entities:['Example AI']}],first_seen:'2026-12-31',last_seen:'2026-12-31'};
test('new sections route independently of the daily news limit',()=>{
 assert.equal(routeFromHash('#story-memory?event=one').intelligence,true);
 assert.equal(routeFromHash('#startup-radar').key,'startup-radar');
 assert.deepEqual(storiesForRoute([report],routeFromHash('#story-memory')),[]);
});
test('story memory validates links, deduplicates and filters by search/desk',()=>{
 const data=normalizeMemory({schema_version:1,editions:['2026-12-31'],stories:[report,report,{...report,memory_id:'bad',sources:[{...source,url:'javascript:alert(1)'}]},{...report,memory_id:'fact',coverage:'evergreen'}]});
 assert.equal(data.stories.length,1);
 assert.equal(data.stories[0].status,'developing');
 assert.equal(filterMemory(data.stories,'example ai','global_tech').length,1);
 assert.equal(filterMemory(data.stories,'example ai','india').length,0);
 assert.equal(filterMemory(data.stories,'nothing','all').length,0);
});
test('radar only shows source-linked dated reports and filters by geography/company',()=>{
 const event={id:'funding',headline:'Example AI raises funding',amount:'$8M',round:'seed',reported_on:'2026-12-31',sources:[source]};
 const company={id:'one',name:'Example AI',region:'india',events:[event]};
 const data=normalizeRadar({schema_version:1,companies:[company,{...company,id:'bad',events:[{...event,sources:[{...source,url:'ftp://example.com/a'}]}]}]});
 assert.equal(data.companies.length,1);
 assert.equal(filterRadar(data.companies,'$8m','india').length,1);
 assert.equal(filterRadar(data.companies,'example','global').length,0);
});

import {normalizeIndex} from '../src/intelligence.js';
test('compact index rejects invalid counts and maps only safe link metadata',()=>{
 const value=normalizeIndex({schema_version:1,edition:'2026-12-31',story_count:30,company_count:8,current_stories:{fixture:{memory_id:'one',related_count:3}}});
 assert.equal(value.story_count,30);assert.equal(value.current_stories.fixture.related_count,3);
 assert.throws(()=>normalizeIndex({schema_version:1,edition:'2026-12-31',story_count:-1,company_count:8}));
});
