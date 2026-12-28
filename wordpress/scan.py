#!/usr/bin/env python3
"""Load each stalled WordPress plugin on current WordPress and record fatal errors. Resumable."""
import json,os,re,subprocess,sys,time,urllib.request,urllib.parse,zipfile,shutil,datetime
H=os.path.dirname(os.path.abspath(__file__)); S=os.environ.get('WORK','/tmp/wpscan'); PORT=9480
SHARD,SHARDS=int(sys.argv[1]),int(sys.argv[2]); OUT=os.path.abspath(sys.argv[3]); LOG=S+'/log/log.jsonl'
for d in('plugins','mu','log','zips'): os.makedirs(S+'/'+d,exist_ok=True)
shutil.copy(H+'/scan.php',S+'/mu/scan.php')
todo=json.load(open(H+'/plugins.json'))[SHARD::SHARDS]
done={json.loads(l)['slug'] for l in open(OUT)} if os.path.exists(OUT) else set()
def get(u,scan='',t=60):
    r=urllib.request.Request(f'http://127.0.0.1:{PORT}'+u,headers={'X-Scan':scan} if scan else {})
    try:
        with urllib.request.urlopen(r,timeout=t) as f: return f.status,f.read().decode('utf8','replace')
    except urllib.error.HTTPError as e: return e.code,e.read().decode('utf8','replace')
    except Exception as e: return 0,str(e)
srv=None
def start():
    global srv
    stop()
    cmd=['wp-playground-cli','server','--port',str(PORT),'--wp',os.environ.get('WP','latest'),'--php',os.environ.get('PHPV','8.3'),'--workers','6','--verbosity','quiet',
      '--define-bool','WP_DISABLE_FATAL_ERROR_HANDLER','true','--define-bool','DISABLE_WP_CRON','true','--define','WP_MEMORY_LIMIT','512M',
      '--mount',S+'/plugins:/wordpress/wp-content/plugins','--mount',S+'/mu:/wordpress/wp-content/mu-plugins','--mount',S+'/log:/scanlog']
    srv=subprocess.Popen(cmd,stdout=open(S+'/server.log','w'),stderr=subprocess.STDOUT)
    for _ in range(90):
        time.sleep(2)
        c,b=get('/',t=20)
        if c in(200,301,302): return
    raise SystemExit('server did not start')
def stop():
    global srv
    if srv: srv.terminate(); srv.wait(20); srv=None
def fetch(slug):
    d=S+'/plugins/'+slug
    if os.path.isdir(d): return True
    z=S+'/zips/'+slug+'.zip'
    try:
        if not os.path.exists(z): urllib.request.urlretrieve(f'https://downloads.wordpress.org/plugin/{slug}.latest-stable.zip',z)
        with zipfile.ZipFile(z) as f:
            if any(n.startswith('/') or '..' in n.split('/') for n in f.namelist()): return False
            f.extractall(S+'/plugins')
        return os.path.isdir(d)
    except Exception as e: print(slug,e); return False
def main_file(slug):
    d=S+'/plugins/'+slug
    for f in sorted(os.listdir(d),key=lambda f:(f!=slug+'.php',f)):
        if f.endswith('.php') and re.search(rb'^[ \t/*#@]*Plugin Name:',open(d+'/'+f,'rb').read(8192),re.M|re.I): return slug+'/'+f
def run():
    fetch('woocommerce'); start(); base={}
    for mode in('0','wc'):
        get('/?scan_reset='+mode); 
        if mode=='wc': get('/?scan_activate=woocommerce/woocommerce.php','base')
        c,b=get('/wp-admin/index.php?scan_menu=1','base'); base[mode]=set(json.loads(b)) if b.startswith('[') else set()
    print('baseline',{k:len(v) for k,v in base.items()},'todo',len(todo),'done',len(done),flush=True)
    for n,p in enumerate(todo):
        s=p['slug']
        if s in done: continue
        row=dict(p)
        if not fetch(s): row['note']='no download'
        else:
            mf=main_file(s)
            if not mf: row['note']='no main file'
            else:
                wc='woocommerce' in p['needs'] or 'woocommerce' in s or 'woo' in s.split('-')
                mode='wc' if wc else '0'
                open(LOG,'w').close()
                c,b=get('/?scan_reset='+mode)
                if b.strip()!='reset': start(); get('/?scan_reset='+mode)
                c,b=get('/?scan_activate='+urllib.parse.quote(mf),s); row['activate']=[c,b[:200]]
                c,b=get('/wp-admin/index.php?scan_menu=1',s)
                pages=[x for x in json.loads(b) if x not in base[mode]] if b.startswith('[') else []
                row['pages']=len(pages)
                urls=['/','/wp-admin/post-new.php','/wp-admin/plugins.php']+['/wp-admin/'+x.replace('&amp;','&') for x in pages[:6] if not x.startswith('http')]
                codes=[]
                for u in urls:
                    c,b=get(urllib.parse.quote(u,safe='/?=&%.:-_'),s); codes.append(c)
                row['codes']=codes
                logs=[json.loads(l) for l in open(LOG) if l.strip()]
                row['fatal']=[[l['u'][:120],l['fatal']] for l in logs if l['fatal']]
                errs={}
                for l in logs: errs.update(l['errs'] or {})
                row['warn']={k:v for k,v in list(errs.items())[:12]}
                if 0 in codes: row['timeout']=True; start()
        with open(OUT,'a') as f: f.write(json.dumps(row)+'\n')
        d=S+'/plugins/'+s
        if s!='woocommerce' and os.path.isdir(d): shutil.rmtree(d,ignore_errors=True)
        if row.get('fatal'): print(n,s,p['installs'],row['fatal'][0][1][:160].replace('\n',' '),flush=True)
try: run()
finally: stop()
