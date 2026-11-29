import {defineConfig} from '@playwright/test';
import {fileURLToPath} from 'node:url';
export default defineConfig({
 testDir:'./browser-tests',fullyParallel:false,workers:1,timeout:30000,
 use:{baseURL:'http://127.0.0.1:8097',trace:'retain-on-failure',screenshot:'only-on-failure'},
 projects:[{name:'1280x800',use:{viewport:{width:1280,height:800}}},{name:'1440x900',use:{viewport:{width:1440,height:900}}}],
 webServer:{command:'.venv/bin/python -m uvicorn evaluation.browser_app:app --host 127.0.0.1 --port 8097 --no-access-log',
  cwd:fileURLToPath(new URL('..',import.meta.url)),url:'http://127.0.0.1:8097/api/health',reuseExistingServer:false},
 reporter:[['list'],['json',{outputFile:'test-results/browser-results.json'}]],
});
