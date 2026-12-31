import React,{useCallback,useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {CATEGORIES,ROUTES,dayInIndia,formatEdition,formatTimestamp,normalizeDigest,routeFromHash,storiesForRoute} from './digest.js';
import './style.css';
import './intelligence.css';
import {Memory,Radar} from './intel.jsx';
import {Status} from './status.jsx';
import {normalizeMemory,normalizeRadar,normalizeIndex,normalizeHealth} from './intelligence.js';
import {Landing,Privacy,roman} from './landing.jsx';
import {useTheme} from './theme.js';
import {useReader,Onboarding,ReaderDashboard,ReaderActions} from './reader.jsx';
import {useReaderAuth,AccountPage} from './auth.jsx';
import './product.css';
import './compact.css';

function Arrow(){return <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9" fill="none" stroke="currentColor" strokeWidth="1.6"/></svg>}
function BrandMark(){return <svg viewBox="0 0 48 48" width="42" height="42" aria-hidden="true"><rect width="48" height="48" fill="currentColor" rx="3"/><path d="M8 33h9V15h10v18h13" fill="none" stroke="#E9E4DC" strokeWidth="3.8"/><circle cx="37" cy="15" r="3.5" fill="#C7A353"/></svg>}
const FEATURE_LABELS={research_paper:"Research paper / preprint",architecture:"Architecture & model release",funding_watch:"Funding watchlist",case_study:"Industry case study",industry_insight:"Industry insight",developing:"Developing report"};
function Story({story,number,lead,impact,archive,reader,setReader}){
  return <article className={'story '+(lead?'story-lead':'')}>
    <div className="story-top"><span className="story-number" aria-hidden="true">{roman(number)}</span>
      <div className="story-meta"><span className="category-name">{CATEGORIES[story.category]}</span>
        {story.coverage==='evergreen'?<span className="status confirmed">Evergreen fact</span>:story.status==='developing'?<span className="status developing">Unconfirmed / developing</span>:<span className="status confirmed">{story.coverage==='additional'?(FEATURE_LABELS[story.feature]||'Additional coverage'):'Confirmed'}</span>}</div>
    </div>
    <h2 className="story-title">{story.headline}</h2>
    <p className="story-summary">{story.summary}</p>
    <div className={'reason '+(impact?'reason-feature':'')}><p className="reason-label">Why it matters</p><p>{story.why_it_matters}</p></div>
    <ul className="source-list" aria-label="Sources">{story.sources.map((source,i)=><li key={source.url+i}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.name}<Arrow/></a><span className="source-kind">{source.kind==='primary'?'Original':source.kind==='social'?'Social':source.kind==='reference'?'Reference':'Reporting'}</span></li>)}</ul>
    <ReaderActions story={archive?.memory_id?{...story,memory_id:archive.memory_id}:story} reader={reader} setReader={setReader}/>
    {story.published_at&&<p className="story-time">{story.coverage==='evergreen'?'Reference feature, not breaking news':(story.coverage==='additional'?(story.feature==='funding_watch'?'Latest funding report: ':story.feature==='research_paper'?'Preprint date: ':'Originally published: '):'')+formatTimestamp(story.published_at)}</p>}
    {(story.evidence_anchor||story.impact_tags.length>0||archive)&&<details className="story-context"><summary>More context</summary>
      {story.evidence_anchor&&<p className="context-evidence"><strong>Source evidence: </strong>{story.evidence_anchor}</p>}
      {story.impact_tags.length>0&&<div className="tags" aria-label="Impact topics">{story.impact_tags.slice(0,6).map((tag,i)=><span key={tag+i}>{tag}</span>)}</div>}
      {archive&&<a className="archive-link" href={'#story-memory?event='+encodeURIComponent(archive.memory_id)}>Story memory {archive.related_count?'· '+archive.related_count+' earlier related reports':'· View archive'} <Arrow/></a>}
    </details>}
  </article>
}
function EmptyState({heading,text,refresh,loading}){return <section className="empty-edition"><span className="empty-index" aria-hidden="true">—</span><div><h2>{heading}</h2><p>{text}</p><button type="button" onClick={refresh} disabled={loading}>Check again <span aria-hidden="true">↻</span></button></div></section>}
const SHORT_LABELS={home:'Today',reader:'My Briefing','global-tech':'Global AI','global-business':'Business',india:'India',impact:'Impact',watches:'Watches'};
function Navigation({route,hash,account}){
  const menu=useRef(null),trigger=useRef(null);
  const close=()=>{if(menu.current)menu.current.open=false};
  useEffect(()=>{close()},[hash]);
  useEffect(()=>{
    const dismiss=event=>{if(menu.current?.open&&!menu.current.contains(event.target))close()};
    const escape=event=>{if(event.key==='Escape'&&menu.current?.open){close();trigger.current?.focus()}};
    document.addEventListener('pointerdown',dismiss);
    document.addEventListener('keydown',escape);
    return()=>{document.removeEventListener('pointerdown',dismiss);document.removeEventListener('keydown',escape)};
  },[]);
  const link=item=><a key={item.key} href={'#'+item.key} aria-current={item.key===route.key?'page':undefined} onClick={close}>{SHORT_LABELS[item.key]||item.label}</a>;
  const primary=ROUTES.filter(item=>['home','reader'].includes(item.key));
  const desks=ROUTES.filter(item=>['global-tech','global-business','india','impact','watches'].includes(item.key));
  const extras=ROUTES.filter(item=>['story-memory','startup-radar','status'].includes(item.key));
  return <nav className="compact-nav" aria-label="Sections">
    <div className="primary-nav">{primary.map(link)}</div>
    <div className="desktop-desks">{desks.map(link)}</div>
    <details className="section-menu" ref={menu}>
      <summary ref={trigger}><span className="menu-icon" aria-hidden="true">&#9776;</span> Sections</summary>
      <div className="section-menu-panel">
        <div className="mobile-desks">{desks.map(link)}</div>
        <div className="menu-group">{extras.map(link)}</div>
        <div className="menu-group account-links">{account?.user?<><a href="#reader" onClick={close}>My profile</a><button type="button" onClick={async()=>{close();try{await account.signOut();window.location.hash='#landing'}catch{window.location.hash='#login'}}}>Sign out</button></>:<><a href="#login" onClick={close}>Log in</a><a href="#signup" onClick={close}>Sign up</a></>}</div>
      </div>
    </details>
  </nav>;
}
function App(){
  const account=useReaderAuth();
  const accountKey=account?.user?.uid||'guest';
  const [reader,setReader]=useReader(accountKey);
  const [theme,toggleTheme]=useTheme();
  const [route,setRoute]=useState(()=>routeFromHash(window.location.hash));
  const [hash,setHash]=useState(window.location.hash);
  const [today,setToday]=useState(()=>dayInIndia());
  const [state,setState]=useState({digest:null,issue:'',loading:true});
  const [intel,setIntel]=useState({index:null,memory:null,radar:null,health:null,loading:true,issues:{}});
  const refreshIntel=useCallback(async()=>{
    setIntel(previous=>({...previous,loading:true}));
    const read=async(name,normalize)=>{
      const response=await fetch(new URL(name,document.baseURI),{cache:'no-store',signal:AbortSignal.timeout(12000)});
      if(!response.ok)throw new Error('Unavailable');
      return normalize(await response.json());
    };
    const active=routeFromHash(window.location.hash).key;
    const tasks=[['index',read('intelligence-index.json',normalizeIndex)],['health',read('health.json',normalizeHealth)]];
    if(active==='story-memory'||active==='reader')tasks.push(['memory',read('story-memory.json',normalizeMemory)]);
    if(active==='startup-radar')tasks.push(['radar',read('startup-radar.json',normalizeRadar)]);
    const results=await Promise.allSettled(tasks.map(t=>t[1]));
    setIntel(previous=>{
      const next={...previous,loading:false,issues:{...previous.issues}};
      results.forEach((result,i)=>{const key=tasks[i][0];next.issues[key]=result.status==='rejected';if(result.status==='fulfilled')next[key]=result.value});
      return next;
    });
  },[]);
  const refresh=useCallback(async()=>{
    setToday(dayInIndia());
    refreshIntel();
    setState(previous=>({...previous,loading:true}));
    try{
      const result=await fetch(new URL('digest.json',document.baseURI),{cache:'no-store',signal:AbortSignal.timeout(12000)});
      if(!result.ok)throw new Error('Not available');
      setState({digest:normalizeDigest(await result.json()),issue:'',loading:false});
    }catch{setState(previous=>({digest:previous.digest,issue:'The edition could not be refreshed.',loading:false}))}
  },[refreshIntel]);
  useEffect(()=>{
    const handleHash=()=>{setHash(window.location.hash);setRoute(routeFromHash(window.location.hash));refreshIntel();window.scrollTo({top:0,behavior:'instant'})};
    window.addEventListener('hashchange',handleHash);
    const interval=window.setInterval(refresh,5*60*1000);
    const handleVisibility=()=>{if(!document.hidden)refresh()};
    document.addEventListener('visibilitychange',handleVisibility);refresh();
    return()=>{window.removeEventListener('hashchange',handleHash);document.removeEventListener('visibilitychange',handleVisibility);window.clearInterval(interval)};
  },[refresh]);
  useEffect(()=>{document.title=route.key==='home'?"Signal Digest — Today's Edition":route.label+' — Signal Digest'},[route]);
  const digest=state.digest?.edition<=today?state.digest:null;
  const all=digest?.stories||[];
  const stories=storiesForRoute(all,route);
  const count=item=>item.key==='status'?intel.health?.stories:item.key==='story-memory'?(intel.index?.story_count??intel.memory?.stories.length):item.key==='startup-radar'?(intel.index?.company_count??intel.radar?.companies.length):storiesForRoute(all,item).length;
  const displayCount=item=>count(item)==null?'—':String(count(item)).padStart(2,'0');
  const guestRoute=()=>{window.location.hash=reader.onboarded?'#reader':'#onboarding'};
  return <>
    <a href="#main-content" className="skip-link" onClick={event=>{event.preventDefault();document.getElementById('main-content')?.focus()}}>Skip to news</a>
    <div className={"page-shell "+(route.page?'landing-shell':'')}>
      <header className="masthead compact-masthead">
        <div className="compact-brand-row">
          <a href="#landing" className="compact-brand" aria-label="Signal Digest home"><BrandMark/><span>Signal Digest<span className="masthead-period">.</span></span></a>
          <span className="compact-date">{formatEdition(digest?.edition||today)}</span>
          <button className="theme-button compact-theme" type="button" onClick={toggleTheme} aria-pressed={theme==='dark'} aria-label={theme==='dark'?'Switch to light mode':'Switch to dark mode'}><span className="theme-dot" aria-hidden="true"/><span className="theme-label">{theme==='dark'?'Light':'Dark'}</span></button>
        </div>
        <Navigation route={route} hash={hash} account={account}/>
      </header>
      <main id="main-content" tabIndex="-1">
        {route.page?(route.key==='landing'?<Landing digest={digest} reader={reader} account={account}/>:route.key==='privacy'?<Privacy/>:route.key==='onboarding'?<Onboarding key={accountKey} reader={reader} setReader={setReader} onDone={()=>{window.location.hash='#reader'}}/>:route.key==='reader'?<ReaderDashboard key={accountKey} reader={reader} setReader={setReader} digest={digest} memory={intel.memory} archiveCount={intel.index?.story_count} archiveLoading={intel.loading}/>:<AccountPage mode={route.key} account={account} onContinue={()=>{window.location.hash='#onboarding'}} onGuest={guestRoute}/>):<>
        <section className="edition-heading"><div><p className="kicker">{route.kicker}</p><h1>{route.key==='home'?'Today’s Signal':route.label}</h1><p className="section-description">{route.subtitle}</p></div><div className="edition-stat"><strong>{displayCount(route)}</strong><span>{route.key==='status'?'Reports':route.key==='startup-radar'?'Companies':route.key==='story-memory'?'Reports':stories.length===1?'Story':'Stories'}<br/>{route.key==='status'?'Latest edition':route.intelligence?'In archive':'This edition'}</span></div></section>
        {route.intelligence?<>{route.key==='status'?<Status data={intel.health} loading={intel.loading} issue={intel.issues.health} refresh={refreshIntel}/>:route.key==='story-memory'?<Memory key={hash} eventId={new URLSearchParams(hash.split('?')[1]||'').get('event')||''} data={intel.memory} loading={intel.loading} issue={intel.issues.memory} refresh={refreshIntel}/>:<Radar data={intel.radar} loading={intel.loading} issue={intel.issues.radar} refresh={refreshIntel}/>}</>:<>
        <div className="edition-line" aria-live="polite"><span>{digest?'Updated '+formatTimestamp(digest.generated_at):'Daily refresh · 9 AM IST'}</span><span>{state.loading?'Checking edition…':digest?.status==='partial'?'Extended edition · some sources or news unavailable':digest?.status==='complete'?'Daily selection':'Awaiting edition'}</span></div>
        {digest&&digest.edition!==today&&<p className="notice">Showing the latest available edition ({formatEdition(digest.edition)}). {intel.health?.edition===today&&intel.health.status==='failed'?'Today’s refresh failed; the previous edition is retained.':'Today’s 9 AM refresh is pending.'}</p>}{state.issue&&digest&&<p className="notice">Live refresh unavailable. Showing today’s last successfully loaded edition.</p>}
        {state.loading&&!digest?<p className="notice" role="status">Loading today’s edition…</p>:!digest?<EmptyState heading="A new edition is on its way." text="Today’s news will appear once the briefing has been generated. The latest available edition will be shown with its original date." refresh={refresh} loading={state.loading}/>:
        !stories.length?<EmptyState heading={route.key==='home'?'No verified headlines yet.':'Nothing new on this beat.'} text={route.key==='home'?'We publish fewer stories rather than filling the edition with unverified news.':'Check another section for today’s stories, or come back after the next refresh.'} refresh={refresh} loading={state.loading}/>:
        <div className="story-layout"><div className="story-grid" key={route.key}>{stories.map((story,i)=><Story key={story.id} story={story} number={i+1} lead={i===0} impact={route.key==='impact'} archive={intel.index?.edition===digest?.edition?intel.index.current_stories[story.id]:undefined} reader={reader} setReader={setReader}/>)}</div></div>}
        </>}
        </>}
      </main>
      <footer className="site-footer"><span className="footer-logo">Signal Digest.</span><p>Independent daily curation · English · India-first</p><p>Source links open original reporting. Developing stories are not confirmed facts. <a href="#status">Newsroom status</a> · <a href="#privacy">Privacy</a></p><a href="#landing" onClick={()=>window.scrollTo({top:0,behavior:'smooth'})}>Back to Home ↑</a></footer>
    </div>
  </>
}
createRoot(document.getElementById('root')).render(<App/>);
