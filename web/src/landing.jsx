import React,{useEffect,useState} from 'react';
import {CATEGORIES,formatEdition} from './digest.js';

export const ROMAN=['0','I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII','XIII','XIV','XV'];
export function roman(n){return ROMAN[n]||String(n)}
function indiaClock(){
  const time=new Date(Date.now()+330*60*1000);
  return {hour:time.getUTCHours()%12,minute:time.getUTCMinutes(),second:time.getUTCSeconds()};
}
export function WatchDial(){
  const [now,setNow]=useState(indiaClock);
  useEffect(()=>{const id=window.setInterval(()=>setNow(indiaClock()),1000);return()=>window.clearInterval(id)},[]);
  return <div className="dial-wrap" aria-hidden="true">
    <svg viewBox="0 0 360 360" className="watch-dial">
      <circle cx="180" cy="180" r="170" fill="#8A4925" stroke="#F5D487" strokeWidth="2"/>
      <circle cx="180" cy="180" r="158" fill="#164E38" stroke="#E7B842" strokeWidth="3"/>
      <circle cx="180" cy="180" r="142" fill="none" stroke="#CFB477" strokeWidth="1"/>
      {Array.from({length:60},(_,i)=>{const a=(i/60)*Math.PI*2,major=i%5===0;return <line key={i} x1={180+Math.sin(a)*(major?130:140)} y1={180-Math.cos(a)*(major?130:140)} x2={180+Math.sin(a)*147} y2={180-Math.cos(a)*147} stroke="#EBD7A6" strokeWidth={major?2.5:1}/>})}
      {Array.from({length:12},(_,i)=>{const n=i+1,a=n/12*Math.PI*2;return <text key={n} className="dial-numeral" x={180+Math.sin(a)*112} y={180-Math.cos(a)*112+5} textAnchor="middle">{roman(n)}</text>})}
      <text x="180" y="132" className="dial-label" textAnchor="middle">SIGNAL</text>
      <text x="180" y="149" className="dial-small" textAnchor="middle">DIGEST • DAILY</text>
      <circle cx="180" cy="238" r="24" fill="none" stroke="#E3C678" strokeWidth="1"/>
      <text x="180" y="243" className="dial-small" textAnchor="middle">IST</text>
      <g transform={'rotate('+((now.hour+now.minute/60)*30)+' 180 180)'}><path d="M176 194L171 176L180 95L189 176L184 194Z" fill="#F8E5B4"/></g>
      <g transform={'rotate('+((now.minute+now.second/60)*6)+' 180 180)'}><path d="M177 198L174 176L180 66L186 176L183 198Z" fill="#F8E5B4"/></g>
      <g className="watch-seconds" transform={'rotate('+(now.second*6)+' 180 180)'}><path d="M180 207V48" stroke="#F3A038" strokeWidth="2.5"/><circle cx="180" cy="206" r="5" fill="#F3A038"/></g>
      <circle cx="180" cy="180" r="8" fill="#E7B842" stroke="#77431F" strokeWidth="2"/>
    </svg>
    <span className="dial-crown"/><span className="dial-caption">INDIA STANDARD TIME / 09:00 EDITION</span>
  </div>;
}
const panels=[
  {num:'I',title:'Read the signal.',copy:'Curated global AI, Indian technology and business coverage, with sources and context. No need to read every headline.',href:'#home',label:'Today’s edition',tone:'marigold'},
  {num:'II',title:'Build your own brief.',copy:'Choose a role, interests and reading time. Save what matters and catch up when you return.',href:'#onboarding',label:'Personalize your feed',tone:'cinnabar'},
  {num:'III',title:'Follow the story.',copy:'See connected developments, past reporting and funding signals rather than disconnected headlines.',href:'#story-memory',label:'Story Memory',tone:'jade'},
  {num:'IV',title:'Make your next move.',copy:'Discover recently funded AI companies with original reports. Funding is a signal, not proof of jobs.',href:'#startup-radar',label:'Startup Radar',tone:'plum'},
];
export function Landing({digest,reader,account}){
  const stories=digest?.stories||[];
  const editorial=stories.filter(s=>s.coverage==='editorial').sort((a,b)=>b.score-a.score).slice(0,3);
  const hasBrief=reader?.onboarded;
  return <div className="landing">
    <section className="landing-hero">
      <div className="hero-message">
        <p className="hero-eyebrow"><span className="hero-index">EST. MMXXVI</span> AN INDEPENDENT AI NEWSROOM</p>
        <h1>Less noise.<br/>More <em>signal.</em></h1>
        <p className="hero-deck">A daily view of AI, business and the future of India. For people who build, invest, learn, and love technology.</p>
        <div className="hero-buttons"><a className="primary-action" href={hasBrief?'#reader':'#onboarding'}>{hasBrief?'Open your briefing':'Build your briefing'} <span aria-hidden="true">↗</span></a><a className="secondary-action" href="#home">Read today’s edition →</a></div>
        <p className="hero-foot">Public access · Source-linked reporting · Updated daily at 9 AM IST</p>
      </div>
      <div className="hero-watch"><WatchDial/><div className="watch-inscription"><span>EVERY SECOND COUNTS.</span><span>THE DAILY SIGNAL</span></div></div>
    </section>
    <div className="landing-ticker"><span><b>01</b> GLOBAL AI</span><span><b>02</b> INDIA FIRST</span><span><b>03</b> CAREER & CAPITAL</span><span><b>04</b> HOROLOGY</span></div>
    <section className="product-panels" aria-label="Explore Signal Digest">{panels.map(p=><article key={p.num} className={'product-panel tone-'+p.tone}><span className="panel-numeral" aria-hidden="true">{p.num}</span><h2>{p.title}</h2><p>{p.copy}</p><a href={p.href}>{p.label} <span aria-hidden="true">↗</span></a></article>)}</section>
    <section className="preview-desk"><div><p className="kicker">The daily dispatch</p><h2>{digest?formatEdition(digest.edition):'The next edition'}</h2><p>{digest?'A sample of the latest editorial headlines.':'The newsroom refreshes daily. Explore the latest available coverage.'}</p><a href="#home" className="archive-link">Explore all beats ↗</a></div><div className="preview-headlines">{editorial.length?editorial.map((s,i)=><a key={s.id} href="#home"><span>{roman(i+1)}</span><div><p className="kicker">{CATEGORIES[s.category]} · {s.status==='developing'?'Developing':'Editorial selection'}</p><strong>{s.headline}</strong></div><b aria-hidden="true">↗</b></a>):<p className="notice">No editorial preview available. Read the complete public edition.</p>}</div></section>
    <section className="landing-cta"><div><p className="kicker">Your time matters</p><h2>Make every minute count.</h2><p>Set your interests. Read at your pace. Return to what matters.</p></div><a className="primary-action" href={account?.user?'#reader':'#onboarding'}>Start reading ↗</a></section>
  </div>;
}

export function Privacy(){
  return <section className="privacy-page"><p className="kicker">Reader privacy / Signal Digest</p><h1>Privacy & your data.</h1><p>Anyone can read Signal Digest without an account.</p><h2>Reading preferences</h2><p>When you choose interests, save a story, mark it read or follow a topic, those settings are saved in your browser. Guest and signed-in profiles use separate local storage. Cross-device synchronization is not enabled. You can reset your interests, remove saved stories and followed topics, or clear this website's browser data to remove all local settings.</p><h2>Google accounts</h2><p>When Google sign-in is configured and you choose to use it, Firebase Authentication and Google process authentication. The website uses your account identifier, display name and email for the account experience; we do not collect your Google password. Signing out ends the authenticated session. Google has its own <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer">privacy policy</a>.</p><h2>Newsroom sources</h2><p>Source links lead to third-party publishers and their own privacy practices. Your reading choices are not sent to the editorial AI agents or used to publish social posts.</p><a href="#landing" className="archive-link">Return to the newsroom ↗</a></section>;
}
