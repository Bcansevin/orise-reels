"""Orise reels yayinlayici. takvim.json'daki onayli ve saati gelmis reelsleri paylasir.
Anahtar yalnizca IG_TOKEN ortam degiskeninden okunur, hicbir yere yazilmaz."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = os.environ.get('IG_API', 'https://graph.facebook.com/v27.0')
UPLOAD = os.environ.get('IG_UPLOAD', 'https://rupload.facebook.com/ig-api-upload')
IG_ID = os.environ.get('IG_ID', '17841474739492869')   # @oriserunningclub
TOKEN = os.environ.get('IG_TOKEN', '').strip()
BEKLE = float(os.environ.get('BEKLE', '15'))
TZ = ZoneInfo('Europe/Istanbul')
GEC = timedelta(hours=3)   # bundan fazla gecikmisse kendiliginden paylasmaz
KAYIT = 'yayinlananlar.json'


class Hata(Exception):
    pass


def istek(yol, veri=None, basliklar=None, ham=None):
    url = yol if yol.startswith('http') else f'{API}/{yol}'
    data = ham if ham is not None else (urllib.parse.urlencode(veri).encode() if veri is not None else None)
    r = urllib.request.Request(url, data=data, headers={'Authorization': f'Bearer {TOKEN}', **(basliklar or {})})
    try:
        with urllib.request.urlopen(r, timeout=300) as c:
            return json.load(c)
    except urllib.error.HTTPError as e:
        try:
            m = json.load(e).get('error', {})
            m = f"{m.get('message')} (kod {m.get('code')}/{m.get('error_subcode')})"
        except Exception:
            m = 'okunamayan yanit'
        raise Hata(f'Meta hatasi {e.code}: {m}') from None


def oku(ad, bos):
    return json.load(open(ad, encoding='utf-8')) if os.path.exists(ad) else bos


def hazir_mi(kap):
    for _ in range(40):
        d = istek(f'{kap}?fields=status_code,status')
        if d.get('status_code') == 'FINISHED':
            return True
        if d.get('status_code') in ('ERROR', 'EXPIRED'):
            print('  video islenemedi:', d.get('status'))
            return False
        time.sleep(BEKLE)
    return False


def hikaye_kapsayici(g):
    depo = os.environ.get('GITHUB_REPOSITORY', 'Bcansevin/orise-reels')
    adres = f"https://raw.githubusercontent.com/{depo}/{os.environ.get('GITHUB_SHA', 'main')}/{urllib.parse.quote(g['dosya'])}"
    k = istek(f'{IG_ID}/media', {'media_type': 'STORIES', 'image_url': adres})['id']
    if not hazir_mi(k):
        raise Hata('hikaye hazirlanamadi')
    return k


def kapsayici(g):
    ortak = {'media_type': 'REELS', 'caption': g['aciklama'], 'share_to_feed': 'true', 'thumb_offset': str(g.get('kapak_ms', 0))}
    if g.get('ses_id'):   # Instagram ses kutuphanesinden sarki, bastan calar
        ortak['audio_configuration'] = json.dumps({'audio_id': str(g['ses_id']), 'audio_volume': 100, 'video_volume': 0})
    depo = os.environ.get('GITHUB_REPOSITORY')
    if depo:   # 1. yol: Meta videoyu herkese acik depodan ceker
        adres = f"https://raw.githubusercontent.com/{depo}/{os.environ.get('GITHUB_SHA', 'main')}/{urllib.parse.quote(g['dosya'])}"
        try:
            k = istek(f'{IG_ID}/media', {**ortak, 'video_url': adres})['id']
            if hazir_mi(k):
                return k
        except Hata as e:
            print('  ', e)
        print('  dogrudan yukleme deneniyor')
    k = istek(f'{IG_ID}/media', {**ortak, 'upload_type': 'resumable'})['id']   # 2. yol: dosyayi dogrudan yolla
    v = open(g['dosya'], 'rb').read()
    istek(f'{UPLOAD}/{k}', ham=v, basliklar={'Authorization': f'OAuth {TOKEN}', 'offset': '0', 'file_size': str(len(v)), 'Content-Type': 'application/octet-stream'})
    if not hazir_mi(k):
        raise Hata('video iki yolla da hazirlanamadi')
    return k


def zaten_var(g):
    """Ayni aciklamayla paylasilmis mi? Cift paylasimi onler."""
    son = istek(f'{IG_ID}/media?fields=id,caption&limit=15').get('data', [])
    return next((m['id'] for m in son if (m.get('caption') or '').strip() == g['aciklama'].strip()), None)


def anahtar_kontrol():
    if not TOKEN:
        sys.exit('IG_TOKEN yok: GitHub deposunda Settings > Secrets and variables > Actions altina ekle.')


def main():
    if sys.argv[1:] == ['test']:
        anahtar_kontrol()
        h = istek(f'{IG_ID}?fields=username')
        istek(f'{IG_ID}/content_publishing_limit?fields=quota_usage')
        print(f"BAGLANTI TAMAM: @{h['username']}. Hicbir sey paylasilmadi.")
        return
    kayit, sorun, simdi = oku(KAYIT, {}), False, datetime.now(TZ)
    for g in oku('takvim.json', []):
        saat = datetime.strptime(g['saat'], '%Y-%m-%d %H:%M').replace(tzinfo=TZ)
        if g['id'] in kayit or g.get('onay') is not True or saat > simdi:
            print(f"{g['id']}: {'paylasildi' if g['id'] in kayit else 'onay bekliyor' if g.get('onay') is not True else 'saati bekleniyor'} ({g['saat']})")
            continue
        gec = timedelta(hours=5) if g.get('tur') == 'hikaye' else GEC
        if simdi - saat > gec:
            print(f"{g['id']}: saati {gec} den fazla gecmis, paylasilmadi. takvim.json'da saati guncelle.")
            sorun = sorun or g.get('tur') != 'hikaye'
            continue
        anahtar_kontrol()
        hikaye, gonderildi = g.get('tur') == 'hikaye', False
        try:
            m = None if hikaye else zaten_var(g)
            if hikaye:   # hikayede aciklama yok: yayin istegi yalnizca bir kez atilir
                k = hikaye_kapsayici(g)
                gonderildi = True
                m = istek(f'{IG_ID}/media_publish', {'creation_id': k})['id']
            elif not m:
                k = kapsayici(g)
                m = zaten_var(g) or istek(f'{IG_ID}/media_publish', {'creation_id': k})['id']
            kayit[g['id']] = {'medya': m, 'zaman': datetime.now(TZ).isoformat(timespec='seconds')}
            json.dump(kayit, open(KAYIT, 'w', encoding='utf-8'), indent=1)
            print(f"{g['id']}: PAYLASILDI")
        except (Hata, OSError, KeyError) as e:
            print(f"{g['id']}: {e}")
            sorun = True
            if gonderildi:   # sonuc belirsiz: cift paylasim olmasin diye bir daha denenmez
                kayit[g['id']] = {'medya': 'belirsiz', 'zaman': datetime.now(TZ).isoformat(timespec='seconds')}
                json.dump(kayit, open(KAYIT, 'w', encoding='utf-8'), indent=1)
    sys.exit(1 if sorun else 0)


if __name__ == '__main__':
    main()
