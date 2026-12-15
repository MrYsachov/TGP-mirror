import json, re, urllib.request, urllib.parse, socket, time, ipaddress
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone
from html.parser import HTMLParser
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.post=''; self.dates={}
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if 'data-post' in a: self.post=a['data-post']
        if tag=='time' and self.post: self.dates[self.post]=a.get('datetime','')
        if tag=='a':
            u=urllib.parse.urlsplit(a.get('href',''))
            if not ((u.scheme=='tg' and u.netloc=='proxy') or (u.scheme=='https' and u.netloc.lower() in ('t.me','telegram.me') and u.path=='/proxy')): return
            q=urllib.parse.parse_qs(u.query); s=q.get('server',[''])[0]; p=q.get('port',[''])[0]; k=q.get('secret',[''])[0]
            if not re.fullmatch(r'[a-zA-Z0-9.:-]{1,253}',s) or not p.isdigit() or not 1<=int(p)<=65535 or not re.fullmatch(r'[a-zA-Z0-9_+/=-]{1,512}',k): return
            self.links.append(dict(server=s,port=p,secret=k,post=self.post))
root=Path('site'); root.mkdir(exist_ok=True)
f=root/'data.json'; old=json.loads(f.read_text()) if f.exists() else {'items':[],'sources':{}}
items={(x['channel'],x['server'],x['port'],x['secret']):x for x in old['items']}; sources=old.get('sources',{})
for channel in ['ProxyMTProto','mtp4tg']:
    try:
        before=None
        pages=0
        partial=False
        for page in range(8):
            try:
                url='https://t.me/s/'+channel+('?' + urllib.parse.urlencode({'before':before}) if before else '')
                req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(req,timeout=15) as r: body=r.read().decode('utf-8')
                parser=Parser(); parser.feed(body)
                posts=[int(m.group(1)) for m in re.finditer(r'data-post="'+re.escape(channel)+r'/(\d+)"',body,re.I)]
                if not posts: raise ValueError('No posts found')
                for x in parser.links:
                    if x['post'].split('/')[0].lower()!=channel.lower(): continue
                    x['channel']=channel; x['date']=parser.dates.get(x['post'],'')
                    key=(channel,x['server'],x['port'],x['secret'])
                    prev=items.get(key,{})
                    if prev.get('date','')>x['date']: continue
                    items[key]={**prev,**x}
                pages+=1
                next_before=min(posts)
                if before is not None and next_before>=before: break
                if next_before<=1: break
                before=next_before
                if sum(x['channel']==channel for x in items.values())>=500: break
                time.sleep(.4)
            except Exception as e:
                if not pages: raise
                partial=True
                print(channel,e)
                break
        sources[channel]={'ok':True,'updated':datetime.now(timezone.utc).isoformat(),'pages':pages,'partial':partial}
    except Exception as e:
        sources[channel]={'ok':False,'updated':sources.get(channel,{}).get('updated'),'error':str(e)[:200]}
        print(channel,e)

result=[]
for channel in ['ProxyMTProto','mtp4tg']:
    result.extend(sorted((x for x in items.values() if x['channel']==channel),key=lambda x:(x['date'],x['post']),reverse=True)[:500])
result.sort(key=lambda x:x['date'],reverse=True)
def probe(x):
    try:
        addresses=socket.getaddrinfo(x['server'],int(x['port']),type=socket.SOCK_STREAM)
        for family,kind,proto,_,addr in addresses:
            if not ipaddress.ip_address(addr[0]).is_global: continue
            with socket.socket(family,kind,proto) as s:
                s.settimeout(2)
                start=time.monotonic()
                s.connect(addr)
                return round((time.monotonic()-start)*1000)
    except (OSError,ValueError): pass
    return None
pending=[]
for x in result:
    try: age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['checked_at'])).total_seconds()
    except (KeyError,ValueError,TypeError): age=999999
    if age>3600: pending.append(x)
with ThreadPoolExecutor(max_workers=20) as pool:
    for x,ms in zip(pending[:200],pool.map(probe,pending[:200])):
        x['tcp_ms']=ms
        x['checked_at']=datetime.now(timezone.utc).isoformat()

f.write_text(json.dumps({'items':result,'sources':sources},ensure_ascii=False))
