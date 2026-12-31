import {safeHref, CATEGORIES} from './digest.js';

const isoDay = value => typeof value==='string' && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : '';
const words = value => typeof value==='string' ? value : '';
const strings = value => Array.isArray(value) ? value.filter(v=>typeof v==='string'&&v.trim()) : [];
function sources(raw) {
  return (Array.isArray(raw)?raw:[]).flatMap(source=>{
    const url=safeHref(source?.url);
    return url && words(source?.name) ? [{name:source.name,url,kind:words(source.kind)}] : [];
  });
}
export function normalizeMemory(raw) {
  if(raw?.schema_version!==1 || !Array.isArray(raw.stories)) throw new Error('Archive unavailable');
  const seen=new Set();
  const stories=raw.stories.flatMap(story=>{
    const links=sources(story?.sources),id=words(story?.memory_id);
    if(!id||seen.has(id)||!words(story.headline)||!links.length||!Object.hasOwn(CATEGORIES,story.category)||!['confirmed','developing'].includes(story.status)||story.coverage==='evergreen')return [];
    seen.add(id);
    return [{...story,memory_id:id,sources:links,entities:strings(story.entities),story_ids:strings(story.story_ids),related:Array.isArray(story.related)?story.related.filter(r=>words(r?.id)).map(r=>({id:r.id,entities:strings(r.entities)})):[],first_seen:isoDay(story.first_seen),last_seen:isoDay(story.last_seen)}];
  });
  return {first_edition:isoDay(raw.first_edition),last_edition:isoDay(raw.last_edition),editions:strings(raw.editions),stories};
}
export function normalizeRadar(raw) {
  if(raw?.schema_version!==1||!Array.isArray(raw.companies))throw new Error('Radar unavailable');
  const seen=new Set();
  const companies=raw.companies.flatMap(company=>{
    const id=words(company?.id),name=words(company?.name);
    if(!id||!name||seen.has(id))return [];
    const events=(Array.isArray(company.events)?company.events:[]).flatMap(event=>{
      const links=sources(event?.sources);
      if(!words(event?.id)||!words(event?.headline)||!links.length||!isoDay(event.reported_on))return [];
      return [{...event,sources:links,amount:words(event.amount),round:words(event.round),reported_on:isoDay(event.reported_on)}];
    });
    if(!events.length)return [];
    seen.add(id);
    return [{...company,id,name,region:['india','global','unknown'].includes(company.region)?company.region:'unknown',events:events.sort((a,b)=>b.reported_on.localeCompare(a.reported_on))}];
  });
  return {coverage_start:isoDay(raw.coverage_start),updated_at:words(raw.updated_at),companies:companies.sort((a,b)=>b.events[0].reported_on.localeCompare(a.events[0].reported_on))};
}
export function filterMemory(stories,query,desk) {
  const q=query.trim().toLowerCase();
  return stories.filter(s=>(desk==='all'||s.category===desk)&&(!q||[s.headline,s.summary,s.why_it_matters,...s.entities,...strings(s.impact_tags)].join(' ').toLowerCase().includes(q)));
}
export function filterRadar(companies,query,region) {
  const q=query.trim().toLowerCase();
  return companies.filter(c=>(region==='all'||c.region===region)&&(!q||[c.name,...c.events.flatMap(e=>[e.headline,e.amount,e.round])].join(' ').toLowerCase().includes(q)));
}

export function normalizeIndex(raw) {
  if(raw?.schema_version!==1||!isoDay(raw.edition)||!Number.isSafeInteger(raw.story_count)||!Number.isSafeInteger(raw.company_count)||raw.story_count<0||raw.company_count<0)throw new Error('Index unavailable');
  const current_stories=Object.create(null);
  for(const [id,row] of Object.entries(raw.current_stories||{})){
    if(words(id)&&words(row?.memory_id)&&Number.isSafeInteger(row.related_count)&&row.related_count>=0)current_stories[id]={memory_id:row.memory_id,related_count:row.related_count};
  }
  return {edition:raw.edition,story_count:raw.story_count,company_count:raw.company_count,current_stories};
}

export function normalizeHealth(raw) {
  if(raw?.schema_version!==1||!isoDay(raw.edition)||!['healthy','degraded','failed','baseline'].includes(raw.status))throw new Error('Health unavailable');
  return {...raw,mode:words(raw.mode),edition:isoDay(raw.edition),published_edition:isoDay(raw.published_edition),finished_at:words(raw.finished_at),delivery:words(raw.delivery)||'not_attempted',issues:strings(raw.issues),feeds:Object.entries(raw.feeds||{}),models:Array.isArray(raw.models)?raw.models:[]};
}
