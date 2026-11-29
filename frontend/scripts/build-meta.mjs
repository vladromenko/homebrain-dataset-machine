import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,readdirSync} from 'node:fs';
import {resolve,relative} from 'node:path';
const root=resolve(import.meta.dirname,'../..');
const folder=resolve(root,'homebrain/static/lab');
const hash=value=>createHash('sha256').update(value).digest('hex');
function files(directory) {
 return readdirSync(directory,{withFileTypes:true}).flatMap(entry=>entry.isDirectory()?files(resolve(directory,entry.name)):[resolve(directory,entry.name)]);
}
const assets=Object.fromEntries(files(folder).filter(file=>!file.endsWith('/build.json')).sort().map(file=>[relative(folder,file),hash(readFileSync(file))]));
const source_commit=execFileSync('git',['-C',root,'rev-parse','HEAD'],{encoding:'utf8'}).trim();
writeFileSync(resolve(folder,'build.json'),JSON.stringify({app_id:'homebrain-lab-operator',source_commit,frontend_hash:hash(JSON.stringify(assets)),assets,built_at:new Date().toISOString()},null,2)+'\n');
