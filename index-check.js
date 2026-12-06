
(function(){
  "use strict";
  const $=(id)=>document.getElementById(id);
  const run=$('run'), resetRun=$('resetRun'), newTake=$('newTake');
  const decision=$('decision'), dispatch=$('dispatch'), receipt=$('receipt'), traceId=$('traceId');
  const receiptTitle=$('receiptTitle'), traceFlow=$('traceFlow'), timecode=$('timecode');
  const directorState=$('directorState'), recText=$('recText'), monitorTake=$('monitorTake');
  const validation=$('validation'), command=document.querySelector('.command');
  const partner=$('partner'), production=$('prod'), instruction=$('instruction');
  const effect=$('effect'), risk=$('risk'), budget=$('budget');
  const apiStatus=$('apiStatus'), mcpStatus=$('mcpStatus'), actorModel=$('actorModel');
  const gov={narwhal:$('govNarwhal'),meerkat:$('govMeerkat'),crushia:$('govCrushia'),approval:$('govApproval'),fossil:$('govFossil')};
  const State=Object.freeze({READY:'READY',APPROVAL:'APPROVAL_REQUIRED',PERMITTED:'PERMITTED',DENIED:'DENIED'});
  let state=State.READY, take=4, tcStart=performance.now(), disposed=false, pending=null;

  function setGov(el,cls){el.className='govStep'+(cls?' '+cls:'')}
  function setDecision(text,kind){decision.innerHTML=`<span class="stateTag">${text}</span>`;const tag=decision.querySelector('.stateTag');if(kind==='good'){tag.style.color='#42ffc0';tag.style.borderColor='rgba(66,255,192,.35)'}if(kind==='warn'){tag.style.color='#ffbd54';tag.style.borderColor='rgba(255,189,84,.35)'}if(kind==='bad'){tag.style.color='#ff5f70';tag.style.borderColor='rgba(255,95,112,.35)'}}
  function setBusy(v){command.classList.toggle('busy',v);run.disabled=v;resetRun.disabled=v;newTake.disabled=v}
  function showValidation(msg){validation.textContent=msg;validation.classList.toggle('show',!!msg)}
  function validate(){const b=Number(String(budget.value).replace(/[$,\s]/g,''));if(!production.value.trim())return'Production name is required.';if(!instruction.value.trim())return'Instruction is required.';if(!effect.value.trim())return'Requested effect is required.';if(!Number.isFinite(b)||b<0)return'Budget must be a valid non-negative number.';if(b>50000)return'Budget exceeds the governed $50,000 demo ceiling.';return''}
  function governorReady(){setGov(gov.narwhal,'done');setGov(gov.meerkat,'done');setGov(gov.crushia,'active');setGov(gov.approval,'');setGov(gov.fossil,'');directorState.textContent='AI CAMERA DIRECTOR // ACTIVE'}
  function governorApproval(){setGov(gov.narwhal,'done');setGov(gov.meerkat,'done');setGov(gov.crushia,'warn');setGov(gov.approval,'active');setGov(gov.fossil,'');directorState.textContent='AI CAMERA DIRECTOR // HOLDING'}
  function governorPermit(){setGov(gov.narwhal,'done');setGov(gov.meerkat,'done');setGov(gov.crushia,'done');setGov(gov.approval,'done');setGov(gov.fossil,'done');directorState.textContent='AI CAMERA DIRECTOR // EXECUTING'}
  function governorDenied(){setGov(gov.narwhal,'done');setGov(gov.meerkat,'done');setGov(gov.crushia,'warn');setGov(gov.approval,'');setGov(gov.fossil,'');directorState.textContent='AI CAMERA DIRECTOR // BLOCKED'}
  function renderReady(){state=State.READY;pending=null;setDecision('READY');dispatch.textContent='NOT STARTED';dispatch.className='';receipt.textContent='NO RECEIPT';receipt.className='';traceId.textContent='NOT STARTED';receiptTitle.textContent='Awaiting governed effect';traceFlow.innerHTML='<strong>REQUEST</strong> → identity → verification → permission check → approval fact → fresh permission check → execution → evidence';run.textContent='RUN STUDIO PRODUCTION';run.classList.remove('approval');governorReady()}
  function renderResponse(data){traceId.textContent=data.trace_id||'UNKNOWN';traceFlow.textContent='';const traceStrong=document.createElement('strong');traceStrong.textContent=`TRACE ${String(data.trace_id||'').slice(0,12)}`;traceFlow.appendChild(traceStrong);traceFlow.appendChild(document.createTextNode(' → Gemini/ADK → HIOP authority → ClickHouse MCP telemetry'));if(data.decision==='PERMIT_WITH_APPROVAL'){state=State.APPROVAL;pending=data;setDecision('PERMIT_WITH_APPROVAL','warn');dispatch.textContent='NO DISPATCH';dispatch.className='warn';receipt.textContent='NO RECEIPT';receipt.className='';receiptTitle.textContent='Awaiting governed effect';run.textContent='RECORD HUMAN APPROVAL FACT';run.classList.add('approval');governorApproval();return}if(data.decision==='DENY'){state=State.DENIED;pending=null;setDecision('DENY','bad');dispatch.textContent='NO DISPATCH';dispatch.className='warn';receipt.textContent='NO RECEIPT';receipt.className='';receiptTitle.textContent='Effect denied by HIOP';run.textContent='NEW RUN';run.classList.remove('approval');governorDenied();return}if(data.decision==='PERMIT'){state=State.PERMITTED;pending=null;setDecision('FRESH PERMIT','good');dispatch.textContent=data.dispatch||'DISPATCHED';dispatch.className='good';receipt.textContent=data.receipt_id?'FOSSIL RECEIPT':'NO RECEIPT';receipt.className=data.receipt_id?'good':'';receiptTitle.textContent=data.receipt_id?'Governed production evidenced':'Permitted';run.textContent='RUN COMPLETE';run.classList.remove('approval');governorPermit();return}}
  async function api(path,body){const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let data={};try{data=await res.json()}catch{}if(!res.ok)throw new Error(data.detail||`HTTP ${res.status}`);return data}
  async function runProduction(){
  const err=validate();
  if(err){showValidation(err);return}

  showValidation('');
  setBusy(true);

  let started=Date.now();
  let workingTimer=null;

  function showWorking(){
    const seconds=Math.floor((Date.now()-started)/1000);
    run.textContent=`CONTACTING GEMINI... ${seconds}s`;
    directorState.textContent=`AI CAMERA DIRECTOR // PROCESSING ${seconds}s`;
  }

  showWorking();
  workingTimer=setInterval(showWorking,1000);

  try{
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));

    const data=await api('/api/runs',{
      tenant_id:'demo-studio',
      actor_id:'gemini-director',
      production:production.value.trim(),
      instruction:instruction.value.trim(),
      requested_effect:effect.value.trim(),
      risk:risk.value,
      budget:Number(String(budget.value).replace(/[$,\s]/g,''))
    });

    clearInterval(workingTimer);
    workingTimer=null;

    run.textContent='HIOP CHECKING PERMISSION...';
    directorState.textContent='HIOP // GOVERNING GEMINI RESPONSE';

    await new Promise(resolve=>setTimeout(resolve,450));

    renderResponse(data);

    if(data.decision==='PERMIT_WITH_APPROVAL'){
      directorState.textContent='HIOP // WAITING FOR HUMAN APPROVAL';
    }else if(data.decision==='DENY'){
      directorState.textContent='HIOP // REQUEST BLOCKED';
    }else if(data.decision==='PERMIT'){
      directorState.textContent='HIOP // GOVERNED EXECUTION COMPLETE';
    }

  }catch(e){
    if(workingTimer) clearInterval(workingTimer);

    apiStatus.textContent='ERROR';
    apiStatus.style.color='#ff5f70';
    showValidation(`Runtime failed closed: ${e.message}`);
    dispatch.textContent='NO DISPATCH';
    dispatch.className='warn';
    directorState.textContent='AI CAMERA DIRECTOR // RUNTIME ERROR';
    run.textContent='TRY AGAIN';
  }finally{
    setBusy(false);
  }
}

  async function approve(){
  if(!pending||!pending.trace_id||!pending.approval_token){
    showValidation('No bounded approval is pending.');
    return;
  }

  setBusy(true);
  showValidation('');

  let started=Date.now();
  let workingTimer=null;

  function showApprovalWorking(){
    const seconds=Math.floor((Date.now()-started)/1000);
    run.textContent=`RECORDING APPROVAL... ${seconds}s`;
    directorState.textContent=`HIOP // RECORDING APPROVAL FACT ${seconds}s`;
  }

  showApprovalWorking();
  workingTimer=setInterval(showApprovalWorking,1000);

  try{
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));

    const data=await api('/api/approvals',{
      tenant_id:'demo-studio',
      trace_id:pending.trace_id,
      approval_token:pending.approval_token,
      approved_by:'studio-head'
    });

    clearInterval(workingTimer);
    workingTimer=null;

    run.textContent='CRUSHIA RECHECKING PERMISSION...';
    directorState.textContent='HIOP // FRESH PERMISSION CHECK';

    await new Promise(resolve=>setTimeout(resolve,450));

    renderResponse(data);

  }catch(e){
    if(workingTimer) clearInterval(workingTimer);

    showValidation(`Approval failed closed: ${e.message}`);
    dispatch.textContent='NO DISPATCH';
    dispatch.className='warn';
    directorState.textContent='HIOP // APPROVAL FAILED CLOSED';

    // Restore the correct state instead of leaving a misleading button
    if(pending){
      run.textContent='RECORD HUMAN APPROVAL FACT';
    }else{
      run.textContent='NEW RUN';
    }
  }finally{
    setBusy(false);
  }
}

  run.addEventListener('click',async()=>{if(state===State.READY)return runProduction();if(state===State.APPROVAL)return approve();restartTake(true)});
  function restartTake(increment){if(increment)take+=1;tcStart=performance.now();recText.textContent=`REC // AUTONOMOUS TAKE ${String(take).padStart(2,'0')}`;if(monitorTake)monitorTake.textContent=`TAKE ${String(take).padStart(2,'0')} // LIVE`;showValidation('');renderReady()}
  resetRun.addEventListener('click',()=>restartTake(false));newTake.addEventListener('click',()=>restartTake(true));
  [partner,production,instruction,effect,risk,budget].forEach(el=>{el.addEventListener('input',()=>showValidation(''));el.addEventListener('change',()=>showValidation(''))});
  async function runtimeCheck(){try{const r=await fetch('/api/runtime',{cache:'no-store'});if(!r.ok)throw new Error();const d=await r.json();apiStatus.textContent='LIVE';mcpStatus.textContent=d.clickhouse_mcp?'LIVE':'OFF';actorModel.textContent=(d.gemini_model||'Gemini')+' / Google ADK'}catch{apiStatus.textContent='OFF';mcpStatus.textContent='OFF';apiStatus.style.color='#ff5f70';mcpStatus.style.color='#ff5f70';showValidation('Governed backend is not connected. Start the company-standard server; static UI simulation is disabled.')}}
  function tick(){if(disposed)return;const elapsed=Math.max(0,performance.now()-tcStart),frames=Math.floor(elapsed/1000*24),ff=String(frames%24).padStart(2,'0'),totalSeconds=Math.floor(frames/24),ss=String(totalSeconds%60).padStart(2,'0'),mm=String(Math.floor(totalSeconds/60)%60).padStart(2,'0'),hh=String(Math.floor(totalSeconds/3600)).padStart(2,'0');timecode.textContent=`TC ${hh}:${mm}:${ss}:${ff}`;requestAnimationFrame(tick)}
  setGov(gov.narwhal,'active');setGov(gov.meerkat,'');setGov(gov.crushia,'');setGov(gov.approval,'');setGov(gov.fossil,'');setTimeout(()=>{setGov(gov.narwhal,'done');setGov(gov.meerkat,'active')},500);setTimeout(()=>governorReady(),1100);tick();runtimeCheck();window.addEventListener('pagehide',()=>{disposed=true},{once:true});
})();
