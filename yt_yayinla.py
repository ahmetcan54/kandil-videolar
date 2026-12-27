"""Kandil: yt_kuyruk.json'daki sıradaki videoyu YouTube Shorts olarak yayınlar (GitHub Actions, her akşam).

Kuyruğu Ahmet'in bilgisayarı doldurur (yukle.py --kuyruga ...): video bu deponun release'ine konur,
yt_kuyruk.json'a {etiket, video_url, baslik, aciklama, etiketler, yeni, durum: bekliyor} yazılır.
Günde en fazla bir video; yeni üretilenler eski (geriye dönük) videolardan önce çıkar, pazar günleri
bir eski video araya girer (özel gün videosu yine önce).
Hata olursa TEKRAR DENEMEZ (çift yükleme riski): durum 'hata' olur, Ahmet karar verir.

Gizli değerler: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. Hiçbiri yazdırılmaz.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import requests

TR = timezone(timedelta(hours=3))
KUYRUK = "yt_kuyruk.json"


def kaydet(k):
    with open(KUYRUK, "w", encoding="utf-8") as f:
        json.dump(k, f, ensure_ascii=False, indent=1)
        f.write("\n")


def servis():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    kimlik = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                         token_uri="https://oauth2.googleapis.com/token",
                         client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                         scopes=["https://www.googleapis.com/auth/youtube.upload"])
    kimlik.refresh(Request())
    return build("youtube", "v3", credentials=kimlik, cache_discovery=False)


def main():
    kuru = os.environ.get("KURU", "").lower() == "true"
    with open(KUYRUK, encoding="utf-8") as f:
        k = json.load(f)
    simdi = datetime.now(TR)
    bugun = simdi.date().isoformat()
    zamanlanmis = os.environ.get("OLAY") == "schedule"
    if zamanlanmis and not 18 <= simdi.hour <= 23:
        print(f"{simdi:%H:%M} TR: yayın saatleri (18:00-23:59) dışında, yayın yok.")
        return 0
    videolar = k.setdefault("videolar", [])
    if k.get("duraklat"):
        print(f"Yayın duraklatıldı: {k.get('duraklat_nedeni', '')}.")
        return 0
    if zamanlanmis and any(v.get("durum") == "yuklendi" and str(v.get("zaman", "")).startswith(bugun)
                           for v in videolar):
        print(f"{bugun}: bugün zaten bir video yüklendi.")
        return 0
    # Özel gün videosu (ör. Miraç Kandili, 2026-12-24): `gun` gelmeden yüklenmez, gelince sıranın önüne geçer.
    # Pazar (2026-12-26, Ahmet: "haftada bir eski videoyu araya al"): o gün geriye dönük (yeni=False) video
    # yeni videodan önce çıkar; özel gün videosu yine en önde. Eski kalmadıysa her zamanki gibi yeni video.
    pazar = simdi.weekday() == 6
    aday = sorted((v for v in videolar if v.get("durum") == "bekliyor" and v.get("gun", "") <= bugun),
                  key=lambda v: (not v.get("gun"), v.get("gun", ""),
                                 bool(v.get("yeni")) if pazar else not v.get("yeni"), v.get("sira", 0)))
    if not aday:
        print(f"{bugun}: yüklenecek video yok.")
        return 0
    v = aday[0]
    print(f"Sıradaki: {v['etiket']} ({'yeni' if v.get('yeni') else 'geriye dönük'})")
    if not all(os.environ.get(a) for a in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        print("HATA: YT_* gizli değerleri yok.")
        return 1
    try:
        yt = servis()
        k["erisim"] = {"durum": "acik", "zaman": simdi.isoformat(timespec="minutes")}
    except Exception as e:  # yetki iptali vb.: videoya dokunma
        k["erisim"] = {"durum": "kapali", "zaman": simdi.isoformat(timespec="minutes"), "hata": type(e).__name__}
        print(f"YouTube yetkisi alınamadı ({type(e).__name__}); video değişmedi. Çözüm: python yukle.py --giris ve YT_REFRESH_TOKEN'ı yenile.")
        kaydet(k)
        return 0
    if kuru:
        print("[kuru] yetki açık; yüklenmedi.")
        kaydet(k)
        return 0
    try:
        from googleapiclient.http import MediaFileUpload
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "video.mp4")
            with requests.get(v["video_url"], stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(yol, "wb") as f:
                    for parca in r.iter_content(1 << 20):
                        f.write(parca)
            istek = yt.videos().insert(part="snippet,status", body={
                "snippet": {"title": v["baslik"][:100], "description": v.get("aciklama", "")[:4900],
                            "tags": v.get("etiketler", [])[:15], "categoryId": str(v.get("kategori_id", 27)),
                            "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": bool(v.get("made_for_kids", False)),
                           "containsSyntheticMedia": bool(v.get("containsSyntheticMedia", False))}},
                media_body=MediaFileUpload(yol, chunksize=4 * 1024 * 1024, resumable=True))
            yanit = None
            while yanit is None:
                _, yanit = istek.next_chunk()
        vid = yanit["id"]
        v.update({"durum": "yuklendi", "video_id": vid, "link": f"https://youtube.com/shorts/{vid}",
                  "zaman": datetime.now(TR).isoformat(timespec="minutes")})
        print(f"Yüklendi: {v['link']}")
        kod = 0
        if v.get("kapak_url"):  # kapak denemesi (2026-12-27): başarısızlığı yüklemeyi bozmaz
            try:
                with tempfile.TemporaryDirectory() as d:
                    kyol = os.path.join(d, "kapak.jpg")
                    with requests.get(v["kapak_url"], timeout=60) as r:
                        r.raise_for_status()
                        with open(kyol, "wb") as f:
                            f.write(r.content)
                    yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(kyol, mimetype="image/jpeg")).execute()
                v["kapak"] = "tamam"
                print("Kapak yüklendi.")
            except Exception as e:  # noqa: BLE001
                v["kapak"] = f"hata: {type(e).__name__}: {str(e)[:160]}"
                print(f"Kapak yüklenemedi: {v['kapak']}")
    except Exception as e:
        v.update({"durum": "hata", "hata": f"{type(e).__name__}: {str(e)[:200]}",
                  "zaman": datetime.now(TR).isoformat(timespec="minutes")})
        print(f"HATA (tekrar denenmedi): {v['hata']}")
        kod = 1
    kaydet(k)
    return kod


if __name__ == "__main__":
    sys.exit(main())
