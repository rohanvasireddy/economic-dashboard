const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {parseData,subset,linePath,summary,toCSV,indicators}=require('../web/dashboard.js');
const rows=parseData(fs.readFileSync(path.join(__dirname,'../data/processed/master_data.csv'),'utf8'));
assert.equal(rows.length,120);
assert.equal(subset(rows,'gdp_yoy',0).length,35);
assert.equal(subset(rows,'gdp_yoy',1).at(-1).date,'2025-10');
assert.equal(subset(rows,'sentiment',0).at(-1).date,'2026-02');
const inflation=subset(rows,'cpi_yoy',0);
assert.equal(summary(inflation,'cpi_yoy').high.date,'2022-06');
assert.equal(inflation.at(-1).cpi_yoy,3.286);
assert.equal(linePath(inflation,'cpi_yoy',i=>i,v=>v).split('M').length,3);
for(const k of Object.keys(indicators)){
  for(const t of [1,3,5,0]){
    const a=subset(rows,k,t);
    if(t)assert.equal(a.length,t*(indicators[k].quarter?4:12));
    assert.equal(toCSV(a,[k]).trim().split('\r\n').length,a.length+1);
    assert.ok(!linePath(a,k,i=>i,v=>v).includes('NaN'));
  }
}
console.log('Verified chart paths, gaps, quarterly dates, peak inflation and CSVs for 20 views.');
