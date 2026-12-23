# Netrix

**Design. Connect. Configure.**

Netrix, ağ topolojisi tasarlama, analiz etme ve Cisco IOS yapılandırması üretme için açık kaynaklı
bir masaüstü uygulamasıdır (Windows ve Linux). Netrix is an open-source desktop application for
designing and analysing network topologies and generating Cisco IOS configurations.

> **Durum / Status:** v1.1. Tasarım, doğrulama, CLI üretimi, VLAN, yönlendirme, DHCP, NAT, ACL ve HSRP benzetimi,
> içe/dışa aktarma ve görüntüden topoloji tanıma çalışıyor.
> v1.1: design, validation, CLI generation, VLANs, simulation of routing, DHCP, NAT, ACLs and
> HSRP, import/export and
> topology recognition from images.

## İndirme / Download

[**Releases**](https://github.com/rumrumm-tech/netrix/releases) sayfasından:

- **Windows:** `Netrix-<sürüm>-setup.exe` (kurulum) ya da `Netrix-<sürüm>-windows-x64.zip`
  (kurulumsuz, zip'i açıp `netrix.exe`'yi çalıştırın).
- **Linux (Ubuntu 22.04+ / Debian 12+):** aşağıdaki apt deposu (önerilir) ya da
  `netrix_<sürüm>_amd64.deb` → `sudo apt install ./netrix_*.deb`
- **Linux (diğer):** `Netrix-<sürüm>-linux-x64.zip` → açıp `netrix` dosyasını çalıştırın.

`SHA256SUMS` dosyası ile indirdiğiniz dosyayı doğrulayabilirsiniz. The Releases page has a
Windows installer, a portable Windows zip, a Debian package and a Linux zip.

### apt deposu / apt repository

Bir kez ekleyin / add it once:

```bash
sudo wget -O /etc/apt/sources.list.d/netrix.sources https://github.com/rumrumm-tech/netrix/releases/download/apt/netrix.sources
sudo apt update
sudo apt install netrix
```

Sonraki sürümler sistem güncellemeleriyle gelir / later versions arrive with system updates:
`sudo apt update && sudo apt upgrade`.

## Özellikler / Features

- Sürükle-bırak topoloji tasarımı, otomatik kablo seçimi (düz/çapraz/seri DCE-DTE)
- Gerçek zamanlı doğrulama: IP çakışması, alt ağ hataları, ağ geçidi, VLAN/trunk, OSPF sorunları
- Cisco IOS 15 CLI üretimi (Eğitim modunda Türkçe açıklamalı)
- VLAN, trunk, router-on-a-stick, Katman 3 switch (SVI), statik rota ve OSPF
- DHCP sunucusu ve istemcisi (`ip helper-address` dahil), standart/genişletilmiş ACL, NAT/PAT ve
  HSRP: ayar penceresi, CLI, uyarılar ve benzetim. Ping, paketi hangi ACL kuralının engellediğini
  ve NAT çevirisini gösterir; TCP/UDP portu da denenebilir. Servis durumu: F8
- Otomatik kayıt: program beklenmedik biçimde kapanırsa kaydedilmemiş çalışma sonraki açılışta
  geri getirilir
- Yönlendirme tablosu (F7), ping benzetimi ve erişim matrisi
- İçe aktarma: `show running-config` çıktısından cihaz oluşturma/güncelleme (dosyadan ya da
  yapıştırarak, birden çok cihaz tek seferde); model, arayüz adlarından tanınır. Packet
  Tracer topolojileri bu yolla aktarılır (Yardım → Packet Tracer'dan Aktarma); şifreli `.pkt`
  dosyaları bilinçli olarak okunmaz.
- Görüntüden topoloji: ekran görüntüsü ya da çizimdeki cihaz adlarını (Router0, SW1, PC2…) ve
  bağlantı çizgilerini tanır; sonucu eklemeden önce gözden geçirirsiniz. Tamamen çevrimdışı ve
  ücretsizdir (RapidOCR + ONNX Runtime + OpenCV); `netrix --recognize resim.png` komut satırında
  da çalışır
- Dışa aktarma: PNG/SVG topoloji görüntüsü, yapılandırma paketi (ZIP), HTML/PDF rapor,
  CSV adres tablosu
- Türkçe ve İngilizce arayüz

Netrix ürettiği komutları hiçbir cihaza göndermez; yapılandırmaları kendiniz inceleyip
uygularsınız. Netrix never sends commands to devices.

## Geliştirme sürümü / Development builds

Her gönderimden sonra GitHub Actions bir Windows sürümü üretir: **Actions** sekmesinde son
**CI** çalışmasını açın, **Artifacts** bölümünden `Netrix-Windows` dosyasını indirin, zip'i
açın ve `netrix.exe` dosyasını çalıştırın. Kurulum gerekmez.

Every push builds a Windows version: open the latest **CI** run under **Actions**, download
`Netrix-Windows` from **Artifacts**, unzip it and run `netrix.exe`. No installation needed.

## Geliştirme / Development

Gereksinim: Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m netrix          # uygulamayı başlat / run the app
.venv/bin/pytest                    # testler / tests
.venv/bin/ruff check src tests      # lint
.venv/bin/mypy                      # tip denetimi / type check
.venv/bin/lint-imports              # katman kuralları / layer rules
python tools/i18n.py                # çevirileri güncelle ve derle / update + compile translations
python tools/build.py               # PyInstaller paketi / PyInstaller bundle
# görüntü tanıma (isteğe bağlı) / image recognition (optional):
.venv/bin/pip install -r requirements-vision.txt
.venv/bin/pip install --no-deps rapidocr-onnxruntime==1.4.4
```

Mimari kararlar için `docs/adr/` klasörüne bakın. See `docs/adr/` for architecture decisions.

## Yasal not / Legal

Netrix MIT lisansı ile dağıtılır. Netrix'in Cisco Systems ile bir bağlantısı yoktur; Cisco ve
Packet Tracer, Cisco Systems, Inc.'in ticari markalarıdır. Netrix is not affiliated with Cisco
Systems, Inc. Cisco and Packet Tracer are trademarks of Cisco Systems, Inc.
