(function(){
  // determine API base dynamically so remote clients can use the same host
  // If you need to force a different backend host, set window.API_BASE before this script runs.
  const API = (typeof window !== 'undefined' && window.API_BASE) ? window.API_BASE : (function(){
    try{
      const proto = window.location.protocol || 'http:';
      const host = window.location.hostname;
      // default backend port is 8000
      return `${proto}//${host}:8000`;
    }catch(e){
      return 'http://127.0.0.1:8000';
    }
  })();
  console.log('Using API base:', API);

  async function loadSummary(){
    let url = API + '/api/summary';
    const src = getSelectedSourcesParam(); if(src) url += '?sources=' + encodeURIComponent(src);
    const res = await fetch(url);
    return res.json();
  }
  async function loadLast10(){
    let url = API + '/api/last10';
    const src = getSelectedSourcesParam(); if(src) url += '?sources=' + encodeURIComponent(src);
    const res = await fetch(url);
    return res.json();
  }
  async function loadTopWorks(limit=10){
    let url = API + '/api/topworks?limit=' + limit;
    const src = getSelectedSourcesParam(); if(src) url += '&sources=' + encodeURIComponent(src);
    const res = await fetch(url);
    return res.json();
  }

  async function loadTopBorrowers(limit=50){
    let url = API + '/api/topborrowers?limit=' + limit;
    const src = getSelectedSourcesParam(); if(src) url += '&sources=' + encodeURIComponent(src);
    const res = await fetch(url);
    return res.json();
  }

  async function loadTimeseries(freq='day', segment='none', start=null, end=null){
    let qs = [];
    if(freq) qs.push('freq=' + encodeURIComponent(freq));
    if(segment && segment !== 'none') qs.push('segment=' + encodeURIComponent(segment));
    if(start) qs.push('start=' + encodeURIComponent(start));
    if(end) qs.push('end=' + encodeURIComponent(end));
    const src = getSelectedSourcesParam(); if(src) qs.push('sources=' + encodeURIComponent(src));
    const url = API + '/api/timeseries' + (qs.length ? ('?' + qs.join('&')) : '');
    const res = await fetch(url);
    return res.json();
  }

  async function loadHeatmap(segment='none', start=null, end=null){
    let qs = [];
    if(segment && segment !== 'none') qs.push('segment=' + encodeURIComponent(segment));
    if(start) qs.push('start=' + encodeURIComponent(start));
    if(end) qs.push('end=' + encodeURIComponent(end));
    const src = getSelectedSourcesParam(); if(src) qs.push('sources=' + encodeURIComponent(src));
    const url = API + '/api/heatmap' + (qs.length ? ('?' + qs.join('&')) : '');
    const res = await fetch(url);
    return res.json();
  }

  async function loadStats(){
    let url = API + '/api/stats';
    const src = getSelectedSourcesParam(); if(src) url += '?sources=' + encodeURIComponent(src);
    const res = await fetch(url);
    return res.json();
  }

  // sources helpers
  async function loadSources(){
    try{
      const res = await fetch(API + '/api/sources');
      if(!res.ok) throw new Error('http ' + res.status);
      const list = await res.json();
      renderSources(list);
    }catch(e){
      console.warn('failed to load sources', e);
      // show a helpful option in the selector so the user sees something
      const sel = document.getElementById('sourceSelect');
      if(sel){ sel.innerHTML = ''; const opt = document.createElement('option'); opt.textContent = 'Erro ao carregar planilhas (verifique API)'; opt.disabled = true; sel.appendChild(opt); }
    }
  }

  function renderSources(list){
    const sel = document.getElementById('sourceSelect');
    if(!sel) return;
    sel.innerHTML = '';
    (list || []).forEach(fn => {
      const opt = document.createElement('option'); opt.value = fn; opt.textContent = fn; sel.appendChild(opt);
    });
    // restore from localStorage
    try{
      const saved = localStorage.getItem('dash_sources');
      if(saved){
        const vals = saved.split(',');
        Array.from(sel.options).forEach(o=>{ if(vals.includes(o.value)) o.selected = true; });
      }
    }catch(e){}
  }

  function getSelectedSourcesParam(){
    const sel = document.getElementById('sourceSelect');
    if(!sel) return null;
    const vals = Array.from(sel.selectedOptions).map(o=>o.value).filter(Boolean);
    return vals.length ? vals.join(',') : null;
  }

  function renderSummary(s){
    document.getElementById('currentBorrowed').textContent = s.current_borrowed;
    document.getElementById('uniqueBorrowers').textContent = s.unique_borrowers_overall;
    document.getElementById('totalLoans').textContent = s.total_loans;
    if(s.top_borrower){
      document.getElementById('topBorrower').textContent = s.top_borrower.name + ' (' + s.top_borrower.count + ')';
    } else {
      document.getElementById('topBorrower').textContent = '-';
    }
  }

  function renderLast10(list){
    const ul = document.getElementById('last10');
    ul.innerHTML = '';
    list.forEach(item => {
      const li = document.createElement('li');
      li.textContent = `${item.date.split('T')[0]} — ${item.title} — ${item.name}`;
      ul.appendChild(li);
    });
  }

  function renderTopBorrowers(list){
    const ol = document.getElementById('topBorrowersList');
    if(!ol) return;
    ol.innerHTML = '';
    (list || []).forEach(item => {
      const li = document.createElement('li');
      li.textContent = `${item.name} (${item.count})`;
      ol.appendChild(li);
    });
  }

  let topWorksChart = null;
  function renderTopWorks(data){
    // remove entries that look like notebooks / microcomputers (ex: "Microcomputador Notebook Positivo Master")
    const filtered = (data || []).filter(d => {
      const t = (d.title || '').toLowerCase();
      // ignore titles containing these keywords
      return !(t.includes('notebook') || t.includes('microcomputador') || t.includes('laptop'));
    });

    const labels = filtered.map(d => d.title.length > 60 ? d.title.slice(0,57) + '...' : d.title);
    const counts = filtered.map(d => d.count);
    const ctx = document.getElementById('topWorksChart').getContext('2d');
    if(topWorksChart) topWorksChart.destroy();
    topWorksChart = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [{ label: 'Ocorrências', data: counts, backgroundColor: 'rgba(15,157,88,0.85)', borderColor: '#ffffff', borderWidth: 0 }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { beginAtZero: true } }
      }
    });
  }

  // Timeseries chart
  let timeseriesChart = null;
  function renderTimeseries(data, freq){
    const ctx = document.getElementById('timeseriesChart').getContext('2d');
    if(!data) return;
    if(timeseriesChart) timeseriesChart.destroy();

    // build labels
    const labels = data.map(d => d.date);
    // if breakdown present, create datasets per key
    const hasBreakdown = data.some(d => d.breakdown);
    if(hasBreakdown){
      // collect all keys
      const keys = new Set();
      data.forEach(d => { if(d.breakdown){ Object.keys(d.breakdown).forEach(k=>keys.add(k)); } });
      const keyList = Array.from(keys).sort();
      const datasets = keyList.map((k,i) => ({ label: k, data: data.map(d => (d.breakdown && d.breakdown[k]) ? d.breakdown[k] : 0), borderColor: `hsl(${(i*60)%360} 70% 40%)`, backgroundColor: `hsla(${(i*60)%360} 70% 40% / 0.35)`, fill: false }));
      timeseriesChart = new Chart(ctx, { type: 'line', data: { labels, datasets }, options: { responsive:true, maintainAspectRatio:false, scales:{ x:{display:true}, y:{ beginAtZero:true } } } });
    } else {
      const ds = data.map(d => d.count);
      timeseriesChart = new Chart(ctx, { type: 'line', data: { labels, datasets:[{label:'Empréstimos', data: ds, borderColor: 'rgba(15,157,88,0.9)', backgroundColor: 'rgba(15,157,88,0.25)', fill:true }] }, options: { responsive:true, maintainAspectRatio:false, scales:{ x:{display:true}, y:{ beginAtZero:true } } } });
    }
  }

  // Heatmap renderer: builds HTML table(s)
  function renderHeatmap(obj){
    const container = document.getElementById('heatmap');
    container.innerHTML = '';
    if(!obj) return;
    const rows = obj.rows || ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    const cols = obj.cols || Array.from({length:24},(_,i)=>`${i.toString().padStart(2,'0')}:00`);

    // helper to create table from matrix
    function makeTable(title, matrix){
      const box = document.createElement('div');
      box.style.marginBottom = '12px';
      if(title){
        const h = document.createElement('div'); h.textContent = title; h.className='small-muted'; box.appendChild(h);
      }
      const tbl = document.createElement('table');
      const thead = document.createElement('thead');
      const thr = document.createElement('tr');
      thr.appendChild(document.createElement('th'));
      cols.forEach(c=>{ const th = document.createElement('th'); th.textContent = c; thr.appendChild(th); });
      thead.appendChild(thr);
      tbl.appendChild(thead);
      const tbody = document.createElement('tbody');
      // find max for color scaling
      let max = 0; matrix.forEach(r=>r.forEach(v=>{ if(v>max) max=v; }));
      for(let i=0;i<rows.length;i++){
        const tr = document.createElement('tr');
        const th = document.createElement('th'); th.textContent = rows[i]; tr.appendChild(th);
        for(let j=0;j<cols.length;j++){
          const td = document.createElement('td');
          const v = matrix[i][j] || 0;
          const div = document.createElement('div'); div.className='cell';
          let intensity = max ? (v / max) : 0;
          // use alpha scale on accent
          div.style.background = `rgba(15,157,88, ${0.08 + 0.85*intensity})`;
          div.title = String(v);
          td.appendChild(div);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }
      tbl.appendChild(tbody);
      box.appendChild(tbl);
      // legend
      const legend = document.createElement('div'); legend.className='legend';
      const sw1 = document.createElement('div'); sw1.className='swatch'; sw1.style.background='rgba(15,157,88,0.08)';
      const sw2 = document.createElement('div'); sw2.className='swatch'; sw2.style.background='rgba(15,157,88,0.95)';
      legend.appendChild(sw1); legend.appendChild(document.createTextNode('menos')); legend.appendChild(sw2); legend.appendChild(document.createTextNode('mais'));
      box.appendChild(legend);
      return box;
    }

    if(obj.values){
      container.appendChild(makeTable(null, obj.values));
      return;
    }
    if(obj.segments){
      Object.keys(obj.segments).forEach(k=>{
        const tbl = makeTable(k, obj.segments[k]);
        container.appendChild(tbl);
      });
    }
  }

  async function refresh(){
    try{
  const [s, l, t, tb, stats] = await Promise.all([loadSummary(), loadLast10(), loadTopWorks(10), loadTopBorrowers(50), loadStats()]);
      renderSummary(s);
      renderLast10(l);
      renderTopWorks(t);
      renderTopBorrowers(tb);
      renderStats(stats);
      // also load timeseries and heatmap using current UI selections (preserve filters)
      const freqEl = document.getElementById('tsFreq');
      const segEl = document.getElementById('tsSegment');
      const hmSegEl = document.getElementById('hmSegment');
      const freq = freqEl ? freqEl.value : 'day';
      const seg = segEl ? segEl.value : 'none';
      const hmSeg = hmSegEl ? hmSegEl.value : 'none';
      const tsData = await loadTimeseries(freq || 'day', seg || 'none');
      renderTimeseries(tsData, freq || 'day');
      const hm = await loadHeatmap(hmSeg || 'none');
      renderHeatmap(hm);
    }catch(err){
      console.error(err);
    }
  }

  function setText(id, v, fmt){
    const el = document.getElementById(id);
    if(!el) return;
    if(v === null || v === undefined) { el.textContent = '—'; return; }
    if(fmt === 'num') { el.textContent = Number(v).toFixed(1); return; }
    if(fmt === 'pct') { el.textContent = (Number(v)).toFixed(1); return; }
    el.textContent = String(v);
  }

  function applyStatsTo(prefix, stats){
    if(!stats) stats = {};
    setText(`stat-${prefix}-avg`, stats.average_loan_duration_days == null ? null : stats.average_loan_duration_days, 'num');
    setText(`stat-${prefix}-med`, stats.median_loan_duration_days == null ? null : stats.median_loan_duration_days, 'num');
    setText(`stat-${prefix}-active`, stats.currently_borrowed == null ? null : stats.currently_borrowed);
    setText(`stat-${prefix}-pct`, stats.percent_currently_borrowed == null ? null : stats.percent_currently_borrowed, 'pct');
    setText(`stat-${prefix}-ov`, stats.overdue_count == null ? null : stats.overdue_count);
    setText(`stat-${prefix}-ovpct`, stats.overdue_percent_of_returned == null ? null : stats.overdue_percent_of_returned, 'pct');
  }

  function renderStats(st){
    if(!st) return;
    // overall
    applyStatsTo('geral', st.overall || {});
    // per-gender: backend normalizes to 'Masculino' / 'Feminino'
    const byGender = st.by_gender_stats || {};
    applyStatsTo('masc', byGender['Masculino'] || {});
    applyStatsTo('fem', byGender['Feminino'] || {});
  }

  window.addEventListener('load', () => {
    // restore saved UI selections from localStorage (if any)
    try{
      const restoreSelect = (id)=>{
        const el = document.getElementById(id);
        if(!el) return;
        const key = 'dash_' + id;
        const v = localStorage.getItem(key);
        if(v){
          // only set if option exists
          const opt = Array.from(el.options).some(o=>o.value === v);
          if(opt) el.value = v;
        }
      };
    restoreSelect('tsFreq');
    restoreSelect('tsSegment');
    restoreSelect('hmSegment');
    // load available CSV sources and populate selector
    loadSources();
    }catch(e){ console.warn('localStorage not available', e); }

    // initial refresh and periodic refresh (preserve filters)
    refresh();
    // refresh every 30s
    setInterval(refresh, 30000);

    // wire controls
    const saveSelect = (id)=>{
      const el = document.getElementById(id);
      if(!el) return;
      el.addEventListener('change', ()=>{
        try{ localStorage.setItem('dash_' + id, el.value); }catch(e){}
      });
    };
    saveSelect('tsFreq');
    saveSelect('tsSegment');
    saveSelect('hmSegment');
    saveSelect('sourceSelect');

    const applyBtn = document.getElementById('applySources');
    if(applyBtn){
      applyBtn.addEventListener('click', ()=>{
        try{ const sel = document.getElementById('sourceSelect'); const vals = Array.from(sel.selectedOptions).map(o=>o.value); localStorage.setItem('dash_sources', vals.join(',')); }catch(e){}
        refresh();
      });
    }

    document.getElementById('tsReload').addEventListener('click', async ()=>{
      const freq = document.getElementById('tsFreq').value;
      const seg = document.getElementById('tsSegment').value;
      try{ localStorage.setItem('dash_tsFreq', freq); localStorage.setItem('dash_tsSegment', seg); }catch(e){}
      const d = await loadTimeseries(freq, seg);
      renderTimeseries(d, freq);
    });
    document.getElementById('hmReload').addEventListener('click', async ()=>{
      const seg = document.getElementById('hmSegment').value;
      try{ localStorage.setItem('dash_hmSegment', seg); }catch(e){}
      const h = await loadHeatmap(seg);
      renderHeatmap(h);
    });
  });
})();
