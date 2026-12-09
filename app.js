const el=id=>document.getElementById(id);
const api=async(url,options={})=>{const r=await fetch(url,options);const body=await r.json();if(!r.ok)throw new Error(body.error||'Errore di rete');return body};
const node=(tag,text,className)=>{const n=document.createElement(tag);n.textContent=String(text);if(className)n.className=className;return n};
async function refresh(){
 const events=await api('/api/events');const cards=el('events');cards.replaceChildren();
 for(const e of events){const card=node('article','','event');card.append(node('div',new Date(e.event_date+'T12:00:00').toLocaleDateString('it-IT',{day:'numeric',month:'long',year:'numeric'}),'date'),node('h3',e.title),node('p',e.description),node('div',`${e.available} posti disponibili su ${e.capacity}`,'availability'));cards.append(card)}
 for(const id of ['bookingEvent','feedbackEvent']){const select=el(id),previous=select.value;select.replaceChildren();for(const e of events){const option=node('option',`${e.title} — ${e.event_date}`);option.value=String(e.id);select.append(option)}if([...select.options].some(o=>o.value===previous))select.value=previous}
 const m=await api('/api/dashboard');const labels=[['Eventi disponibili',m.events],['Prenotazioni',m.bookings],['Posti prenotati',m.reserved_seats],['Feedback ricevuti',m.feedback_count],['Voto medio',m.average_rating??'—']];el('metrics').replaceChildren(...labels.map(([name,v])=>{const n=node('div','','metric');n.append(node('strong',v),node('span',name));return n}));
 const reviews=await api('/api/feedback');el('feedbackList').replaceChildren(...(reviews.length?reviews.map(r=>{const n=node('div','','review');n.append(node('strong',`${'★'.repeat(r.rating)} · ${r.title}`),node('p',r.comment),node('small',r.created_at));return n}):[node('p','Non sono ancora presenti recensioni.')]))
}
async function submit(form,endpoint,message){const d=Object.fromEntries(new FormData(form));try{const res=await api(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});message.textContent=`✓ ${res.message}${res.id?' (codice '+res.id+')':''}`;message.style.color='#21654a';form.reset();await refresh()}catch(e){message.textContent='✕ '+e.message;message.style.color='#b23e36'}}
el('bookingForm').addEventListener('submit',e=>{e.preventDefault();submit(e.currentTarget,'/api/bookings',el('bookingMessage'))});
el('feedbackForm').addEventListener('submit',e=>{e.preventDefault();submit(e.currentTarget,'/api/feedback',el('feedbackMessage'))});
refresh().catch(e=>{el('events').textContent='Impossibile caricare gli eventi: '+e.message});
