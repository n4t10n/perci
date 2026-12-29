const q=id=>document.getElementById(id);
const VERSION='1.20.0-qa-draft';
const endpoints={session:'/api/auth/session',login:'/api/auth/login',logout:'/api/auth/logout',legal:'/api/legal'};
let active=false,busy=false,friendship='';
function feedback(message){q('legal-feedback').textContent=message;}
function show(id,visible){q(id).hidden=!visible;}
function updateSource(){
  const fragment=location.hash.slice(1);
  const [section,search='']=fragment.split('?');
  const candidate=new URLSearchParams(search).get('amistad')||'';
  friendship=section==='moderacion'&&/^[0-9a-fA-F-]{36}$/.test(candidate)?candidate:'';
  const code=new URLSearchParams(search).get('codigo')||'';
  if(section==='moderacion'&&/^PERC-[A-Za-z0-9_-]{16}$/.test(code))q('legal-code').value=code;
  q('legal-source').textContent=friendship?'Una amistad o solicitud de Percí seleccionada.':'Ingresá el código de rutina compartida.';
  show('legal-code-label',!friendship);show('legal-code',!friendship);
  q('legal-code').required=!friendship;
  if(section==='moderacion')q('moderacion').scrollIntoView();
}
async function request(path,body){
  const opts={credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json'}};
  if(body!==undefined){opts.method='POST';opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(body);}
  const response=await fetch(path,opts);
  let data;try{data=await response.json();}catch{throw Error('No pudimos verificar la respuesta.');}
  if(!response.ok){const error=Error(data.error||'No pudimos completar la solicitud.');error.status=response.status;throw error;}
  return data;
}
const legal=(action,body={})=>request(endpoints.legal,{action,...body});
function setActive(value){
  active=value;
  show('legal-login',!value);show('legal-logout',value);show('legal-report',value);
  show('legal-accept',false);show('legal-delete',false);show('legal-cancel-delete',false);
  q('legal-blocked').replaceChildren();
  if(!value){
    q('legal-acceptance-status').textContent='Iniciá sesión para consultar tu aceptación.';
    q('legal-deletion-status').textContent='Iniciá sesión para consultar o crear una solicitud.';
    q('legal-blocked').textContent='Iniciá sesión para gestionar tus bloqueos.';
  }
}
function blockedList(items){
  const root=q('legal-blocked');root.replaceChildren();
  if(!Array.isArray(items)||!items.length){root.textContent='No hay usuarios bloqueados.';return;}
  for(const item of items){
    const row=document.createElement('div'),name=document.createElement('span'),button=document.createElement('button');
    name.textContent=String(item.name||'Usuario de Percí');
    button.type='button';button.className='secondary';button.textContent='Desbloquear';
    button.addEventListener('click',()=>run(async()=>{
      await legal('unblock',{target:item.id});await refresh();feedback('Usuario desbloqueado. No se restauró la amistad.');
    }));
    row.append(name,button);root.append(row);
  }
}
async function refresh(){
  const status=await request(endpoints.session);
  setActive(status.authenticated===true&&!!status.user);
  q('legal-session').textContent=active?'Sesión verificada: '+String(status.user.email||status.user.name||'tu cuenta'):'Iniciá sesión con tu cuenta de QA.';
  if(!active)return;
  const data=await request(endpoints.legal);
  q('legal-acceptance-status').textContent=data.accepted?'Aceptación QA registrada.':'Todavía no aceptaste esta versión. Leé los documentos y confirmá si estás de acuerdo.';
  show('legal-accept',!data.accepted);
  if(data.deletion){
    q('legal-deletion-status').textContent='Solicitud registrada · '+String(data.deletion.id)+' · '+(data.deletion.status==='processing'?'en procesamiento.':'pendiente de procesamiento. No se ha eliminado tu cuenta todavía.');
    show('legal-cancel-delete',data.deletion.status==='pending');
  }else{q('legal-deletion-status').textContent='No hay una solicitud de eliminación pendiente.';show('legal-delete',true);}
  blockedList(data.blocked);
}
async function run(fn){
  if(busy)return;busy=true;feedback('');
  const buttons=[...document.querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
  try{await fn();}catch(error){
    feedback(error.message||'Ocurrió un error.');
    if(error.status===401){setActive(false);q('legal-session').textContent='La sesión venció. Iniciá sesión nuevamente.';}
  }finally{busy=false;buttons.forEach(b=>b.disabled=false);}
}
function source(){
  if(friendship)return {friendship};
  const code=q('legal-code').value.trim();
  if(!/^PERC-[A-Za-z0-9_-]{16}$/.test(code))throw Error('Ingresá un código de rutina válido.');
  return {code};
}
q('legal-login').addEventListener('submit',event=>{
  event.preventDefault();run(async()=>{
    const email=q('legal-email').value.trim(),password=q('legal-password').value;
    q('legal-password').value='';
    await request(endpoints.login,{email,password});await refresh();
  });
});
q('legal-logout').addEventListener('click',()=>run(async()=>{await request(endpoints.logout,{});await refresh();feedback('Sesión cerrada.');}));
q('legal-accept').addEventListener('submit',event=>{
  event.preventDefault();run(async()=>{
    if(q('legal-age').value!=='18+')throw Error(q('legal-age').value==='16-17'?'El acceso para 16 y 17 años todavía requiere autorización validada. No ingreses más datos.':'Percí está previsto para personas de 16 años en adelante.');
    if(!q('legal-accepted').checked)throw Error('Confirmá que aceptás las condiciones.');
    await legal('accept',{version:VERSION,accepted:true,adultConfirmed:true,ageBand:'18+'});await refresh();feedback('Aceptación QA registrada.');
  });
});
q('legal-delete').addEventListener('submit',event=>{
  event.preventDefault();run(async()=>{
    if(q('legal-confirm').value.trim()!=='ELIMINAR')throw Error('Escribí ELIMINAR para confirmar.');
    const response=await legal('requestDeletion',{confirmation:'ELIMINAR'});
    if(response.requested!==true)throw Error('No pudimos verificar el registro de tu solicitud.');
    q('legal-confirm').value='';await refresh();feedback('Solicitud registrada. Está pendiente de eliminación efectiva.');
  });
});
q('legal-cancel-delete').addEventListener('click',()=>run(async()=>{
  const response=await legal('cancelDeletion');
  await refresh();feedback(response.cancelled?'Solicitud cancelada.':'No se pudo cancelar: puede estar en procesamiento.');
}));
q('legal-report').addEventListener('submit',event=>{
  event.preventDefault();run(async()=>{
    const response=await legal('report',{...source(),reason:q('legal-reason').value});
    if(response.reported!==true)throw Error('No pudimos verificar la denuncia.');
    feedback('Denuncia registrada para revisión. Código: '+String(response.id||''));
  });
});
q('legal-block').addEventListener('click',()=>run(async()=>{
  const target=source();
  if(!window.confirm('¿Bloquear a este usuario? Se eliminará la amistad y no podrá enviarte nuevas solicitudes.'))return;
  const response=await legal('block',target);
  if(response.blocked!==true)throw Error('No pudimos verificar el bloqueo.');
  await refresh();feedback('Usuario bloqueado.');
}));
window.addEventListener('hashchange',updateSource);
updateSource();run(refresh);
