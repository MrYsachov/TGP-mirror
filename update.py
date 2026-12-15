import json, re, urllib.request, urllib.parse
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
items={(x['server'],x['port'],x['secret']):x for x in old['items']}; sources=old.get('sources',{})
for channel in ['ProxyMTProto','mtp4tg']:
    try:
        req=urllib.request.Request('https://t.me/s/'+channel,headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req,timeout=30) as r: body=r.read().decode('utf-8')
        parser=Parser(); parser.feed(body)
        if not parser.links: raise ValueError('No proxy links found')
        for x in parser.links:
            x['channel']=channel; x['date']=parser.dates.get(x['post'],''); items[(x['server'],x['port'],x['secret'])]=x
        sources[channel]={'ok':True,'updated':datetime.now(timezone.utc).isoformat()}
    except Exception as e:
        sources[channel]={'ok':False,'updated':sources.get(channel,{}).get('updated'),'error':str(e)[:200]}
        print(channel,e)
result=sorted(items.values(),key=lambda x:(x['date'],x['post']),reverse=True)[:300]
f.write_text(json.dumps({'items':result,'sources':sources},ensure_ascii=False))
