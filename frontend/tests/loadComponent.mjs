import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {transformWithOxc} from 'vite';
const require=createRequire(import.meta.url);
const compiled=new Map();
async function moduleUrl(file) {
  if(compiled.has(file.href))return compiled.get(file.href);
  const source=await readFile(file,'utf8');
  const result=await transformWithOxc(source,file.pathname,{jsx:{runtime:'classic'}});
  const imports=[...result.code.matchAll(/from (['"])(.*?)\1/g)];
  let code=result.code;
  for(const match of imports) {
    const specifier=match[2];
    const url=specifier==='react' ? pathToFileURL(require.resolve('react')).href : specifier.endsWith('.jsx') ? await moduleUrl(new URL(specifier,file)) : new URL(specifier,file).href;
    code=code.replace(match[0],`from '${url}'`);
  }
  const url=`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;compiled.set(file.href,url);return url;
}
export async function loadComponent(file) {return import(await moduleUrl(file));}
