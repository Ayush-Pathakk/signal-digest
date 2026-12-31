import React,{useEffect,useState,useCallback} from 'react';
import {CATEGORIES,formatEdition,formatTimestamp} from './digest.js';
import {ROLES,TOPICS,loadReader,saveReader,recordVisit,updatePreferences,resetPreferences,hasRead,toggleRead,isSaved,toggleBookmark,addWatch,removeWatch,briefing,catchUp,followedStories,currentStoriesForReader} from './reader.js';
import './reader.css';

export function useReader(accountKey='guest'){
  const bucket=typeof accountKey==='string'&&accountKey.trim()?accountKey:'guest';
  const readBucket=()=>recordVisit(loadReader(undefined,bucket));
  const [entry,setEntry]=useState(()=>({bucket,reader:readBucket()}));
  const [persistence,setPersistence]=useState({bucket,ok:null});
  const reader={...(entry.bucket===bucket?entry.reader:readBucket()),storageAvailable:persistence.bucket===bucket?persistence.ok:null};
  useEffect(()=>{
    if(entry.bucket!==bucket){setEntry({bucket,reader:readBucket()});return}
    const ok=saveReader(entry.reader,undefined,bucket);
    setPersistence(previous=>previous.bucket===bucket&&previous.ok===ok?previous:{bucket,ok});
  },[entry,bucket]);
  const setReader=useCallback(update=>setEntry(previous=>{
    const current=previous.bucket===bucket?previous.reader:recordVisit(loadReader(undefined,bucket));
    return {bucket,reader:typeof update==='function'?update(current):update};
  }),[bucket]);
  return [reader,setReader];
}
function Choice({label,detail,selected,onChange,type='checkbox',name,value}){
  return <label className={'reader-choice'+(selected?' selected':'')}><input type={type} name={name} value={value} checked={selected} onChange={onChange}/><span><strong>{label}</strong>{detail&&<small>{detail}</small>}</span></label>;
}
export function Onboarding({reader,setReader,onDone=()=>{window.location.hash='reader'}}){
  const [role,setRole]=useState(reader.role),[topics,setTopics]=useState(reader.topics),[minutes,setMinutes]=useState(reader.minutes);
  const toggle=id=>setTopics(previous=>previous.includes(id)?previous.filter(x=>x!==id):[...previous,id]);
  const finish=event=>{event.preventDefault();setReader(previous=>updatePreferences(previous,{role,topics,minutes}));onDone()};
  const skip=()=>{setReader(previous=>({...previous,onboarded:true}));onDone()};
  return <section className="reader-onboarding reader-section">
    <div className="reader-intro"><div><p className="kicker">Your daily signal</p><h2>Make the newsroom yours.</h2><p>Pick the stories you care about, set your reading budget, and start a briefing that fits your day. Everything is optional.</p></div><span className="reader-badge">Guest-friendly · No email required</span></div>
    <form className="reader-form" onSubmit={finish}>
      <fieldset><legend><span>01</span> What's your focus?</legend><p className="reader-help">Choose the role that best describes what you want to follow, or keep it general.</p>
        <div className="reader-choice-grid"><Choice label="General" detail="Default editorial ranking." name="role" value="" type="radio" selected={!role} onChange={()=>setRole('')}/>{ROLES.map(item=><Choice key={item.id} {...item} name="role" value={item.id} type="radio" selected={role===item.id} onChange={()=>setRole(item.id)}/>)}</div>
      </fieldset>
      <fieldset><legend><span>02</span> What interests you?</legend><p className="reader-help">Select any combination. You can still browse every public section.</p>
        <div className="reader-choice-grid">{TOPICS.map(item=><Choice key={item.id} {...item} selected={topics.includes(item.id)} onChange={()=>toggle(item.id)}/>)}</div>
      </fieldset>
      <fieldset><legend><span>03</span> How much time do you have?</legend><p className="reader-help">Estimated summary-reading budget; original articles take longer.</p>
        <div className="reader-time-grid">{[3,5,10].map(value=><Choice key={value} name="minutes" value={value} type="radio" label={value+' min'} detail={value===3?'Quick scan':value===5?'Daily briefing':'More depth'} selected={minutes===value} onChange={()=>setMinutes(value)}/>)}</div>
      </fieldset>
      <p className="reader-help">{reader.storageAvailable===false?'Browser storage is unavailable. Changes may be lost on reload.':'These preferences are stored in this browser for this profile.'} No automatic alerts or social posts.</p>
      <div className="reader-form-actions"><button className="reader-primary" type="submit">Start my briefing →</button><button type="button" className="reader-secondary" onClick={skip}>{reader.onboarded?'Keep current preferences':'Skip for now'}</button><button type="button" className="reader-text-btn" onClick={()=>{setRole('');setTopics([]);setMinutes(5)}}>Reset choices</button></div>
    </form>
  </section>;
}
export function ReaderActions({story,reader,setReader}){
  if(!reader||!story||!setReader)return null;
  const saved=isSaved(reader,story),read=hasRead(reader,story);
  return <div className="reader-actions"><button type="button" aria-pressed={saved} disabled={!saved&&reader.bookmarks.length>=120} title={!saved&&reader.bookmarks.length>=120?'Saved list is full; remove one first':undefined} onClick={()=>setReader(previous=>toggleBookmark(previous,story))}>{saved?'✓ Saved':'+ Save'}</button><button type="button" aria-pressed={read} onClick={()=>setReader(previous=>toggleRead(previous,story))}>{read?'✓ Read':'Mark read'}</button></div>;
}
function ReaderCard({story,reader,setReader,extra}){
  const status=story.status==='developing'?'Developing / unconfirmed':story.coverage==='evergreen'?'Evergreen fact':story.feature==='research_paper'?'Research preprint':story.coverage==='additional'?'Additional coverage':'Editorial selection';
  return <article className="reader-card"><div className="reader-card-meta"><span className="kicker">{CATEGORIES[story.category]}</span><span className={'status '+(story.status==='developing'?'developing':'confirmed')}>{status}</span></div>
    {extra&&<p className="reader-help">{extra}</p>}<h3>{story.headline}</h3><p>{story.summary}</p>{story.why_it_matters&&<div className="reason"><p className="reason-label">Why it matters</p><p>{story.why_it_matters}</p></div>}
    <ul className="source-list">{story.sources.map((source,i)=><li key={source.url+i}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.name} ↗</a></li>)}</ul>
    <ReaderActions story={story} reader={reader} setReader={setReader}/>{story.published_at&&<p className="story-time">Originally published: {formatTimestamp(story.published_at)}</p>}
  </article>;
}
function StoryList({stories,reader,setReader,empty,renderExtra}){
  const [limit,setLimit]=useState(12);
  return stories.length?<><div className="reader-card-grid">{stories.slice(0,limit).map((story,i)=><ReaderCard key={story.id} story={story} reader={reader} setReader={setReader} extra={renderExtra?.(story,i)}/>)}</div>{stories.length>limit&&<button type="button" className="reader-secondary reader-load" onClick={()=>setLimit(n=>n+12)}>Show more ({stories.length-limit} remaining)</button>}</>:<p className="reader-empty">{empty}</p>;
}
const TABS=[['briefing','My briefing'],['catch-up','Catch me up'],['saved','Saved stories'],['following','Following']];
function PanelHeading({kicker,title,description,count,label}){
  return <header className="reader-panel-heading"><div><p className="kicker">{kicker}</p><h2>{title}</h2><p>{description}</p></div><div className="reader-panel-stat"><strong>{count}</strong><span>{label}</span></div></header>;
}
export function ReaderDashboard({reader,setReader,digest,memory,archiveCount,archiveLoading}){
  const [tab,setTab]=useState('briefing'),[keyword,setKeyword]=useState(''),[watchMessage,setWatchMessage]=useState(''),[notice,setNotice]=useState('');
  const report=briefing(currentStoriesForReader(digest,memory),reader),catchup=catchUp(digest,memory,reader),following=followedStories(digest,memory,reader);
  const matching=new Map(following.map(row=>[row.story.id,row]));
  const role=ROLES.find(r=>r.id===reader.role)?.label||'General',mins=Math.ceil(report.seconds/60);
  function addKeyword(event){
    event.preventDefault();const next=addWatch(reader,keyword);
    if(next===reader){setWatchMessage(keyword.trim()?'Enter a distinct readable term, or remove an existing one if your list is full.':'Enter a company, technology or topic.');return}
    setReader(previous=>addWatch(previous,keyword));setKeyword('');setWatchMessage('Added to your watchlist.');
  }
  const cached=typeof archiveCount==='number'?archiveCount:null;
  return <section className="reader-section">
    <div className="reader-intro"><div><p className="kicker">Your reading desk</p><h2>Know more. Scroll less.</h2><p>{reader.onboarded?'A tailored briefing, missed developments, saved reading and topics you follow.':'Choose your preferences or explore the default briefing.'}</p>
      <p className="reader-help">{digest?'Latest available edition: '+formatEdition(digest.edition)+'.':'No edition loaded yet.'} {reader.storageAvailable===false?'Browser storage is unavailable; changes may be lost on reload.':'Preferences and saved reading are local to this browser and profile.'}</p>
      <div className="reader-pills"><span>{role}</span><span>{reader.minutes}-minute budget</span><span>{reader.topics.length} interests</span></div></div><div className="reader-intro-actions"><a className="reader-primary" href="#onboarding">{reader.onboarded?'Edit preferences':'Personalize my briefing'} →</a><a href="#home">Browse public edition ↗</a></div></div>
    <nav className="reader-tabs" aria-label="Reader dashboard sections">{TABS.map(([key,label])=><button type="button" key={key} aria-pressed={tab===key} className={tab===key?'active':''} onClick={()=>setTab(key)}>{label}{key==='saved'?' ('+reader.bookmarks.length+')':''}</button>)}</nav>
    {tab==='briefing'&&<div className="reader-tab-panel" key={tab}><PanelHeading kicker="Personalized ordering" title="Your briefing" description="Prioritized by your interests, selected role, and current editorial score. Previously marked-read stories are excluded." count={report.stories.length} label={'stories · '+(mins||0)+' min est.'}/><p className="reader-help">Estimate covers card summaries and context, not linked articles. {report.available>report.stories.length?'More unread reports are available in the public sections.':''}</p><StoryList stories={report.stories} reader={reader} setReader={setReader} empty={digest?'No unread stories fit this briefing. Browse the public edition or mark previously read stories unread.':'Your briefing will appear when the latest public edition loads.'}/></div>}
    {tab==='catch-up'&&<div className="reader-tab-panel" key={tab}><PanelHeading kicker="Your available history" title="Catch me up" description={catchup.firstVisit?'First recorded visit on this browser. Showing unread reports from the latest available edition.':('Reports first archived on or after your previous recorded visit day ('+formatEdition(catchup.cutoff)+'), plus new reports from the latest edition. Previously marked-read reports are excluded.')} count={catchup.stories.length} label="unread reports"/>
      <p className="reader-help">{!catchup.firstVisit&&catchup.archiveAvailable?'Checked '+catchup.archiveCount+' source-linked archive reports.':'Only the latest available edition has been checked.'} {!catchup.firstVisit&&!catchup.archiveAvailable&&archiveLoading?'Archive is loading. ':!catchup.firstVisit&&!catchup.archiveAvailable&&cached!==null?'Archive index lists '+cached+' reports, but their content is not loaded. ':''} Read history retains up to 1,500 recent marked identifiers. This is not a complete record of all news or reading history.</p><StoryList stories={catchup.stories} reader={reader} setReader={setReader} empty="No additional unread reports in available history."/></div>}
    {tab==='saved'&&<div className="reader-tab-panel" key={tab}><PanelHeading kicker="Read on your terms" title="Saved stories" description="Save up to 120 cards for later. Saved cards remain after the daily edition refreshes, but original source links may change." count={reader.bookmarks.length} label="saved locally"/><StoryList stories={reader.bookmarks} reader={reader} setReader={setReader} empty="No saved stories yet. Use Save on any story to build your reading list."/></div>}
    {tab==='following'&&<div className="reader-tab-panel" key={tab}><PanelHeading kicker="Keep an eye on what matters" title="My watchlist" description="Follow companies, technologies or keywords. Matching uses available report text, not a comprehensive monitoring service." count={reader.watchlist.length} label="followed terms"/><form className="reader-follow-form" onSubmit={addKeyword}><label htmlFor="watch-keyword">Company or topic</label><div><input id="watch-keyword" value={keyword} onChange={e=>{setKeyword(e.target.value);setWatchMessage('')}} placeholder="e.g. NVIDIA, AI agents, India" maxLength={80}/><button type="submit" className="reader-primary">+ Follow</button></div></form><p className="reader-help" aria-live="polite">{watchMessage||'Saved on this browser; no push notifications or email alerts.'}</p><div className="reader-watchlist">{reader.watchlist.map(term=><button type="button" key={term} aria-label={'Remove '+term} onClick={()=>setReader(previous=>removeWatch(previous,term))}>{term} ×</button>)}</div>
      <p className="reader-help">{following.length} matching {following.length===1?'report':'reports'} in {memory?'the latest available edition and loaded archive':'the latest available edition'}.</p><StoryList stories={following.map(row=>row.story)} reader={reader} setReader={setReader} renderExtra={story=>(matching.get(story.id)?.current?'Current edition':'Archived report')+' · Matches: '+(matching.get(story.id)?.matches.join(', ')||'')} empty={reader.watchlist.length?'No matching reports in the available content.':'Add a term to begin following developments.'}/></div>}
    <section className="reader-local-settings"><div><p className="kicker">Reading preferences</p><p>Reset role, interests and reading budget without deleting saved or read stories.</p></div><button type="button" className="reader-secondary" onClick={()=>{setReader(previous=>resetPreferences(previous));setNotice('Preferences reset. Saved and read stories are unchanged.')}}>Reset preferences</button><p className="reader-help" aria-live="polite">{notice}</p></section>
  </section>;
}
