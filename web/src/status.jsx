import React from 'react';
import {formatEdition,formatTimestamp} from './digest.js';

export function Status({data,loading,issue,refresh}){
  if(!data)return <p className="notice" role="status">{loading?'Loading newsroom health…':'Newsroom health unavailable.'} {!loading&&<button onClick={refresh}>Retry</button>}</p>;
  const measured=data.mode==='fresh';
  const metrics=[['Latest edition',data.published_edition?formatEdition(data.published_edition):'No edition'],
    ['Feeds responding',measured?data.available_sources+' / '+data.source_count:'Not measured'],
    ['Model calls',measured?data.model_calls+' · '+data.model_failures+' failures':'Not measured'],
    ['Editorial headlines',data.editorial??'Not measured'],
    ['Runtime',measured?data.duration_seconds+'s':'Not measured'],
    ['Delivery',data.delivery.replaceAll('_',' ')]];
  return <section className="intel-section">
    {issue&&<p className="notice">Refresh failed; showing the last loaded report.</p>}
    <div className="intel-intro"><div><p className="kicker">Pipeline reliability</p><h2>{data.status==='healthy'?'Healthy':data.status==='degraded'?'Degraded / partial':data.status==='failed'?'Refresh failed':'Baseline / awaiting first measured run'}</h2><p>Operational health, not a guarantee of editorial accuracy. Failed editions retain the last valid publication. A sent status means SMTP accepted the message, not that it reached an inbox.</p><p className="intel-caption">Run date: {formatEdition(data.edition)} · {data.finished_at?formatTimestamp(data.finished_at):'No measured run yet'} · Mode: {data.mode}</p></div><div className="intel-metric"><strong>{data.stories??'—'}</strong><span>Source-linked cards</span><strong>{data.issues.length}</strong><span>Blocking checks</span></div></div>
    {data.qa&&data.mode==='baseline'&&<p className="notice">Latest isolated QA: {data.qa.available_sources}/{data.qa.source_count} feeds responding; {data.qa.stories} source-linked cards; {data.qa.editorial} editorial; {data.qa.model_failures} model failure(s). This dry run did not publish or email.</p>}
    <div className="radar-grid health-grid">{metrics.map(([label,value])=><article className="radar-card" key={label}><p className="kicker">{label}</p><h3>{String(value)}</h3></article>)}</div>
    {!!data.issues.length&&<div className="notice"><strong>Publication checks:</strong> {data.issues.map(x=>x.replaceAll('_',' ')).join(', ')}</div>}
    {data.feeds.length>0&&<><h2>Sources</h2><div className="health-table"><table><thead><tr><th>Feed</th><th>State</th><th>Records</th><th>Attempts</th><th>Seconds</th></tr></thead><tbody>{data.feeds.map(([name,row])=><tr key={name}><td>{name}</td><td>{row.ok?'Responding':row.error||'Unavailable'}</td><td>{row.records}</td><td>{row.attempts}</td><td>{row.seconds}</td></tr>)}</tbody></table></div></>}
    {data.models.length>0&&<><h2>Model calls</h2><div className="health-table"><table><thead><tr><th>Agent</th><th>Model</th><th>State</th><th>Seconds</th></tr></thead><tbody>{data.models.map((row,i)=><tr key={i}><td>{row.name}</td><td>{row.model}</td><td>{row.ok?'Success':'Fallback / failed'}</td><td>{row.seconds}</td></tr>)}</tbody></table></div></>}
    <p className="intel-caption">Model token usage and scout acceptance, where reported, are included in the raw run report.</p><a className="archive-link" href="health.json" target="_blank" rel="noopener noreferrer">View full run report ↗</a>
  </section>
}
