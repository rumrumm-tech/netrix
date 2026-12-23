# apt deposu

Depo tamamen GitHub Releases üzerinde durur. `.github/workflows/apt.yml`, her sürümden sonra son
`.deb` için imzalı dizini üretir ve `apt` etiketli sürüme yükler; `.deb` kendi sürümünde kalır.
`.deb` paketi `/etc/apt/sources.list.d/netrix.sources` dosyasını da kurar (dizin yayınlandıktan
sonra derlenen sürümlerde), böylece paketi elle kuran kişi de güncellemeleri apt ile alır.

## İmza anahtarı (bir kez)

Linux'ta anahtarı oluşturun ve gizli kısmını bir dosyaya yazın:

```bash
export GNUPGHOME="$(mktemp -d)"   # yalnızca yeni anahtar dışa aktarılsın
gpg --batch --passphrase '' --quick-gen-key "Netrix apt repository" ed25519 sign never
gpg --armor --export-secret-keys "=Netrix apt repository" > ~/netrix-apt-gizli.asc
```

Dosyanın tüm içeriğini GitHub'da **Settings → Secrets and variables → Actions → New repository
secret** altında `APT_SIGNING_KEY` adıyla kaydedin. Dosyayı depoya eklemeyin, kimseyle
paylaşmayın; güvenli bir yerde yedekleyin. Anahtar kaybolursa ya da değişirse mevcut kullanıcılar
`netrix.sources` dosyasını yeniden indirmek zorunda kalır.

Gizli kısım bir yerde görünürse yeni anahtar oluşturun ve eskisinin parmak izini
`tools/apt_repo.py` içindeki `RETIRED_KEYS` listesine ekleyin.

Ardından **Actions → Apt repository → Run workflow** ile depoyu yayınlayın.
