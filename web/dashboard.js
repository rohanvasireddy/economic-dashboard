'use strict';

// Use the published, numeric CSV for every card, chart, table and download.
const indicators = {
  cpi_yoy: {name:'Inflation', title:'Inflation over time', label:'CPI change, year over year', code:'CPIAUCSL', unit:'%', digits:2, compare:'fedfunds', note:'Price growth uses the same month a year earlier. A lower rate still means prices are rising when inflation is positive.'},
  fedfunds: {name:'Fed funds rate', title:'Federal funds rate', label:'Effective rate', code:'FEDFUNDS', unit:'%', digits:2, compare:'cpi_yoy', note:'The series averages daily effective rates within each month. It can differ from the target range at month end.'},
  unrate: {name:'Unemployment', title:'Unemployment rate', label:'Share of the labor force', code:'UNRATE', unit:'%', digits:1, compare:'fedfunds', note:'The denominator is the civilian labor force. A change in participation can move the rate even when employment is flat.'},
  gdp_yoy: {name:'Real GDP growth', title:'Real GDP growth', label:'Change from a year earlier', code:'GDPC1', unit:'%', digits:2, quarter:true, note:'Each observation compares real output with the same quarter a year earlier. The chart shows one reading per quarter.'},
  sentiment: {name:'Consumer sentiment', title:'Consumer sentiment', label:'University of Michigan index', code:'UMCSENT', unit:'', digits:1, note:'The University of Michigan index measures survey responses. The first quarter of 1966 equals 100.'}
};
function parseData(csv) {
  const [header,...lines] = csv.trim().split(/\r?\n/);
  const keys = header.split(',');
  if (!['date',...Object.keys(indicators)].every(k=>keys.includes(k))) throw Error('Missing indicator column');
  return lines.map(line=>{
    const cells=line.split(',');
    if (cells.length!==keys.length || !/^\d{4}-\d{2}-01$/.test(cells[0])) throw Error('Unexpected observation');
    const row={date:cells[0].slice(0,7)};
    for (const k of Object.keys(indicators)) {
      const cell=cells[keys.indexOf(k)];
      row[k]=cell==='' ? null : Number(cell);
      if (cell!=='' && !Number.isFinite(row[k])) throw Error('Non-numeric observation');
    }
    return row;
  });
}
function subset(rows,key,years) {
  const d=indicators[key];
  const series=rows.filter(r=>!d.quarter || Number(r.date.slice(5))%3===1);
  const i=series.findIndex(r=>r[key]!==null);
  const j=series.findLastIndex(r=>r[key]!==null);
  if(i<0) throw Error('No values for '+key);
  return series.slice(years ? Math.max(i,j+1-years*(d.quarter?4:12)) : i,j+1);
}
const monthNames='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
function dateLabel(date,quarter=false) {
  const [year,m]=date.split('-').map(Number);
  return (quarter ? 'Q'+Math.ceil(m/3) : monthNames[m-1])+' '+year;
}
function fmt(k,v) {
  const d=indicators[k];
  return v===null ? '—' : v.toFixed(d.digits).replace('-','−')+d.unit;
}
function linePath(rows,k,x,y) {
  let open=false, path='';
  rows.forEach((r,i)=>{
    if(r[k]===null){open=false;return}
    path+=(open?'L':'M')+x(i).toFixed(2)+' '+y(r[k]).toFixed(2)+' ';
    open=true;
  });
  return path;
}
function summary(rows,k) {
  const valid=rows.filter(r=>r[k]!==null);
  const high=valid.reduce((a,b)=>a[k]>=b[k]?a:b);
  const low=valid.reduce((a,b)=>a[k]<=b[k]?a:b);
  return {high,low,valid,mean:valid.reduce((n,r)=>n+r[k],0)/valid.length};
}
function toCSV(rows,keys) {
  return ['date,'+keys.join(','),...rows.map(r=>[r.date+'-01',...keys.map(k=>r[k])].join(','))].join('\r\n')+'\r\n';
}
if(typeof module!=='undefined') module.exports={parseData,indicators,subset,linePath,summary,toCSV};
if(typeof document!=='undefined') start();

async function start(){
  const $=id=>document.getElementById(id);
  try {
    const response=await fetch('data/processed/master_data.csv');
    if(!response.ok) throw Error('CSV unavailable');
    const rows=parseData(await response.text());
    const params=new URLSearchParams(location.search);
    let key=Object.hasOwn(indicators,params.get('series'))?params.get('series'):'cpi_yoy';
    let years=[1,3,5].includes(+params.get('years'))?+params.get('years'):0;
    let shown,keys,project;
    $('compare').checked=params.get('compare')!=='0';
    $('period').textContent=dateLabel(rows[0].date)+' – '+dateLabel(rows.at(-1).date);
    for (const [k,d] of Object.entries(indicators)){
      const series=subset(rows,k,0), last=series.at(-1);
      const {low,high}=summary(series,k);
      const path=linePath(series,k,i=>80*i/(series.length-1),v=>32-29*(v-low[k])/(high[k]-low[k]||1));
      const button=document.createElement('button');
      button.dataset.key=k;
      button.className='metric';
      button.innerHTML='<span class="name">'+d.name+'</span><span class="value"><strong>'+fmt(k,last[k])+'</strong><svg aria-hidden="true" viewBox="0 0 80 36" preserveAspectRatio="none"><path d="'+path+'" fill="none" stroke="currentColor" stroke-width="1.6" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg></span><small><time>'+dateLabel(last.date,d.quarter)+'</time> · '+d.code+'</small>';
      button.onclick=()=>{key=k;render()};
      $('indicators').append(button);
    }
    function render(){
      const d=indicators[key];
      shown=subset(rows,key,years);
      keys=d.compare && $('compare').checked ? [key,d.compare]:[key];
      const label=r=>dateLabel(r.date,d.quarter);
      const {high,low,mean,valid}=summary(shown,key);
      document.querySelectorAll('.metric').forEach(b=>b.setAttribute('aria-pressed',b.dataset.key===key));
      document.querySelectorAll('#ranges button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.years===years));
      $('chartTitle').textContent=d.title;
      $('key').textContent=d.label;
      $('compareLabel').hidden=!d.compare;
      if(d.compare) $('compareName').textContent=indicators[d.compare].name+(d.compare==='cpi_yoy'?' (YoY)':'');
      $('windowLabel').textContent=label(shown[0])+' – '+label(shown.at(-1));
      $('insight').textContent=fmt(key,high[key])+' in '+label(high);
      $('insightText').textContent='The highest '+(d.quarter?'quarterly':'monthly')+' reading in this period. '+d.note;
      $('stats').innerHTML=[['Latest',label(valid.at(-1)),valid.at(-1)[key]],['Low',label(low),low[key]],['Average',valid.length+' readings',mean]].map(([name,date,n])=>'<div><dt>'+name+'</dt><dd><small>'+date+'</small>'+fmt(key,n)+'</dd></div>').join('');
      $('fred').href='https://fred.stlouisfed.org/series/'+d.code;
      $('fred').textContent='View '+d.code+' on FRED ↗';
      const gaps=shown.filter(r=>keys.some(k=>r[k]===null)).length;
      $('caption').textContent=(d.quarter?'Quarterly':'Monthly')+' · '+(gaps?'Gaps mark missing values.':'Use the arrow keys to inspect dates.');
      $('head').innerHTML='<tr><th>Period</th>'+keys.map(k=>'<th>'+indicators[k].name+'</th>').join('')+'</tr>';
      $('records').innerHTML=shown.slice().reverse().map(r=>'<tr><td>'+label(r)+'</td>'+keys.map(k=>'<td>'+fmt(k,r[k])+'</td>').join('')+'</tr>').join('');
      $('obsCount').textContent=shown.length+(d.quarter?' quarters':' months');
      $('cursor').max=shown.length-1;
      $('cursor').value=shown.length-1;
      $('cursor').setAttribute('aria-valuetext',describe(shown.at(-1)));
      const query=new URLSearchParams();
      if(key!=='cpi_yoy') query.set('series',key);
      if(years)query.set('years',years);
      if(!$('compare').checked)query.set('compare','0');
      history.replaceState(null,'',location.pathname+(query.size?'?'+query:'')+location.hash);
      draw();
    }
    function describe(row){
      return [dateLabel(row.date,indicators[key].quarter),...keys.map(k=>indicators[k].name+' '+fmt(k,row[k]))].join(', ');
    }
    function draw(){
      if(!shown)return;
      const svg=$('chart'), w=svg.clientWidth, h=svg.clientHeight;
      const left=42,right=w-13,top=10,bottom=h-28;
      const vals=shown.flatMap(r=>keys.map(k=>r[k])).filter(Number.isFinite);
      const min=Math.min(...vals),max=Math.max(...vals);
      const raw=(max-min||1)/4;
      const pow=10**Math.floor(Math.log10(raw));
      const step=([1,2,2.5,5,10].find(n=>n*pow>=raw)||10)*pow;
      const low=Math.floor(min/step)*step,high=Math.ceil(max/step)*step+(min===max?step:0);
      const x=i=>left+(right-left)*i/(shown.length-1||1);
      const y=v=>bottom-(bottom-top)*(v-low)/(high-low);
      project={x,y,left,right,top,bottom,w};
      const colors=['#006857','#b75a22'];
      let html='';
      for(let i=0;i<=Math.round((high-low)/step);i++){
        const n=low+i*step,row=y(n);
        html+='<path d="M'+left+' '+row+'H'+right+'" stroke="'+(Math.abs(n)<.0001?'#a6b9b8':'#e5eaea')+'" /><text x="'+(left-9)+'" y="'+(row+4)+'" text-anchor="end">'+Number(n.toFixed(3))+indicators[key].unit+'</text>';
      }
      const ticks=Math.min(shown.length-1,Math.max(2,Math.floor((right-left)/95)));
      for(let i=0;i<=ticks;i++){
        const j=Math.round(i*(shown.length-1)/ticks);
        html+='<text x="'+x(j)+'" y="'+(h-5)+'" text-anchor="'+(i===0?'start':i===ticks?'end':'middle')+'">'+dateLabel(shown[j].date,indicators[key].quarter)+'</text>';
      }
      keys.forEach((k,i)=>{
        html+='<path d="'+linePath(shown,k,x,y)+'" stroke="'+colors[i]+'" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="'+(i?2:2.7)+'"/>';
        shown.forEach((r,j)=>{
          if(r[k]!==null&&(j===shown.length-1||shown.length<18||shown[j-1]?.[k]===null||shown[j+1]?.[k]===null))
            html+='<circle cx="'+x(j)+'" cy="'+y(r[k])+'" r="'+(j===shown.length-1?4.2:2.8)+'" fill="'+colors[i]+'" stroke="white" stroke-width="1"/>';
        });
      });
      svg.innerHTML=html+'<g id="marker"></g>';
      $('cursor').style.left=left+'px';$('cursor').style.width=(right-left)+'px';
      $('tip').hidden=true;
    }
    function inspect(i){
      const {x,y,w,top,bottom}=project,row=shown[i],cx=x(i);
      $('cursor').value=i;
      $('cursor').setAttribute('aria-valuetext',describe(row));
      $('marker').innerHTML='<path d="M'+cx+' '+top+'V'+bottom+'" stroke="#62787b" stroke-dasharray="3 3"/>'+keys.map((k,j)=>row[k]===null?'':'<circle cx="'+cx+'" cy="'+y(row[k])+'" r="5" fill="'+(j?'#b75a22':'#006857')+'" stroke="white" stroke-width="2"/>').join('');
      const tip=$('tip');
      tip.innerHTML='<strong>'+dateLabel(row.date,indicators[key].quarter)+'</strong>'+keys.map(k=>'<span>'+indicators[k].name+' &nbsp; '+fmt(k,row[k])+'</span>').join('');
      tip.hidden=false;
      tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,cx>w/2?cx-tip.offsetWidth-10:cx+10))+'px';
    }
    const cursor=$('cursor');
    cursor.onpointermove=ev=>{
      const bounds=cursor.getBoundingClientRect();
      inspect(Math.min(shown.length-1,Math.max(0,Math.round((ev.clientX-bounds.left)/bounds.width*(shown.length-1)))));
    };
    cursor.oninput=cursor.onfocus=()=>inspect(+cursor.value);
    cursor.onblur=cursor.onpointerleave=()=>{$('tip').hidden=true;$('marker').replaceChildren()};
    $('compare').onchange=render;
    for(const b of document.querySelectorAll('#ranges button'))b.onclick=()=>{years=Number(b.dataset.years);render()};
    $('csv').onclick=()=>{
      const href=URL.createObjectURL(new Blob([toCSV(shown,keys)],{type:'text/csv;charset=utf-8'}));
      const a=document.createElement('a');a.href=href;a.download=key+'_'+shown[0].date+'_'+shown.at(-1).date+'.csv';a.click();
      setTimeout(()=>URL.revokeObjectURL(href),1000);
    };
    $('explorer').hidden=false;render();
    new ResizeObserver(draw).observe($('chartBox'));
    $('status').hidden=true;
  }catch(err){
    $('status').textContent='The saved series could not load. Try refreshing this page over HTTP, or open the Excel workbook above.';
    console.error(err);
  }
}
