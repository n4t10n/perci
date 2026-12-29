import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=p=>readFileSync(new URL('../'+p,import.meta.url),'utf8');
const html=read('public/legal.html'), js=read('public/src/legal.js'), app=read('public/src/app.js'),
  account=read('public/src/account-ui.js'), sw=read('public/sw.js');
test('legal portal is usable without installing the app and is marked QA',()=>{
 assert.match(html,/id="eliminar"/);assert.match(html,/id="legal-login"/);assert.match(html,/id="legal-confirm"/);
 assert.match(html,/name="robots" content="noindex,nofollow"/);
 assert.match(html,/valentin@iwebtecnology\.com/);
 assert.match(account,/legal\.html#eliminar/);
 assert.match(app,/legal\.html#privacidad/);
 assert.match(sw,/\.\/legal\.html/);
 assert.match(sw,/legal\.js\?v=1\.20\.0/);
});
test('report and block routes and confirmed pending deletion',()=>{
 assert.match(app,/legal\.html#moderacion\?amistad=/);
 assert.match(app,/legal\.html#moderacion\?codigo=/);
 assert.match(js,/legal\('report'/);assert.match(js,/legal\('block'/);
 assert.match(js,/response\.requested!==true/);
 assert.match(js,/pendiente de eliminación efectiva/);
 assert.doesNotMatch(js,/\.innerHTML\s*=/);
});
test('neutral age check precedes account identifiers',()=>{
 assert.match(account,/account-age-range/);
 assert.match(account,/age==='18\+'/);
 assert.match(account,/No ingreses tus datos personales/);
 assert.match(app,/setRegisterAge\(event\.target\.value\)/);
 assert.match(html,/id="menores"/);
});
