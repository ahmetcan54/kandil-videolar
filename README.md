# kandil-videolar

[@kandil.kissalar](https://www.instagram.com/kandil.kissalar/) Reels dosyaları. Kaynaklı kıssa videoları.

- Videolar **release** olarak durur; Instagram `video_url` ile buradan indirir.
- `kuyruk.json`: yayın sırası. Gece üretimi (Ahmet'in bilgisayarı) ekler, `.github/workflows/yayin.yml`
  her gün 19:00 (TR) sıradakini Instagram'a yayınlar ve sonucu buraya yazar.

## YouTube

- `yt_kuyruk.json`: YouTube sırası (Ahmet'in bilgisayarı `yukle.py --kuyruga` ile ekler).
  `.github/workflows/youtube.yml` her akşam (TR ~20:00) sıradakini YouTube Shorts olarak yükler.
  Yeni üretilen videolar eski (geriye dönük) videolardan önce çıkar. Gizli değerler: `YT_CLIENT_ID`,
  `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
