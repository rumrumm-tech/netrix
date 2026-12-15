# Netrix

**Design. Connect. Configure.**

Netrix, ağ topolojisi tasarlama, analiz etme ve Cisco IOS yapılandırması üretme için açık kaynaklı
bir masaüstü uygulamasıdır (Windows ve Linux). Netrix is an open-source desktop application for
designing and analysing network topologies and generating Cisco IOS configurations.

> **Durum / Status:** geliştirme aşamasında (M0, altyapı). Henüz kullanıma hazır değildir.
> Pre-alpha; not ready for use.

## Windows'ta deneme / Try it on Windows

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
```

Mimari kararlar için `docs/adr/` klasörüne bakın. See `docs/adr/` for architecture decisions.

## Yasal not / Legal

Netrix MIT lisansı ile dağıtılır. Netrix'in Cisco Systems ile bir bağlantısı yoktur; Cisco ve
Packet Tracer, Cisco Systems, Inc.'in ticari markalarıdır. Netrix is not affiliated with Cisco
Systems, Inc. Cisco and Packet Tracer are trademarks of Cisco Systems, Inc.
