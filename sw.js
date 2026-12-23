// 네트워크 우선, 오프라인일 때만 저장본 사용
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
e.respondWith(fetch(r).then(res=>{if(res.ok){const c=res.clone();caches.open('phs-v1').then(k=>k.put(r,c))}return res}).catch(()=>caches.match(r)))});
