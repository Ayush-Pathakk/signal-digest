import {CATEGORIES,dayInIndia,safeHref} from './digest.js';
export const READER_KEY='signal-digest-reader-v1';
export const ROLES=[{id:'student',label:'Student',detail:'Learning, papers and career leads.'},{id:'engineer',label:'Engineer',detail:'Models, architectures and applied AI.'},{id:'founder',label:'Founder',detail:'Markets, products and funding.'},{id:'investor',label:'Investor',detail:'Capital, sectors and commercial strategy.'},{id:'enthusiast',label:'Curious reader',detail:'A balanced view of the biggest developments.'}];
export const TOPICS=[{id:'models',label:'Models & engineering',detail:'Releases and developer updates'},{id:'research',label:'AI research',detail:'Papers, preprints and architectures'},{id:'business',label:'AI business & capital',detail:'Companies, funding and commercial strategy'},{id:'india',label:'India',detail:'Indian AI, startups and policy'},{id:'opportunities',label:'Careers & opportunities',detail:'Career-related reports, not verified job listings'},{id:'impact',label:'AI impact & policy',detail:'Industry, regulation and implications'},{id:'watches',label:'Watches',detail:'Horology and watchmaking'}];
const MAX_BOOKMARKS=120,MAX_READ=1500,MAX_WATCH=24;
const validId=v=>typeof v==='string'&&v.trim()&&v.length<=180&&!/[\u0000-\u001f\u007f]/.test(v);
const text=(s,max=400)=>typeof s==='string'?s.trim().slice(0,max):'';
const uniq=(a,limit)=>[...new Set(a)].slice(0,limit);
const ids=(raw,limit)=>Array.isArray(raw)?uniq(raw.filter(validId),limit):[];
function day(value){
  if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(value))return '';
  const d=new Date(value+'T00:00:00Z');return !Number.isNaN(d.getTime())&&d.toISOString().slice(0,10)===value?value:'';
}
function dateTime(value){const d=typeof value==='string'?new Date(value):new Date(NaN);return Number.isNaN(d.getTime())?'':d.toISOString()}
export function defaultReader(){return {schema_version:1,onboarded:false,role:'',topics:[],minutes:5,watchlist:[],bookmarks:[],read:[],lastVisit:'',previousVisit:''}}
const keyword=raw=>text(raw,80).replace(/\s+/g,' ');
export function storyAliases(s){return uniq([s?.id,s?.memory_id,...(Array.isArray(s?.story_ids)?s.story_ids:[]),...(Array.isArray(s?.aliases)?s.aliases:[])].filter(validId),30)}
export function snapshotStory(s){
  const aliases=storyAliases(s);
  if(!aliases.length||!text(s?.headline)||!Object.hasOwn(CATEGORIES,s?.category)||!['confirmed','developing'].includes(s?.status))return null;
  const sources=(Array.isArray(s.sources)?s.sources:[]).flatMap(source=>{
    const url=typeof source?.url==='string'&&source.url.length<=2000?safeHref(source.url):null,name=text(source?.name,100);
    return url&&name?[{name,url,kind:['primary','reporting','social','reference'].includes(source.kind)?source.kind:'reference'}]:[];
  }).slice(0,6);
  if(!sources.length)return null;
  return {id:aliases[0],aliases,headline:text(s.headline,300),summary:text(s.summary,1400),why_it_matters:text(s.why_it_matters,700),category:s.category,status:s.status,score:Number.isFinite(s.score)?Math.max(0,Math.min(100,s.score)):0,coverage:['editorial','additional','evergreen'].includes(s.coverage)?s.coverage:'editorial',feature:text(s.feature,50)||'news',published_at:dateTime(s.published_at),sources,impact_tags:ids(s.impact_tags,16),entities:ids(s.entities,16),first_seen:day(s.first_seen)};
}
function sameStory(a,b){const known=new Set(storyAliases(a));return storyAliases(b).some(id=>known.has(id))}
export function normalizeReader(raw){
  if(!raw||raw.schema_version!==1)return defaultReader();
  const p=defaultReader();
  p.onboarded=raw.onboarded===true;p.role=ROLES.some(r=>r.id===raw.role)?raw.role:'';p.topics=ids(raw.topics,TOPICS.length).filter(id=>TOPICS.some(t=>t.id===id));p.minutes=[3,5,10].includes(raw.minutes)?raw.minutes:5;
  const terms=new Set();for(const entry of Array.isArray(raw.watchlist)?raw.watchlist.slice(0,100):[]){const k=keyword(entry);if(k&&!terms.has(k.toLowerCase())){terms.add(k.toLowerCase());p.watchlist.push(k)}if(p.watchlist.length===MAX_WATCH)break}
  for(const entry of Array.isArray(raw.bookmarks)?raw.bookmarks.slice(0,MAX_BOOKMARKS*2):[]){const story=snapshotStory(entry);if(story&&!p.bookmarks.some(s=>sameStory(s,story)))p.bookmarks.push(story);if(p.bookmarks.length===MAX_BOOKMARKS)break}
  p.read=ids(raw.read,MAX_READ);p.lastVisit=day(raw.lastVisit);const previous=day(raw.previousVisit);p.previousVisit=previous&&p.lastVisit&&previous<p.lastVisit?previous:'';
  return p;
}
export function readerStorageKey(accountKey='guest'){
  if(typeof accountKey!=='string'||!accountKey.trim()||accountKey==='guest')return READER_KEY;
  return READER_KEY+':account:'+encodeURIComponent(accountKey.slice(0,256));
}
export function loadReader(storage,accountKey='guest'){
  try{const target=storage??globalThis.localStorage;const value=target?.getItem(readerStorageKey(accountKey));return value&&value.length<1_500_000?normalizeReader(JSON.parse(value)):defaultReader()}catch{return defaultReader()}
}
export function saveReader(reader,storage,accountKey='guest'){try{const target=storage??globalThis.localStorage;if(!target)return false;target.setItem(readerStorageKey(accountKey),JSON.stringify(normalizeReader(reader)));return true}catch{return false}}
export function recordVisit(reader,today=dayInIndia()){
  const current=day(today);if(!current||reader.lastVisit&&current<=reader.lastVisit)return reader;
  return {...reader,lastVisit:current,previousVisit:reader.lastVisit||''};
}
export function updatePreferences(reader,preferences){
  const p=normalizeReader({...reader,...preferences,schema_version:1});return {...reader,onboarded:true,role:p.role,topics:p.topics,minutes:p.minutes};
}
export function resetPreferences(reader){return {...reader,onboarded:false,role:'',topics:[],minutes:5}}
export function hasRead(reader,story){return storyAliases(story).some(id=>reader.read.includes(id))}
export function toggleRead(reader,story){
  const aliases=storyAliases(story);if(!aliases.length)return reader;
  const keys=new Set(aliases),read=reader.read.filter(id=>!keys.has(id));return {...reader,read:hasRead(reader,story)?read:uniq([...aliases,...read],MAX_READ)};
}
export function isSaved(reader,story){return reader.bookmarks.some(saved=>sameStory(saved,story))}
export function toggleBookmark(reader,story){
  if(isSaved(reader,story))return {...reader,bookmarks:reader.bookmarks.filter(saved=>!sameStory(saved,story))};
  if(reader.bookmarks.length>=MAX_BOOKMARKS)return reader;
  const snap=snapshotStory(story);return snap?{...reader,bookmarks:[snap,...reader.bookmarks]}:reader;
}
export function addWatch(reader,raw){
  const term=keyword(raw);if(!term||!words(term)||reader.watchlist.length>=MAX_WATCH||reader.watchlist.some(k=>k.toLowerCase()===term.toLowerCase()))return reader;
  return {...reader,watchlist:[...reader.watchlist,term]};
}
export function removeWatch(reader,term){return {...reader,watchlist:reader.watchlist.filter(k=>k.toLowerCase()!==String(term).toLowerCase())}}
const words=s=>String(s??'').toLowerCase().normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export function matchingKeywords(story,list){
  const haystack=' '+words([story.headline,story.summary,...(story.entities||[]),...(story.impact_tags||[])].join(' '))+' ';
  return list.filter(term=>{const token=words(term);return Boolean(token)&&haystack.includes(' '+token+' ')});
}
export function topicMatches(story,id){
  const tags=story.impact_tags||[];
  switch(id){
    case 'models':return story.category==='global_tech'||tags.includes('developers');
    case 'research':return ['research_paper','architecture'].includes(story.feature);
    case 'business':return story.category==='global_business'||tags.includes('capital');
    case 'india':return story.category==='india'||tags.includes('india');
    case 'opportunities':return tags.includes('jobs')||story.feature==='funding_watch';
    case 'impact':return tags.some(t=>['industry','policy'].includes(t));
    case 'watches':return story.category==='watches';
    default:return false;
  }
}
const roleTopics={student:['research','models','opportunities','india'],engineer:['models','research','impact'],founder:['business','india','impact'],investor:['business','india'],enthusiast:[]};
export function preferenceScore(story,reader){
  const interests=reader.topics.filter(id=>topicMatches(story,id)).length,role=(roleTopics[reader.role]||[]).filter(id=>topicMatches(story,id)).length,watch=matchingKeywords(story,reader.watchlist).length;
  return (Number.isFinite(story.score)?story.score:0)+(story.coverage==='editorial'?18:story.coverage==='evergreen'?-24:0)+interests*15+role*5+Math.min(3,watch)*20;
}
export function estimateReadingSeconds(story){const count=[story.headline,story.summary,story.why_it_matters].join(' ').trim().split(/\s+/).filter(Boolean).length;return Math.max(25,Math.ceil(count/200*60+8))}
export function briefing(stories,reader){
  const ranked=stories.filter(s=>s.coverage!=='evergreen'||reader.topics.includes('watches')||matchingKeywords(s,reader.watchlist).length).filter(s=>!hasRead(reader,s)).sort((a,b)=>preferenceScore(b,reader)-preferenceScore(a,reader)||String(a.id).localeCompare(String(b.id)));
  let seconds=0;const selected=[];for(const story of ranked){const estimate=estimateReadingSeconds(story);if(seconds+estimate<=reader.minutes*60){selected.push(story);seconds+=estimate}}
  return {stories:selected,seconds,available:ranked.length};
}
function mergeAvailable(digest,memory){
  const current=(digest?.stories||[]).map(snapshotStory).filter(Boolean),archived=(memory?.stories||[]).map(snapshotStory).filter(Boolean);
  const archiveByAlias=new Map();for(const story of archived)for(const alias of storyAliases(story))if(!archiveByAlias.has(alias))archiveByAlias.set(alias,story);
  const rows=[],known=new Set();
  function append(story,firstSeen,current){
    const aliases=storyAliases(story);const alreadyKnown=aliases.some(alias=>known.has(alias));
    for(const alias of aliases)known.add(alias);
    if(!alreadyKnown)rows.push({story,firstSeen,current});
  }
  for(const story of current){
    const a=storyAliases(story).map(alias=>archiveByAlias.get(alias)).find(Boolean);
    append(a?{...story,memory_id:a.id,aliases:uniq([...story.aliases,...a.aliases],30),first_seen:a.first_seen}:story,a?.first_seen||'',true);
  }
  for(const story of archived)append(story,story.first_seen,false);
  return rows;
}
export function currentStoriesForReader(digest,memory){
  return mergeAvailable(digest,memory).filter(row=>row.current).map(row=>row.story);
}
export function catchUp(digest,memory,reader){
  const cutoff=reader.previousVisit,firstVisit=!cutoff,readIds=new Set(reader.read),rows=mergeAvailable(digest,firstVisit?null:memory).filter(row=>row.story.coverage!=='evergreen'&&!storyAliases(row.story).some(id=>readIds.has(id)));
  const relevant=rows.filter(row=>firstVisit?row.current:row.firstSeen?row.firstSeen>=cutoff:row.current&&day(digest?.edition)>=cutoff);
  const stories=relevant.sort((a,b)=>preferenceScore(b.story,reader)-preferenceScore(a.story,reader)||String(b.story.published_at).localeCompare(String(a.story.published_at))).map(row=>row.story);
  return {stories,cutoff,firstVisit,archiveAvailable:!firstVisit&&Boolean(memory),archiveCount:!firstVisit?memory?.stories?.length||0:0};
}
export function followedStories(digest,memory,reader){
  if(!reader.watchlist.length)return [];
  return mergeAvailable(digest,memory).flatMap(({story,current})=>{const matches=matchingKeywords(story,reader.watchlist);return matches.length?[{story,matches,current}]:[]}).sort((a,b)=>Number(b.current)-Number(a.current)||String(b.story.published_at).localeCompare(String(a.story.published_at)));
}
