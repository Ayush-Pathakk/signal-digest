import React,{useState} from 'react';
import {CATEGORIES,dayInIndia,formatEdition} from './digest.js';
import {filterMemory,filterRadar} from './intelligence.js';

function archiveDate(value){const d=new Date(value);return Number.isNaN(d.getTime())?'Date unavailable':formatEdition(dayInIndia(d))}
function Links({sources}) {
  return <ul className="source-list" aria-label="Sources">{sources.map((s,i)=><li key={s.url+i}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.name} ↗</a></li>)}</ul>;
}
function FilterBar({query,setQuery,value,setValue,options,placeholder}) {
  return <div className="intel-controls"><label>Search<input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder={placeholder}/></label><label>Filter<select value={value} onChange={e=>setValue(e.target.value)}>{options.map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label></div>;
}
function DateRange({start,end}) {
  return <p className="intel-caption">{start ? 'Archive started '+formatEdition(start)+(end&&end!==start?' · Latest edition '+formatEdition(end):'') : 'Archive starting with the first available edition.'} · Based on saved source-linked reports, not a comprehensive history.</p>;
}
export function Memory({data,loading,issue,refresh,eventId}) {
  const [query,setQuery]=useState('');
  const [desk,setDesk]=useState('all');
  const [limit,setLimit]=useState(30);
  const [selected,setSelected]=useState(eventId||'');
  if(!data)return <p className="notice" role="status">{loading?'Loading story archive…':'Story archive unavailable.'} {!loading&&<button onClick={refresh}>Try again</button>}</p>;
  const filtered=filterMemory(data.stories,query,desk);
  const indexed=new Map(data.stories.map(s=>[s.memory_id,s]));
  const active=indexed.get(selected);
  const shown=active?[active]:filtered.slice(0,limit);
  return <section className="intel-section">
    {issue&&<p className="notice">Refresh unavailable. Showing last loaded archive.</p>}
    <div className="intel-intro"><div><p className="kicker">Long memory / short headlines</p><h2>Follow the story, not just the headline.</h2><p>Explore earlier reports, their sources and related developments. Shared entities suggest possible context, not proof that one event caused another.</p><DateRange start={data.first_edition} end={data.last_edition}/></div><div className="intel-metric"><strong>{data.stories.length}</strong><span>Archived reports</span><strong>{data.editions.length}</strong><span>Recorded editions</span></div></div>
    <FilterBar query={query} setQuery={v=>{setQuery(v);setSelected('');setLimit(30)}} value={desk} setValue={v=>{setDesk(v);setSelected('');setLimit(30)}} options={[['all','All desks'],...Object.entries(CATEGORIES)]} placeholder="Company, technology or keyword"/>
    {active?<p className="intel-caption"><button onClick={()=>setSelected('')}>← Back to filtered results</button></p>:<p className="intel-caption" role="status">{filtered.length} matching {filtered.length===1?'report':'reports'}</p>}
    {shown.length===0&&<p className="notice">No matching reports. Try a different search or check back after future editions.</p>}
    <div className="timeline">{shown.map(s=><article key={s.memory_id} className="timeline-item">
      <div className="timeline-date"><time>{archiveDate(s.published_at)}</time><span>{CATEGORIES[s.category]}</span></div>
      <div className="timeline-body"><div className="story-meta"><span className={'status '+(s.status==='developing'?'developing':'confirmed')}>{s.status==='developing'?'Developing / unconfirmed':s.feature==='research_paper'?'Research preprint':'Source-linked report'}</span></div>
      <h3>{s.headline}</h3><p>{s.summary}</p><div className="reason"><p className="reason-label">Why it matters</p><p>{s.why_it_matters}</p></div><Links sources={s.sources}/>
      {!!s.entities.length&&<div className="tags">{s.entities.slice(0,8).map(e=><button key={e} onClick={()=>{setSelected('');setQuery(e);setDesk('all');setLimit(30)}}>{e}</button>)}</div>}
      {!!s.related.filter(r=>indexed.has(r.id)).length&&<details className="related"><summary>Earlier related reports</summary><ul>{s.related.filter(r=>indexed.has(r.id)).map(r=>{const other=indexed.get(r.id);return <li key={r.id}><button onClick={()=>{setSelected(r.id);window.scrollTo({top:0,behavior:'smooth'})}}>{other.headline}</button><small>{archiveDate(other.published_at)} · Shared: {(r.entities||[]).join(', ')}</small></li>})}</ul></details>}
      {!!s.revisions?.length&&<details className="related"><summary>Earlier source revisions</summary><ul>{s.revisions.map((revision,i)=><li key={i}><small>{revision.status==='developing'?'Developing / unconfirmed':'Source-linked report'} · seen {formatEdition(revision.last_seen)}</small><p>{revision.headline}</p></li>)}</ul></details>}
      {s.first_seen&&<p className="intel-caption">First seen in edition {formatEdition(s.first_seen)}{s.last_seen&&s.last_seen!==s.first_seen?' · Last seen '+formatEdition(s.last_seen):''}</p>}</div>
    </article>)}</div>
    {!active&&filtered.length>limit&&<button className="more-btn" onClick={()=>setLimit(v=>v+30)}>Load more reports</button>}
  </section>;
}
const regions={india:'India',global:'Global coverage',unknown:'Region not established'};
export function Radar({data,loading,issue,refresh}) {
  const [query,setQuery]=useState('');
  const [region,setRegion]=useState('all');
  const [limit,setLimit]=useState(30);
  if(!data)return <p className="notice" role="status">{loading?'Loading startup radar…':'Startup radar unavailable.'} {!loading&&<button onClick={refresh}>Try again</button>}</p>;
  const filtered=filterRadar(data.companies,query,region);
  return <section className="intel-section">
    {issue&&<p className="notice">Refresh unavailable. Showing last loaded radar.</p>}
    <div className="intel-intro"><div><p className="kicker">Capital / company discovery</p><h2>Follow the money. Find the teams.</h2><p>A growing archive of named AI startup funding announcements. Funding is a research lead, not a confirmed vacancy. Check the company's official careers page before applying.</p><DateRange start={data.coverage_start}/></div><div className="intel-metric"><strong>{data.companies.length}</strong><span>Tracked companies</span><strong>{data.companies.reduce((n,c)=>n+c.events.length,0)}</strong><span>Funding reports</span></div></div>
    <FilterBar query={query} setQuery={v=>{setQuery(v);setLimit(30)}} value={region} setValue={v=>{setRegion(v);setLimit(30)}} options={[['all','All regions'],...Object.entries(regions)]} placeholder="Company, funding amount or round"/>
    <p className="intel-caption" role="status">{filtered.length} matching {filtered.length===1?'company':'companies'} · Report dates are publication dates.</p>
    {!filtered.length&&<p className="notice">No source-backed matches. Future funding announcements will accumulate here.</p>}
    <div className="radar-grid">{filtered.slice(0,limit).map(c=><article className="radar-card" key={c.id}>
      <p className="kicker">{regions[c.region]} / Funding</p><h3>{c.name}</h3>
      {c.events.map((event,i)=><div className={'funding-event '+(i?'older-event':'')} key={event.id}><p className="funding-amount">{event.amount||'Amount not stated'}</p><p className="intel-caption">{event.round||'Round not stated'} · {formatEdition(event.reported_on)}</p><p>{event.headline}</p><Links sources={event.sources}/></div>)}
      <p className="intel-caption hiring-status">Hiring not verified · research lead only</p>
    </article>)}</div>
    {filtered.length>limit&&<button className="more-btn" onClick={()=>setLimit(v=>v+30)}>Load more companies</button>}
  </section>;
}
