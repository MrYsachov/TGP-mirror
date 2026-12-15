import asyncio, os, json, re, base64, socket, ipaddress
from datetime import datetime, timezone
from pathlib import Path

async def main():
    if not all(os.environ.get(k) for k in ('TG_API_ID','TG_API_HASH','TG_SESSION')):
        print('Optional configuration missing; skipping')
        return
    from telethon import TelegramClient, functions, types, connection
    from telethon.sessions import StringSession
    from telethon.errors import FloodWaitError
    path=Path('site/data.json')
    data=json.loads(path.read_text())
    checked=0
    for x in data['items']:
        if checked>=5: break
        if x.get('tcp_ms') is None: continue
        try:
            if (datetime.now(timezone.utc)-datetime.fromisoformat(x['promo_checked_at'])).total_seconds()<21600: continue
        except (KeyError, ValueError, TypeError): pass
        secret=x['secret']
        try:
            raw=bytes.fromhex(secret) if re.fullmatch(r'[0-9a-fA-F]+',secret) and len(secret)%2==0 else base64.urlsafe_b64decode(secret+'='*(-len(secret)%4))
        except ValueError: continue
        if len(raw)==16: cls=connection.ConnectionTcpMTProxyAbridged
        elif len(raw)==17 and raw[0]==0xdd: cls=connection.ConnectionTcpMTProxyRandomizedIntermediate
        else: continue
        checked+=1
        x['promo_checked_at']=datetime.now(timezone.utc).isoformat()
        x['promo_status']='unknown'
        client=None
        try:
            addresses=await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(x['server'],int(x['port']),type=socket.SOCK_STREAM),5)
            ip=next((a[4][0] for a in addresses if ipaddress.ip_address(a[4][0]).is_global),None)
            if not ip: continue
            client=TelegramClient(StringSession(os.environ['TG_SESSION']),int(os.environ['TG_API_ID']),os.environ['TG_API_HASH'],connection=cls,proxy=(ip,int(x['port']),raw.hex()),timeout=5,connection_retries=0,request_retries=0,auto_reconnect=False,flood_sleep_threshold=0)
            await asyncio.wait_for(client.connect(),10)
            if not await asyncio.wait_for(client.is_user_authorized(),5): break
            response=await asyncio.wait_for(client(functions.help.GetPromoDataRequest()),8)
            if isinstance(response,types.help.PromoDataEmpty): x['promo_status']='none'
            elif isinstance(response,types.help.PromoData): x['promo_status']='yes' if response.proxy else 'none'
        except FloodWaitError:
            break
        except Exception:
            pass
        finally:
            if client:
                try: await asyncio.wait_for(client.disconnect(),5)
                except Exception: pass
        await asyncio.sleep(2)
    path.write_text(json.dumps(data,ensure_ascii=False))
    print('Completed optional checks:',checked)

if __name__=='__main__':
    asyncio.run(main())
