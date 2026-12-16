const fs = require('node:fs');
const assert = require('node:assert/strict');
const user = 'RitwikCodes';
async function get(url, file) {
  if(process.env.STATS_FIXTURES) return fs.readFileSync(process.env.STATS_FIXTURES+'/st-'+file,'utf8');
  const headers = {'User-Agent':'RitwikCodes-profile'};
  if(url.startsWith('https://api.github.com/') && process.env.GITHUB_TOKEN) headers.Authorization='Bearer '+process.env.GITHUB_TOKEN;
  const r=await fetch(url,{headers,signal:AbortSignal.timeout(20000)});
  if(!r.ok) throw Error(url+' '+r.status);
  return r.text();
}
async function api(path,file){return JSON.parse(await get('https://api.github.com/'+path,file+'.json'))}
const mint='#72ffcf',blue='#b3dcff',peach='#ffa276',cream='#fff1cc',ink='#090e28';
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const text=(x,y,size,label,color=cream,anchor='start',weight=500)=>`<text x="${x}" y="${y}" font-family="Arial, sans-serif" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${color}">${escape(label)}</text>`;
const box=(x,y,w,h,c,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" rx="${r}"/>`;
const svg=(h,title,body)=>`<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${h}" viewBox="0 0 1200 ${h}"><title>${escape(title)}</title>${box(0,0,1200,h,ink,24)}${body}</svg>`;
const date=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
async function main(){
  const html=await get('https://github.com/users/'+user+'/contributions','calendar');
  const counts=new Map(Array.from(html.matchAll(/<tool-tip[^>]*for="(contribution-day-component-[^"]+)"[^>]*>(No|[\d,]+) contributions? on/g),m=>[m[1],m[2]==='No'?0:Number(m[2].replaceAll(',',''))]));
  const days=Array.from(html.matchAll(/data-date="([\d-]+)" id="([^"]+)" data-level="(\d)"/g),m=>({date:m[1],level:+m[3],n:counts.get(m[2])})).sort((a,b)=>a.date.localeCompare(b.date));
  assert(days.length>=365 && days.every((d,i)=>Number.isInteger(d.n)&&(!i||Date.parse(d.date)-Date.parse(days[i-1].date)===86400000)));
  const total=days.reduce((t,d)=>t+d.n,0);
  assert.equal(total,Number(html.match(/([\d,]+)\s+contributions?\s+in the last year/)[1].replaceAll(',','')));
  let streak=0,longest=0;
  for(const day of days){streak=day.n?streak+1:0;longest=Math.max(longest,streak)}
  const end=date(days.at(-1).date);
  const repos=[];
  for(let page=1;;page++){
    const list=await api('users/'+user+'/repos?per_page=100&page='+page,'repos');
    repos.push(...list.filter(r=>!r.fork&&!r.private));if(list.length<100)break;
  }
  const bytes={};
  for(const repo of repos){
    const langs=await api('repos/'+user+'/'+encodeURIComponent(repo.name)+'/languages',repo.name);
    for(const [l,n] of Object.entries(langs))bytes[l]=(bytes[l]||0)+n;
  }
  const [pr,issues]=await Promise.all(['pr','issue'].map(async type=>{
    const result=await api('search/issues?q=author%3A'+user+'+type%3A'+type+'+is%3Apublic&per_page=1',type);
    assert(!result.incomplete_results && Number.isInteger(result.total_count));return result.total_count;
  }));
  const stars=repos.reduce((t,r)=>t+r.stargazers_count,0);
  const values=[['Contributions',total],['Current streak',streak+'d'],['Longest streak',longest+'d']];
  let card=text(40,54,30,'Contribution year',cream,'start',700)+text(1160,54,25,date(days[0].date)+' – '+end,blue,'end');
  values.forEach(([label,n],i)=>{
    const x=40+i*378;
    card+=box(x,83,364,160,'#171e47',18)+text(x+182,166,68,n,[mint,peach,blue][i],'middle',700)+text(x+182,212,29,label,cream,'middle');
  });
  [['Public repos',repos.length],['Stars',stars],['Pull requests',pr],['Issues',issues]].forEach(([label,n],i)=>{
    card+=text(180+i*280,306,43,n,mint,'middle',700)+text(180+i*280,345,26,label,blue,'middle');
  });
  card+=box(40,383,1120,2,'#333d69')+text(40,437,32,'Most used languages',cream,'start',700)+text(1160,437,24,'By code size',blue,'end');
  let langs=Object.entries(bytes).sort((a,b)=>b[1]-a[1]),sum=langs.reduce((t,l)=>t+l[1],0),pos=0;
  if(langs.length>4)langs=[...langs.slice(0,3),['Other',langs.slice(3).reduce((t,l)=>t+l[1],0)]];
  langs.forEach(([lang,n],i)=>{
    const color=[mint,'#aa9aff',peach,blue][i],x=40+i*1120/langs.length;
    card+=box(40+pos,466,1120*n/sum,22,color)+box(x,522,18,18,color,4)+text(x+30,541,26,lang+' '+(100*n/sum).toFixed(1)+'%',cream);
    pos+=1120*n/sum;
  });
  const recent=days.slice(-126);
  while(new Date(recent[0].date).getUTCDay()!==0)recent.shift();
  let cal=text(40,55,31,'Daily activity',cream,'start',700)+text(1160,55,25,date(recent[0].date)+' – '+end,blue,'end');
  const levels=['#242e56','#275871','#218c91','#34c8a3',mint];
  recent.forEach((d,i)=>cal+=box(40+Math.floor(i/7)*41,89+(i%7)*26,35,21,levels[d.level],3));
  cal+=text(823,142,30,'@RitwikCodes',mint)+text(823,211,23,'Less',blue)+text(1150,211,23,'More',blue,'end');
  levels.forEach((c,i)=>cal+=box(888+i*39,192,33,21,c,3));
  console.log({total,streak,longest,stars,pr,issues,bytes,end});
  fs.writeFileSync('stats.svg',svg(585,'GitHub stats as of '+end,card));
  fs.writeFileSync('contributions.svg',svg(300,'GitHub activity through '+end,cal));
}
main().catch(e=>{console.error(e);process.exitCode=1});
