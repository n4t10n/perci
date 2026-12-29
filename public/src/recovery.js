const $ = id => document.getElementById(id);
const request = $('request'), reset = $('reset'), feedback = $('feedback');
async function send(body){
  const response = await fetch('/api/auth/recovery',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),credentials:'same-origin',cache:'no-store'});
  const data = await response.json();
  if(!response.ok)throw new Error(data.error || 'No pudimos completar la operación.');
  return data;
}
async function perform(event, callback){
  event.preventDefault();
  const button=event.currentTarget.querySelector('button');
  if(button.disabled)return;
  button.disabled=true;feedback.textContent='Un momento…';
  try{await callback();}catch(error){feedback.textContent=error.message || 'No pudimos conectar.';}finally{button.disabled=false;}
}
request.addEventListener('submit',event=>perform(event,async()=>{
  const email=$('request-email').value;
  const result=await send({action:'request',email});
  if(result.requested!==true)throw new Error('No pudimos completar la solicitud.');
  $('reset-email').value=email;reset.hidden=false;
  feedback.textContent='Si existe una cuenta con ese correo, vas a recibir un código. Revisá también el correo no deseado.';
  $('code').focus();
}));
reset.addEventListener('submit',event=>perform(event,async()=>{
  const password=$('password').value;
  if(password!==$('confirm').value)throw new Error('Las contraseñas no coinciden.');
  try{
    const result=await send({action:'reset',email:$('reset-email').value,code:$('code').value,password});
    if(result.reset!==true)throw new Error('No se confirmó el cambio.');
    reset.reset();reset.hidden=true;request.reset();request.hidden=true;
    feedback.textContent=result.sessionsRevoked===true?'Contraseña cambiada. Volvé a iniciar sesión.':'Contraseña cambiada. No pudimos confirmar el cierre de otras sesiones; revisá con soporte.';
  }finally{$('password').value='';$('confirm').value='';$('code').value='';}
}));
