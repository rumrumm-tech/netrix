Bu bir Netrix sürümü değil, Debian/Ubuntu için apt deposunun dizin dosyalarıdır; her sürümde
kendiliğinden güncellenir. Silmeyin. Depoyu eklemek için bir kez:

```
sudo wget -O /etc/apt/sources.list.d/netrix.sources https://github.com/rumrumm-tech/netrix/releases/download/apt/netrix.sources
sudo apt update
sudo apt install netrix
```

Index files of the Netrix apt repository, updated automatically on every release. Do not delete.
