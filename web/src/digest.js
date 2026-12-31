export const ROUTES = [
  { key:'landing', label:'Welcome', page:true, hidden:true },
  { key:'login', label:'Log in', page:true, hidden:true },
  { key:'signup', label:'Sign up', page:true, hidden:true },
  { key:'onboarding', label:'Your interests', page:true, hidden:true },
  { key:'privacy', label:'Privacy', page:true, hidden:true },
  { key:'home', label:'Daily Edition', kicker:'The daily edition', subtitle:'The stories worth your time today.' },
  { key:'reader', label:'My Briefing', page:true },
  { key:'global-tech', label:'Global AI Tech', kicker:'I / Technology', subtitle:'Models, research, agents and major innovations across the world.', category:'global_tech' },
  { key:'global-business', label:'Global AI Business', kicker:'II / Business', subtitle:'Capital, companies, commercial strategy and major launches.', category:'global_business' },
  { key:'india', label:'Indian AI & Tech', kicker:'III / India', subtitle:'The people, companies and decisions shaping India’s technology ecosystem.', category:'india' },
  { key:'impact', label:'AI Impact', kicker:'IV / Implications', subtitle:'What the stories mean for people, work, industry and society.' },
  { key:'watches', label:'Watches', kicker:'V / Horology', subtitle:'The independent, luxury and everyday world of wristwatches.', category:'watches' },
  { key:'story-memory', label:'Story Memory', kicker:'VI / Archive', subtitle:'Search earlier reports and follow related developments over time.', intelligence:true },
  { key:'status', label:'Newsroom Status', kicker:'Operations / Transparency', subtitle:'Latest measured source, model, publication and delivery health.', intelligence:true, hidden:true },
  { key:'startup-radar', label:'Startup Radar', kicker:'VII / Capital', subtitle:'A source-linked directory of AI funding announcements.', intelligence:true },
];
export const CATEGORIES = { global_tech:'Global AI Tech',global_business:'Global AI Business',india:'Indian AI & Tech',watches:'Watches' };
export function dayInIndia(date = new Date()) {
  const parts = new Intl.DateTimeFormat('en', {timeZone:'Asia/Kolkata', year:'numeric', month:'2-digit', day:'2-digit'}).formatToParts(date);
  const part = (type) => parts.find((p) => p.type === type)?.value;
  return [part('year'),part('month'),part('day')].join('-');
}
export function routeFromHash(hash) {
  const key = String(hash || '').replace(/^#\/?/, '').split(/[?#]/)[0];
  return ROUTES.find((route) => route.key === (key || 'landing')) || ROUTES.find(route=>route.key==='home');
}
export function safeHref(raw) {
  try {
    const url = new URL(raw);
    if (!['http:','https:'].includes(url.protocol) || url.username || url.password) return null;
    return url.href;
  } catch { return null; }
}
export function normalizeDigest(raw) {
  if (!raw || raw.schema_version !== 1 || !/^\d{4}-\d{2}-\d{2}$/.test(raw.edition) || !Array.isArray(raw.stories)) throw new Error('Unsupported edition.');
  const seen = new Set();
  const stories = raw.stories.flatMap((story) => {
    if (!story || typeof story.id !== 'string' || seen.has(story.id) ||
      typeof story.headline !== 'string' || !story.headline.trim() ||
      typeof story.summary !== 'string' || typeof story.why_it_matters !== 'string' ||
      !Object.hasOwn(CATEGORIES,story.category) || !['confirmed','developing'].includes(story.status)) return [];
    const sources = Array.isArray(story.sources) ? story.sources.flatMap((source) => {
      const url = safeHref(source?.url);
      return url && typeof source.name === 'string' && source.name.trim() &&
        ['primary','reporting','social','reference'].includes(source.kind)
        ? [{ name:source.name,url,kind:source.kind }] : [];
    }) : [];
    if (!sources.length) return [];
    seen.add(story.id);
    return [{
      id:story.id, headline:story.headline, summary:story.summary, why_it_matters:story.why_it_matters,
      category:story.category, status:story.status,
      score:Number.isFinite(story.score) ? Math.max(0, Math.min(100,story.score)) : 0,
      published_at:story.published_at,sources,evidence_anchor:typeof story.evidence_anchor==='string'?story.evidence_anchor:'',coverage:['editorial','additional','evergreen'].includes(story.coverage)?story.coverage:'editorial',feature:['research_paper','architecture','funding_watch','case_study','industry_insight','developing'].includes(story.feature)?story.feature:'news',
      impact_tags:Array.isArray(story.impact_tags) ? story.impact_tags.filter(tag=>typeof tag==='string' && tag.trim()) : [],
    }];
  }).sort((a,b)=>b.score-a.score).slice(0,45);
  return {edition:raw.edition,generated_at:typeof raw.generated_at==='string'?raw.generated_at:'',
    status:stories.length===0?'empty':raw.status==='complete'&&stories.length===Math.min(raw.stories.length,45)?'complete':'partial',stories};
}
export function storiesForRoute(stories, route) {
  if (route.intelligence||route.page) return [];
  if (route.key==='home') return stories.slice(0,15);
  if (route.key==='impact') {
    const ai=stories.filter(story=>story.category!=='watches');
    return [...ai.filter(story=>story.coverage==='editorial'&&story.impact_tags.length),...ai.filter(story=>story.coverage!=='editorial'&&['case_study','industry_insight','funding_watch'].includes(story.feature)),...ai.filter(story=>!(story.coverage==='editorial'&&story.impact_tags.length)&&!(story.coverage!=='editorial'&&['case_study','industry_insight','funding_watch'].includes(story.feature)))].slice(0,10);
  }
  return stories.filter(story=>story.category===route.category).slice(0,10);
}
export function formatEdition(isoDate) {
  const date = new Date(isoDate+'T12:00:00+05:30');
  if(Number.isNaN(date.getTime())) return isoDate;
  return new Intl.DateTimeFormat('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'long',year:'numeric'}).format(date);
}
export function formatTimestamp(iso) {
  const date=new Date(iso);
  if(Number.isNaN(date.getTime())) return 'Time unavailable';
  return new Intl.DateTimeFormat('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',hour12:true}).format(date)+' IST';
}
