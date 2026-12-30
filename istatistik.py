"""Sayfanin herkese acik sayilarini okur (takipci, begeni, yorum, izlenme). Hicbir sey paylasmaz veya degistirmez.
Kayitlar herkese acik: erisim, kaydetme gibi yalnizca hesap sahibinin gordugu sayilar ve yorum icerikleri yazilmaz."""
from yayinla import istek, Hata, IG_ID, anahtar_kontrol

anahtar_kontrol()
h = istek(f'{IG_ID}?fields=followers_count,follows_count,media_count,biography,name')
print('HESAP', h.get('name'), '|', h.get('followers_count'), 'takipci |', h.get('follows_count'), 'takip |', h.get('media_count'), 'gonderi')
print('BIO', repr(h.get('biography')))
yol, n = f'{IG_ID}/media?fields=id,timestamp,media_type,media_product_type,like_count,comments_count,caption&limit=50', 0
while yol and n < 200:
    d = istek(yol)
    for m in d.get('data', []):
        n += 1
        iz = ''
        if m.get('media_product_type') == 'REELS':
            try:
                iz = istek(f"{m['id']}/insights?metric=views")['data'][0]['values'][0]['value']
            except (Hata, KeyError, IndexError):
                iz = '?'
        print('|'.join(str(x) for x in (m['timestamp'][:16], m.get('media_product_type'), m.get('media_type'), iz, m.get('like_count'), m.get('comments_count'), ' '.join((m.get('caption') or '').split())[:110])))
    # sonraki sayfa adresinde anahtar olabilir: adres yazdirilmaz, yalnizca imlec kullanilir
    c = d.get('paging', {}).get('cursors', {}).get('after') if d.get('paging', {}).get('next') else None
    yol = f'{IG_ID}/media?fields=id,timestamp,media_type,media_product_type,like_count,comments_count,caption&limit=50&after={c}' if c else None
