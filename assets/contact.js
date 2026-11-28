(() => {
 'use strict';
 const API='https://6hy5v6405n5f1br8.dyb.lambda-web.us-east-2.on.aws';
 const form=document.getElementById('contact-form'),status=document.getElementById('contact-status'),submit=document.getElementById('send-inquiry'),retry=document.getElementById('retry-form');
 let token;
 const show=(text,error=false)=>{status.textContent=text;status.dataset.error=String(error);};
 async function setup(preserveMessage=false) {
  submit.disabled=true;retry.hidden=true;
  try {const r=await fetch(API+'/v1/contact/challenge',{signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error();const data=await r.json();if(typeof data.token!=='string')throw Error();token=data.token;submit.disabled=false;if(!preserveMessage)show('Your inquiry is ready to send.');}
  catch {show('The form is temporarily unavailable. Your entries are still here. Please retry, or use the consultation calendar above.',true);retry.hidden=false;}
 }
 retry.addEventListener('click',()=>setup());
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(!token||!form.reportValidity())return;
  submit.disabled=true;retry.hidden=true;show('Sending your inquiry…');
  try {
   const body=Object.fromEntries(new FormData(form));body.token=token;
   const r=await fetch(API+'/v1/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
   const data=await r.json();
   if(!r.ok||data.accepted!==true){const messages={invalid_inquiry:'Please check your required fields and email address.',form_expired:'The form expired or was submitted too quickly. Please try again.',too_many_requests:'Too many inquiries have been submitted. Please try again later.'};throw Error(messages[data.error]||'We could not send your inquiry. Please try again later.');}
   token=null;show('Thank you—our email service accepted your inquiry for delivery. We’ll respond after it reaches our inbox and we review it. No appointment or payment was created.');
  }catch(e){token=null;show((e.name==='TimeoutError'||e.name==='TypeError'?'We could not confirm delivery. Your entries are still here; please avoid immediately resending.':e.message)+' Your entries have been kept.',true);retry.hidden=false;}
 });
 setup();
 fetch(API+'/v1/config',{signal:AbortSignal.timeout(15000)}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(c=>{
  if(c.business==='yakstack'&&c.service==='consulting'&&Number.isInteger(c.amountMinor)&&Number.isInteger(c.durationMinutes))document.getElementById('consultation-offer').textContent=`Ready to talk? Book a ${c.durationMinutes}-minute consultation for ${new Intl.NumberFormat('en-US',{style:'currency',currency:c.currency,maximumFractionDigits:c.amountMinor%100?2:0}).format(c.amountMinor/100)}.`;
 }).catch(()=>{});
})();
