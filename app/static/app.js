(function(){
  console.log('[App] app.js loaded');
  function getEve(){ return { eve: document.getElementById('eve').checked, eve_prob: parseFloat(document.getElementById('eve_prob').value) }; }
  function appendLog(text){ var log = document.getElementById('log'); if(!log) return; log.textContent += text + "\n\n"; log.scrollTop = log.scrollHeight; }
  function setStatus(text){ var el = document.getElementById('status'); if(el) el.innerText = text; }
  function showBanner(kind, text){ var b=document.getElementById('security_banner'); if(!b) return; b.className='banner ' + (kind||''); b.textContent=String(text||''); b.style.display = text ? 'block' : 'none'; }
  function clearBanner(){ showBanner('', ''); }
  function copyLogs(){
    var el = document.getElementById('log');
    if(!el){ return; }
    var text = el.textContent || '';
    if(!text.trim()){ showToast('No logs to copy'); return; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function(){
        showToast('Logs copied to clipboard');
      }).catch(function(){
        fallbackCopy(text);
      });
    } else {
      fallbackCopy(text);
    }
  }
  
  function fallbackCopy(text){
    try{
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position='fixed';
      ta.style.left='-9999px';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showToast('Logs copied to clipboard');
    }catch(e){
      showToast('Copy failed');
    }
  }
  
  function showToast(msg){
    var t = document.getElementById('toast');
    if(!t){ return; }
    t.textContent = String(msg||'');
    t.style.display = 'block';
    setTimeout(function(){ t.style.display = 'none'; }, 1500);
  }
  function startLogoutCountdown(seconds){
    var remaining = seconds;
    function tick(){
      if(remaining <= 0){ window.location.href='/login'; return; }
      showBanner('error', 'For security reasons, you will be logged out in ' + remaining + '…');
      remaining -= 1;
      setTimeout(tick, 1000);
    }
    tick();
  }
  // RESTORE HELPERS
  function fetchMe(){
    return fetch('/me').then(function(r){ if(r.status===401){ window.location.href='/login'; return {ok:false}; } return r.json(); });
  }
  function fetchAccounts(){
    return fetch('/me/accounts').then(function(r){ if(r.status===401){ window.location.href='/login'; return {ok:false, accounts:[], default:null}; } return r.json(); });
  }
  function fetchPayees(){
    return fetch('/me/payees').then(function(r){ if(r.status===401){ window.location.href='/login'; return {ok:false, payees:[]}; } return r.json(); });
  }
  function appendSection(title, lines){
    lines = Array.isArray(lines) ? lines : [];
    var out = '';
    out += '=== ' + title + ' ===\n';
    if(lines.length === 0){ out += '(no logs)\n'; }
    else { for(var i=0;i<lines.length;i++){ out += String(lines[i]) + '\n'; } }
    out += '-----------------------------\n';
    return out;
  }
  function loadHeader(){ console.log('[App] loadHeader'); fetchMe().then(function(d){ console.log('[App] /me ->', d); if(!d||!d.ok) return; var u=document.getElementById('hdr_user'); var p=document.getElementById('hdr_policy'); if(u) u.textContent = 'Welcome, ' + d.username; if(p) p.textContent = 'Policy: ' + (d.policy||'Per-Operation'); }); }
  function loadPayees(){ console.log('[App] loadPayees'); var sel=document.getElementById('to_payee_select'); if(!sel) return; fetchPayees().then(function(d){ console.log('[App] /me/payees ->', d); if(!d||!d.ok) return; sel.innerHTML=''; var opt=document.createElement('option'); opt.value=''; opt.textContent='— Select payee —'; sel.appendChild(opt); (d.payees||[]).forEach(function(p){ var o=document.createElement('option'); o.value=p.account_no; o.textContent=p.name + ' — ' + p.account_no; sel.appendChild(o); }); }); if(sel && !sel._bound){ sel.addEventListener('change', function(){ var to=document.getElementById('to_acc'); if(to) to.value = sel.value; }); sel._bound=true; } }
  function loadAccounts(){ console.log('[App] loadAccounts');
    var accSel = document.getElementById('acc_select');
    var fromSel = document.getElementById('from_acc_select');
    if(!accSel && !fromSel){ return; }
    fetchAccounts().then(function(d){ console.log('[App] /me/accounts ->', d); if(!d||!d.ok){ return; }
      function fmt(a){ return a.account_no; }
      if(accSel){ accSel.innerHTML=''; }
      if(fromSel){ fromSel.innerHTML=''; }
      (d.accounts||[]).forEach(function(a){
        var o1=document.createElement('option'); o1.value=a.account_no; o1.textContent=fmt(a); if(accSel) accSel.appendChild(o1);
        var o2=document.createElement('option'); o2.value=a.account_no; o2.textContent=fmt(a); if(fromSel) fromSel.appendChild(o2);
      });
      if(d.default){ if(accSel) accSel.value = d.default; if(fromSel) fromSel.value = d.default; }
    });
  }
  function loadTransactions(){
    console.log('[App] loadTransactions');
    var body = document.getElementById('txn_body'); if(!body) return;
    fetch('/me/transactions?limit=10').then(function(r){ if(r.status===401){ window.location.href='/login'; return {ok:false, transactions:[]}; } return r.json(); })
    .then(function(d){ if(!d||!d.ok){ return; } body.innerHTML='';
      d.transactions.forEach(function(t){
        var tr=document.createElement('tr');
        function cell(text, align){ var td=document.createElement('td'); td.style.padding='8px'; if(align==='right'){ td.style.textAlign='right'; } td.textContent=text; return td; }
        var dt = new Date(t.created_at); var when = isNaN(dt.getTime()) ? t.created_at : dt.toLocaleString();
        tr.appendChild(cell(when));
        tr.appendChild(cell(t.from || '—'));
        tr.appendChild(cell(t.to || '—'));
        tr.appendChild(cell(Number(t.amount).toFixed(2), 'right'));
        body.appendChild(tr);
      });
    });
  }
  function doLogin(){ appendLog('[UI] Login clicked'); var user=document.getElementById('user').value.trim(); var pass=document.getElementById('pass').value.trim(); var e=getEve(); fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user:user, pass:pass, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ if(d.ok) setStatus('Logged in as ' + user); else setStatus('Login failed'); var lines=d.logs||[]; if(!lines.length){lines=['[Login] No logs returned from server.'];} appendLog(appendSection('Login', lines)); }).catch(function(err){ appendLog('Login error: ' + (err&&err.message?err.message:err)); }); }
  function checkBalance(){ appendLog('[UI] Check Balance clicked'); var btn=document.getElementById('btn_balance'); if(btn){ btn.disabled=true; btn.textContent='Checking…'; } var sel=document.getElementById('acc_select'); var account= sel? String(sel.value||'').trim() : ''; var e=getEve(); fetch('/balance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account:account, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Balance] No logs returned from server.'];} appendLog(appendSection('Balance', lines)); if(d.ok){ if(d.security_warning){ showBanner('warn', 'Security warning: BB84 channel was unstable. Data shown with caution.'); } else { clearBanner(); } } else { showBanner('error', d.status || 'Security check failed.'); if(d.force_logout){ startLogoutCountdown(3); } } }).catch(function(err){ appendLog('Balance error: ' + (err&&err.message?err.message:err)); showBanner('error', 'Balance error: ' + (err&&err.message?err.message:err)); }).finally(function(){ if(btn){ btn.disabled=false; btn.textContent='Check Balance'; } }); }
  function doTransfer(){ appendLog('[UI] Transfer clicked'); var btn=document.getElementById('btn_transfer'); if(btn){ btn.disabled=true; btn.textContent='Transferring…'; } var fromSel=document.getElementById('from_acc_select'); var from_acc= fromSel? String(fromSel.value||'').trim() : ''; var to_acc=document.getElementById('to_acc').value.trim(); var amount=parseFloat(document.getElementById('amount').value); var e=getEve(); fetch('/transfer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({from_acc:from_acc, to_acc:to_acc, amount:amount, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Transfer] No logs returned from server.'];} appendLog(appendSection('Transfer', lines)); if(d.ok){ clearBanner(); loadAccounts(); loadTransactions(); } else { showBanner('error', d.status || 'Security check failed. Transfer blocked.'); if(d.force_logout){ startLogoutCountdown(3); } } }).catch(function(err){ appendLog('Transfer error: ' + (err&&err.message?err.message:err)); showBanner('error', 'Transfer error: ' + (err&&err.message?err.message:err)); }).finally(function(){ if(btn){ btn.disabled=false; btn.textContent='Transfer Money'; } }); }
  function doLogout(){ fetch('/logout',{method:'POST'}).then(function(){ window.location.href='/login'; }).catch(function(){ window.location.href='/login'; }); }
  function bindHandlers(){ console.log('[App] bindHandlers'); var bb=document.getElementById('btn_balance'); var bt=document.getElementById('btn_transfer'); var blo=document.getElementById('btn_logout'); var btop=document.getElementById('btn_dev_topup'); if(bb&&!bb._bound){ bb.addEventListener('click', checkBalance); bb._bound=true;} if(bt&&!bt._bound){ bt.addEventListener('click', doTransfer); bt._bound=true;} if(blo&&!blo._bound){ blo.addEventListener('click', doLogout); blo._bound=true;} if(btop&&!btop._bound){ btop.addEventListener('click', function(){ var amtEl=document.getElementById('dev_topup_amount'); var amt = parseFloat(amtEl && amtEl.value ? amtEl.value : '1000'); if(!isFinite(amt)||amt<=0){ amt=1000; } fetch('/dev/topup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({amount:amt})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||'Top up complete'); loadAccounts(); loadTransactions(); appendLog(appendSection('Dev TopUp', [d.status||JSON.stringify(d)])); }).catch(function(err){ appendLog('Top up error: '+(err&&err.message?err.message:err)); }); }); btop._bound=true;} window.checkBalance=checkBalance; window.doTransfer=doTransfer; window.doLogout=doLogout; loadHeader(); loadAccounts(); loadTransactions(); loadPayees(); clearBanner(); appendLog('[Init] Event handlers bound'); var bcl = document.getElementById('btn_copy_logs');if(bcl && !bcl._bound){bcl.addEventListener('click', copyLogs);bcl._bound = true;}}
  if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded', bindHandlers); } else { bindHandlers(); }
})();
