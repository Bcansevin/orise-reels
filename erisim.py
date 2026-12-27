"""Yorum ve mesaj erisimini dener. Kayitlar herkese acik oldugu icin yalnizca sayi yazar, icerik ve isim yazmaz."""
from yayinla import istek, Hata, IG_ID, anahtar_kontrol

anahtar_kontrol()


def dene(ad, f):
    try:
        print(f'{ad}: {f()}')
    except Hata as e:
        print(f'{ad}: ERISIM YOK, {e}')


def yorumlar():
    d = istek(f'{IG_ID}/media?fields=comments_count&limit=10')['data']
    okunan = sum(len(istek(f"{m['id']}/comments?fields=id&limit=50").get('data', [])) for m in d if m.get('comments_count'))
    return f"son {len(d)} gonderide {sum(m.get('comments_count', 0) for m in d)} yorum, API {okunan} tanesini gosteriyor"


dene('Yorumlar', yorumlar)
dene('Mesajlar', lambda: f"{len(istek(f'{IG_ID}/conversations?platform=instagram&fields=id&limit=20').get('data', []))} konusma gorunuyor")
