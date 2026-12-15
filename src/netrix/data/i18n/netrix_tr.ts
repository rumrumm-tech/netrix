<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="tr_TR">
<context>
    <name>Analysis</name>
    <message>
        <location filename="../../gui/analysis_text.py" line="16"/>
        <source>Routing table of %1</source>
        <translation>%1 yönlendirme tablosu</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="19"/>
        <source>Codes: C - connected, L - local, S - static, O - OSPF, IA - OSPF inter area, E2 - OSPF external, * - candidate default</source>
        <translation>Kodlar: C - doğrudan bağlı, L - yerel, S - statik, O - OSPF, IA - OSPF alanlar arası, E2 - OSPF harici, * - varsayılan rota adayı</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="36"/>
        <source>(no routes: the device has no enabled, connected interface with an IP address)</source>
        <translation>(rota yok: cihazın IP adresli, açık ve bağlı bir arayüzü yok)</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="65"/>
        <source>%1 has no route to %2.</source>
        <translation>%1 cihazında %2 için rota yok.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="66"/>
        <source>%1 cannot find %2 on its network (no device answers ARP: wrong VLAN, cable or address).</source>
        <translation>%1, kendi ağında %2 adresini bulamıyor (ARP&apos;ye cevap veren yok: VLAN, kablo ya da adres hatalı).</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="71"/>
        <source>%1 cannot reach the next hop %2.</source>
        <translation>%1, sonraki atlama %2 adresine ulaşamıyor.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="74"/>
        <source>Routing loop: the packet came back to %1.</source>
        <translation>Yönlendirme döngüsü: paket yeniden %1 cihazına döndü.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="75"/>
        <source>%1 is not a router and does not forward packets.</source>
        <translation>%1 bir router değil, paketleri iletmez.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="78"/>
        <source>Too many hops (TTL exceeded) at %1.</source>
        <translation>Çok fazla atlama (TTL aşıldı): %1.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="103"/>
        <source>SUCCESS</source>
        <translation>BAŞARILI</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="105"/>
        <source>FAILED on the way back</source>
        <translation>dönüşte BAŞARISIZ</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="107"/>
        <source>FAILED</source>
        <translation>BAŞARISIZ</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="111"/>
        <source>Path there:</source>
        <translation>Gidiş yolu:</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="120"/>
        <source>Path back:</source>
        <translation>Dönüş yolu:</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="127"/>
        <source>Simulation of converged routing; it does not model ACLs, NAT, timers or Packet Tracer&apos;s own behaviour.</source>
        <translation>Yakınsamış yönlendirmenin benzetimidir; ACL, NAT, zamanlayıcılar ve Packet Tracer&apos;a özgü davranışlar hesaba katılmaz.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="140"/>
        <source>Reachability between end devices (✓ ping works, ✗ it fails)</source>
        <translation>Uç cihazlar arası erişim (✓ ping çalışıyor, ✗ çalışmıyor)</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="172"/>
        <source>%1 of %2 pings work.</source>
        <translation>%2 pingden %1 tanesi çalışıyor.</translation>
    </message>
    <message>
        <location filename="../../gui/analysis_text.py" line="177"/>
        <source>First problems:</source>
        <translation>İlk sorunlar:</translation>
    </message>
</context>
<context>
    <name>CliImportDialog</name>
    <message>
        <location filename="../../gui/dialogs/cli_import.py" line="23"/>
        <source>Import Running Configuration</source>
        <translation>Running-config İçe Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/cli_import.py" line="26"/>
        <source>Paste “show running-config” output. A device with the same hostname is updated; otherwise a new device is added.</source>
        <translation>“show running-config” çıktısını yapıştırın. Aynı cihaz adına sahip cihaz güncellenir; yoksa yeni bir cihaz eklenir.</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/cli_import.py" line="35"/>
        <source>Recognize automatically</source>
        <translation>Otomatik tanı</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/cli_import.py" line="44"/>
        <source>Model of a new device</source>
        <translation>Yeni cihazın modeli</translation>
    </message>
</context>
<context>
    <name>ConfigNotes</name>
    <message>
        <location filename="../../gui/explain.py" line="308"/>
        <source>{hostname}: generated by Netrix. Review before pasting into the device.</source>
        <translation>{hostname}: Netrix tarafından üretildi. Cihaza yapıştırmadan önce gözden geçirin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="311"/>
        <source>Device name shown in the prompt.</source>
        <translation>Komut isteminde görünen cihaz adı.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="312"/>
        <source>Do not treat mistyped commands as host names (avoids long waits).</source>
        <translation>Yanlış yazılan komutları alan adı olarak çözmeye çalışma (uzun beklemeleri önler).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="315"/>
        <source>Static routes: network, mask and next hop or exit interface.</source>
        <translation>Statik rotalar: ağ, maske ve sonraki atlama ya da çıkış arayüzü.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="318"/>
        <source>Save with: copy running-config startup-config</source>
        <translation>Kalıcı kaydetmek için: copy running-config startup-config</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="321"/>
        <source>Sub-interface for VLAN {vlan} (router-on-a-stick).</source>
        <translation>VLAN {vlan} için alt arayüz (router-on-a-stick).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="324"/>
        <source>This is the DCE end of the serial cable, so it sets the clock rate ({rate} bit/s).</source>
        <translation>Seri kablonun DCE ucu burası, bu yüzden saat hızını ayarlar ({rate} bit/sn).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="328"/>
        <source>Router interfaces are shut down by default.</source>
        <translation>Router arayüzleri varsayılan olarak kapalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="331"/>
        <source>VLAN list of the project.</source>
        <translation>Projenin VLAN listesi.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="332"/>
        <source>Turns on routing between VLANs on this layer 3 switch.</source>
        <translation>Bu katman 3 switch üzerinde VLAN&apos;lar arası yönlendirmeyi açar.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="335"/>
        <source>Access port: carries only VLAN {vlan}.</source>
        <translation>Erişim portu: yalnızca VLAN {vlan} trafiğini taşır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="338"/>
        <source>This switch (IOS 12.2) needs the trunk encapsulation set before trunk mode.</source>
        <translation>Bu switch (IOS 12.2) trunk moduna geçmeden önce trunk kapsüllemesinin ayarlanmasını ister.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="342"/>
        <source>Trunk port: carries many VLANs with 802.1Q tags.</source>
        <translation>Trunk portu: birden çok VLAN&apos;ı 802.1Q etiketleriyle taşır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="345"/>
        <source>Management address of the switch (VLAN interface).</source>
        <translation>Switch&apos;in yönetim adresi (VLAN arayüzü).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="348"/>
        <source>Gateway the switch uses for its own management traffic.</source>
        <translation>Switch&apos;in kendi yönetim trafiği için kullandığı ağ geçidi.</translation>
    </message>
</context>
<context>
    <name>DeviceLibraryPanel</name>
    <message>
        <location filename="../../gui/panels/library.py" line="62"/>
        <source>Routers</source>
        <translation>Yönlendiriciler</translation>
    </message>
    <message>
        <location filename="../../gui/panels/library.py" line="63"/>
        <source>Switches</source>
        <translation>Anahtarlar</translation>
    </message>
    <message>
        <location filename="../../gui/panels/library.py" line="64"/>
        <source>End Devices</source>
        <translation>Uç Cihazlar</translation>
    </message>
    <message>
        <location filename="../../gui/panels/library.py" line="65"/>
        <source>Servers</source>
        <translation>Sunucular</translation>
    </message>
    <message>
        <location filename="../../gui/panels/library.py" line="66"/>
        <source>Wireless Devices</source>
        <translation>Kablosuz Cihazlar</translation>
    </message>
</context>
<context>
    <name>ExportTexts</name>
    <message>
        <location filename="../../gui/export.py" line="148"/>
        <source>Topology</source>
        <translation>Topoloji</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="148"/>
        <source>Findings</source>
        <translation>Bulgular</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="149"/>
        <source>Severity</source>
        <translation>Önem</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="149"/>
        <location filename="../../gui/export.py" line="169"/>
        <source>Device</source>
        <translation>Cihaz</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="150"/>
        <location filename="../../gui/export.py" line="169"/>
        <source>Interface</source>
        <translation>Arayüz</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="150"/>
        <source>Problem</source>
        <translation>Sorun</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="151"/>
        <source>Suggestion</source>
        <translation>Öneri</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="152"/>
        <source>No problems were found.</source>
        <translation>Hiç sorun bulunmadı.</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="153"/>
        <source>Devices</source>
        <translation>Cihazlar</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="153"/>
        <source>Hostname</source>
        <translation>Cihaz adı</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="154"/>
        <location filename="../../gui/export.py" line="169"/>
        <source>Model</source>
        <translation>Model</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="154"/>
        <source>Software</source>
        <translation>Yazılım</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="155"/>
        <source>Interfaces</source>
        <translation>Arayüzler</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="155"/>
        <source>Links</source>
        <translation>Bağlantılar</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="156"/>
        <source>Addressing</source>
        <translation>Adresleme</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="156"/>
        <location filename="../../gui/export.py" line="169"/>
        <source>Address</source>
        <translation>Adres</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="157"/>
        <location filename="../../gui/export.py" line="170"/>
        <source>Subnet mask</source>
        <translation>Alt ağ maskesi</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="157"/>
        <location filename="../../gui/export.py" line="170"/>
        <source>VLAN / role</source>
        <translation>VLAN / görev</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="158"/>
        <location filename="../../gui/export.py" line="171"/>
        <source>State</source>
        <translation>Durum</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="158"/>
        <location filename="../../gui/export.py" line="171"/>
        <source>Connected to</source>
        <translation>Bağlı olduğu</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="159"/>
        <location filename="../../gui/export.py" line="171"/>
        <source>Description</source>
        <translation>Açıklama</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="159"/>
        <location filename="../../gui/export.py" line="213"/>
        <source>VLANs</source>
        <translation>VLAN&apos;lar</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="160"/>
        <source>Name</source>
        <translation>Ad</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="160"/>
        <source>Cabling</source>
        <translation>Kablolama</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="161"/>
        <source>End A</source>
        <translation>A ucu</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="161"/>
        <source>End B</source>
        <translation>B ucu</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="161"/>
        <source>Cable</source>
        <translation>Kablo</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="162"/>
        <source>Routing Tables</source>
        <translation>Yönlendirme Tabloları</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="162"/>
        <source>Configurations</source>
        <translation>Yapılandırmalar</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="163"/>
        <source>Created with %1 %2. The configurations are generated for review; check them before applying them to real devices.</source>
        <translation>%1 %2 ile oluşturuldu. Yapılandırmalar incelenmek üzere üretilmiştir; gerçek cihazlara uygulamadan önce kontrol edin.</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="170"/>
        <source>Prefix</source>
        <translation>Önek</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="174"/>
        <source>up</source>
        <translation>açık</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="174"/>
        <source>shut down</source>
        <translation>kapalı</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="180"/>
        <source>Created: %1</source>
        <translation>Oluşturulma: %1</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="182"/>
        <source>One file per router and switch. Paste a file into the device&apos;s CLI (privileged EXEC mode) after reviewing it. Netrix never sends commands to devices.</source>
        <translation>Her router ve switch için bir dosya vardır. Dosyayı inceledikten sonra cihazın CLI&apos;ına (ayrıcalıklı EXEC modunda) yapıştırın. Netrix cihazlara hiçbir zaman komut göndermez.</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="186"/>
        <source>Findings: %1 errors, %2 warnings, %3 notes</source>
        <translation>Bulgular: %1 hata, %2 uyarı, %3 not</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="199"/>
        <source>IP settings for PCs and servers (enter these by hand):</source>
        <translation>PC ve sunucuların IP ayarları (bunları elle girin):</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="204"/>
        <source>  %1: address %2, default gateway %3</source>
        <translation>  %1: adres %2, varsayılan ağ geçidi %3</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="211"/>
        <source>devices</source>
        <translation>cihaz</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="212"/>
        <source>links</source>
        <translation>bağlantı</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="214"/>
        <source>errors</source>
        <translation>hata</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="215"/>
        <source>warnings</source>
        <translation>uyarı</translation>
    </message>
    <message>
        <location filename="../../gui/export.py" line="219"/>
        <source>Network report · %1</source>
        <translation>Ağ raporu · %1</translation>
    </message>
</context>
<context>
    <name>Findings</name>
    <message>
        <location filename="../../gui/explain.py" line="27"/>
        <source>Error</source>
        <translation>Hata</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="28"/>
        <source>Warning</source>
        <translation>Uyarı</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="29"/>
        <source>Note</source>
        <translation>Not</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="36"/>
        <source>{address} is also used on {others}.</source>
        <translation>{address} adresi şurada da kullanılıyor: {others}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="37"/>
        <source>Give every interface a unique address.</source>
        <translation>Her arayüze benzersiz bir adres verin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="40"/>
        <source>{network} overlaps {other_network} on {other}.</source>
        <translation>{network} ağı, {other} arayüzündeki {other_network} ağıyla çakışıyor.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="43"/>
        <source>Each interface of a router needs its own, separate network.</source>
        <translation>Router&apos;ın her arayüzü ayrı bir ağda olmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="48"/>
        <source>{address} and {peer} {peer_interface} ({peer_address}) are in different networks.</source>
        <translation>{address} ile karşı uç {peer} {peer_interface} ({peer_address}) farklı ağlarda.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="52"/>
        <source>Both ends of a routed link must be in the same network.</source>
        <translation>Yönlendirilen bir bağlantının iki ucu aynı ağda olmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="57"/>
        <source>No default gateway is set.</source>
        <translation>Varsayılan ağ geçidi ayarlanmamış.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="58"/>
        <source>Set the address of the router interface in this network as the default gateway.</source>
        <translation>Bu ağdaki router arayüzünün adresini varsayılan ağ geçidi yapın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="64"/>
        <source>The gateway {gateway} is not in the device&apos;s network ({networks}).</source>
        <translation>Ağ geçidi {gateway}, cihazın ağında değil ({networks}).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="67"/>
        <source>The gateway must be an address in the same network as the device.</source>
        <translation>Ağ geçidi, cihazla aynı ağda bir adres olmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="72"/>
        <source>The gateway {gateway} is the device&apos;s own address.</source>
        <translation>Ağ geçidi {gateway}, cihazın kendi adresi.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="75"/>
        <source>Use the router&apos;s address, not the device&apos;s.</source>
        <translation>Cihazın değil, router&apos;ın adresini kullanın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="78"/>
        <source>No device in the topology has the gateway address {gateway}.</source>
        <translation>Topolojide {gateway} ağ geçidi adresine sahip bir cihaz yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="81"/>
        <source>Assign {gateway} to the router interface for this network, or fix the gateway.</source>
        <translation>Bu ağın router arayüzüne {gateway} adresini verin ya da ağ geçidini düzeltin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="87"/>
        <source>The gateway {gateway} belongs to {owner}, which does not route.</source>
        <translation>Ağ geçidi {gateway}, yönlendirme yapmayan bir cihaza ait: {owner}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="90"/>
        <source>Point the gateway to a router or layer 3 switch.</source>
        <translation>Ağ geçidi olarak bir router ya da katman 3 switch gösterin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="95"/>
        <source>The gateway interface {owner} {owner_interface} is shut down.</source>
        <translation>Ağ geçidi arayüzü kapalı: {owner} {owner_interface}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="98"/>
        <location filename="../../gui/explain.py" line="224"/>
        <source>Enable it with no shutdown.</source>
        <translation>no shutdown ile açın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="101"/>
        <source>The device is connected but has no IP address.</source>
        <translation>Cihaz bağlı ama IP adresi yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="104"/>
        <source>Give it an address in the network of its gateway.</source>
        <translation>Ağ geçidiyle aynı ağdan bir adres verin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="109"/>
        <source>The port is cabled but shut down.</source>
        <translation>Porta kablo takılı ama port kapalı.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="110"/>
        <source>Router ports are off by default: enable it with no shutdown.</source>
        <translation>Router portları varsayılan olarak kapalıdır: no shutdown ile açın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="115"/>
        <source>The port is cabled and enabled but has no IP address.</source>
        <translation>Port bağlı ve açık ama IP adresi yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="118"/>
        <source>Give it an address, or add sub-interfaces for router-on-a-stick.</source>
        <translation>Bir adres verin ya da router-on-a-stick için alt arayüz ekleyin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="123"/>
        <source>The link to {peer} {peer_interface} uses {cable}, but {wanted} is needed.</source>
        <translation>{peer} {peer_interface} bağlantısında kullanılan kablo: {cable}. Gereken: {wanted}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="127"/>
        <source>Replace the cable.</source>
        <translation>Kabloyu değiştirin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="130"/>
        <source>Access VLAN {vlan} is not in the VLAN list.</source>
        <translation>Erişim VLAN&apos;ı {vlan}, VLAN listesinde yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="131"/>
        <source>Create VLAN {vlan} or choose an existing one.</source>
        <translation>VLAN {vlan} oluşturun ya da mevcut bir VLAN seçin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="134"/>
        <source>The trunk allows VLANs that are not defined: {vlans}.</source>
        <translation>Trunk, tanımlı olmayan VLAN&apos;lara izin veriyor: {vlans}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="137"/>
        <source>Create these VLANs or remove them from the allowed list.</source>
        <translation>Bu VLAN&apos;ları oluşturun ya da izin listesinden çıkarın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="142"/>
        <source>This end is {mode}, but {peer} {peer_interface} is {peer_mode}.</source>
        <translation>Bu uç {mode}, karşı uç {peer} {peer_interface} ise {peer_mode} modunda.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="145"/>
        <source>Set both ends of a switch-to-switch link to trunk.</source>
        <translation>Switch&apos;ler arası bağlantının iki ucunu da trunk yapın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="150"/>
        <source>Both ends are dynamic auto, so no trunk forms with {peer}.</source>
        <translation>İki uç da dynamic auto olduğu için {peer} ile trunk kurulmaz.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="153"/>
        <source>Set at least one end to trunk.</source>
        <translation>En az bir ucu trunk yapın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="156"/>
        <source>Native VLAN {native} does not match {peer} {peer_interface} (native VLAN {peer_native}).</source>
        <translation>Native VLAN {native}, karşı uçla uyuşmuyor: {peer} {peer_interface} (native VLAN {peer_native}).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="161"/>
        <source>Use the same native VLAN on both ends.</source>
        <translation>İki uçta da aynı native VLAN&apos;ı kullanın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="164"/>
        <source>Access VLAN {vlan} does not match {peer} {peer_interface} (VLAN {peer_vlan}).</source>
        <translation>Erişim VLAN&apos;ı {vlan}, karşı uçla uyuşmuyor: {peer} {peer_interface} (VLAN {peer_vlan}).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="168"/>
        <source>Use a trunk between switches, or the same VLAN on both ends.</source>
        <translation>Switch&apos;ler arasında trunk ya da iki uçta aynı VLAN&apos;ı kullanın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="173"/>
        <source>The gateway {gateway} is on {owner}, which has IP routing off.</source>
        <translation>Ağ geçidi {gateway}, IP yönlendirmesi kapalı olan {owner} üzerinde.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="176"/>
        <source>Turn on ip routing on {owner}, or use a router as the gateway.</source>
        <translation>{owner} üzerinde ip routing&apos;i açın ya da ağ geçidi olarak bir router kullanın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="181"/>
        <source>The gateway {owner} {owner_interface} is not in the same VLAN or segment.</source>
        <translation>Ağ geçidi {owner} {owner_interface} aynı VLAN&apos;da ya da segmentte değil.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="185"/>
        <source>Check the access VLAN of the switch ports and the trunk between them.</source>
        <translation>Switch portlarının erişim VLAN&apos;ını ve aradaki trunk&apos;ı kontrol edin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="191"/>
        <location filename="../../gui/explain.py" line="215"/>
        <source>VLAN {vlan} is not in the VLAN list.</source>
        <translation>VLAN {vlan}, VLAN listesinde yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="192"/>
        <source>Create VLAN {vlan} in the VLAN list.</source>
        <translation>VLAN listesinde VLAN {vlan} oluşturun.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="195"/>
        <source>The parent port {parent} is shut down.</source>
        <translation>Ana port {parent} kapalı.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="196"/>
        <source>Sub-interfaces only work when {parent} is enabled (no shutdown).</source>
        <translation>Alt arayüzler yalnızca {parent} açıkken (no shutdown) çalışır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="201"/>
        <source>The switch port {peer} {peer_interface} is not a trunk.</source>
        <translation>Switch portu {peer} {peer_interface} trunk değil.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="204"/>
        <source>Router-on-a-stick needs the switch port in trunk mode.</source>
        <translation>Router-on-a-stick için switch portu trunk modunda olmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="209"/>
        <source>The trunk on {peer} {peer_interface} does not allow VLAN {vlan}.</source>
        <translation>{peer} {peer_interface} üzerindeki trunk VLAN {vlan} trafiğine izin vermiyor.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="212"/>
        <source>Add VLAN {vlan} to the allowed VLANs.</source>
        <translation>VLAN {vlan} değerini izin verilen VLAN&apos;lara ekleyin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="216"/>
        <source>Create VLAN {vlan}, otherwise the interface stays down.</source>
        <translation>VLAN {vlan} oluşturun, yoksa arayüz kapalı kalır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="221"/>
        <source>The VLAN interface has an address but is shut down.</source>
        <translation>VLAN arayüzünün adresi var ama kapalı.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="227"/>
        <source>{network} differs from the other addresses in this VLAN ({expected}).</source>
        <translation>{network}, bu VLAN&apos;daki diğer adreslerden farklı ({expected}).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="230"/>
        <source>Devices in one VLAN should use the same network.</source>
        <translation>Aynı VLAN&apos;daki cihazlar aynı ağı kullanmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="235"/>
        <source>Static routes are set, but this switch does not route (ip routing is off).</source>
        <translation>Statik rotalar tanımlı ama bu switch yönlendirme yapmıyor (ip routing kapalı).</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="239"/>
        <source>Turn on ip routing or remove the routes.</source>
        <translation>ip routing&apos;i açın ya da rotaları kaldırın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="242"/>
        <source>The next hop {next_hop} of the route to {network} is not in any of my networks.</source>
        <translation>{network} rotasının sonraki atlaması {next_hop}, cihazın hiçbir ağında değil.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="246"/>
        <source>Use the address of a directly connected neighbour as the next hop.</source>
        <translation>Sonraki atlama olarak doğrudan bağlı bir komşunun adresini kullanın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="251"/>
        <source>The OSPF network {network} (area {area}) matches none of my interfaces.</source>
        <translation>OSPF ağı {network} (alan {area}) hiçbir arayüzle eşleşmiyor.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="255"/>
        <source>Check the network and wildcard, or remove the statement.</source>
        <translation>Ağı ve wildcard maskesini kontrol edin ya da satırı kaldırın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="260"/>
        <source>OSPF runs but has no neighbour.</source>
        <translation>OSPF çalışıyor ama hiç komşusu yok.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="261"/>
        <source>Add the link networks to OSPF on both routers, in the same area, and do not make them passive.</source>
        <translation>Bağlantı ağlarını iki router&apos;da da aynı alanda OSPF&apos;e ekleyin ve pasif yapmayın.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="268"/>
        <source>OSPF router ID {router_id} is also used by {others}.</source>
        <translation>OSPF router ID {router_id} şurada da kullanılıyor: {others}.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="271"/>
        <source>Give every router a unique router-id.</source>
        <translation>Her router&apos;a benzersiz bir router-id verin.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="274"/>
        <source>This interface is in OSPF area {area}, but {peer} {peer_interface} is in area {peer_area}.</source>
        <translation>Bu arayüz OSPF alanı {area} içinde, karşı uç {peer} {peer_interface} ise alan {peer_area} içinde.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="279"/>
        <source>Both ends of a link must be in the same OSPF area.</source>
        <translation>Bir bağlantının iki ucu aynı OSPF alanında olmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="284"/>
        <source>The device is not connected to anything.</source>
        <translation>Cihaz hiçbir yere bağlı değil.</translation>
    </message>
    <message>
        <location filename="../../gui/explain.py" line="285"/>
        <source>Connect it or remove it.</source>
        <translation>Bağlayın ya da kaldırın.</translation>
    </message>
</context>
<context>
    <name>ImageImportDialog</name>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="32"/>
        <source>Topology from Image</source>
        <translation>Görüntüden Topoloji</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="34"/>
        <source>Check what was recognised. Untick wrong rows, fix names and models; the new devices are marked for review.</source>
        <translation>Tanınanları kontrol edin. Yanlış satırların işaretini kaldırın, ad ve modelleri düzeltin; yeni cihazlar gözden geçirilmek üzere işaretlenir.</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="38"/>
        <source>Device</source>
        <translation>Cihaz</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="38"/>
        <source>Model</source>
        <translation>Model</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="39"/>
        <source>Certainty</source>
        <translation>Güven</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/image_import.py" line="61"/>
        <source>Also add the %1 connections that were found</source>
        <translation>Bulunan %1 bağlantıyı da ekle</translation>
    </message>
</context>
<context>
    <name>ImportNotes</name>
    <message>
        <location filename="../../gui/import_text.py" line="16"/>
        <source>Not modelled, skipped: {text}</source>
        <translation>Netrix&apos;te karşılığı yok, atlandı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="17"/>
        <source>Could not read: {text}</source>
        <translation>Okunamadı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="18"/>
        <source>Unknown interface, skipped: {text}</source>
        <translation>Bilinmeyen arayüz, atlandı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="20"/>
        <source>Secondary addresses are not supported: {text}</source>
        <translation>İkincil (secondary) adresler desteklenmiyor: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="22"/>
        <source>Route options were dropped: {text}</source>
        <translation>Rota seçenekleri atıldı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="24"/>
        <source>Only one OSPF process is supported, skipped: {text}</source>
        <translation>Yalnızca bir OSPF süreci destekleniyor, atlandı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="26"/>
        <source>OSPF setting not supported, skipped: {text}</source>
        <translation>Desteklenmeyen OSPF ayarı, atlandı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="28"/>
        <source>Module installed for the serial ports: {text}</source>
        <translation>Seri portlar için modül takıldı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="30"/>
        <source>No module could be installed for {text}</source>
        <translation>{text} için modül takılamadı</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="32"/>
        <source>Loopback interfaces are not supported yet: {text}</source>
        <translation>Loopback arayüzleri henüz desteklenmiyor: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="34"/>
        <source>The device has no such interface, skipped: {text}</source>
        <translation>Cihazda böyle bir arayüz yok, atlandı: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="36"/>
        <source>{text} is a switch port; its IP address was skipped.</source>
        <translation>{text} bir switch portu; IP adresi atlandı.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="38"/>
        <source>{text} is not a switch port; switchport commands were skipped.</source>
        <translation>{text} bir switch portu değil; switchport komutları atlandı.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="40"/>
        <source>dot1Q encapsulation only works on sub-interfaces: {text}</source>
        <translation>dot1Q kapsülleme yalnızca alt arayüzlerde çalışır: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="42"/>
        <source>The route to {text} uses an unknown interface and was skipped.</source>
        <translation>{text} rotası bilinmeyen bir arayüz kullanıyor, atlandı.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="44"/>
        <source>This device does not support “{text}”; it was skipped.</source>
        <translation>Bu cihaz “{text}” komutunu desteklemiyor; atlandı.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="46"/>
        <source>VLANs are only created on switches: {text}</source>
        <translation>VLAN&apos;lar yalnızca switch&apos;lerde oluşturulur: {text}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="51"/>
        <source>line {line}: </source>
        <translation>satır {line}: </translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="59"/>
        <source>Configuration import</source>
        <translation>Yapılandırma içe aktarma</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="67"/>
        <source>{hostname} ({model}) was created.</source>
        <translation>{hostname} ({model}) oluşturuldu.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="68"/>
        <source>{hostname} ({model}) was updated.</source>
        <translation>{hostname} ({model}) güncellendi.</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="73"/>
        <source>New VLANs: {vlans}</source>
        <translation>Yeni VLAN&apos;lar: {vlans}</translation>
    </message>
    <message>
        <location filename="../../gui/import_text.py" line="76"/>
        <source>Draw its cables on the canvas; configurations omit the far end.</source>
        <translation>Kablolarını tuvalde çizin; yapılandırma karşı ucu söylemez.</translation>
    </message>
</context>
<context>
    <name>MainWindow</name>
    <message>
        <location filename="../../gui/main_window.py" line="1003"/>
        <source>Zoom: %1%</source>
        <translation>Yakınlaştırma: %%1</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1006"/>
        <source>Education mode</source>
        <translation>Eğitim modu</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1007"/>
        <source>Professional mode</source>
        <translation>Uzman modu</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1013"/>
        <source>About Netrix</source>
        <translation>Netrix Hakkında</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1016"/>
        <source>Network topology design and configuration assistant.</source>
        <translation>Ağ topolojisi tasarım ve yapılandırma asistanı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1017"/>
        <source>Open source under the MIT licence.</source>
        <translation>MIT lisansı ile açık kaynak.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1018"/>
        <source>Netrix is not affiliated with Cisco Systems.</source>
        <translation>Netrix&apos;in Cisco Systems ile bir bağlantısı yoktur.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1023"/>
        <location filename="../../gui/main_window.py" line="1024"/>
        <source>Device Library</source>
        <translation>Cihaz Kütüphanesi</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1026"/>
        <source>Properties</source>
        <translation>Özellikler</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1027"/>
        <source>Configuration and Analysis</source>
        <translation>Yapılandırma ve Analiz</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1028"/>
        <source>Main Toolbar</source>
        <translation>Ana Araç Çubuğu</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1030"/>
        <source>&amp;New Project</source>
        <translation>&amp;Yeni Proje</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1030"/>
        <source>&amp;Open Project…</source>
        <translation>Proje &amp;Aç…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1031"/>
        <source>&amp;Save Project</source>
        <translation>Projeyi &amp;Kaydet</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="396"/>
        <source>&amp;Undo</source>
        <translation>&amp;Geri Al</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="396"/>
        <source>&amp;Redo</source>
        <translation>&amp;Yinele</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="403"/>
        <location filename="../../gui/main_window.py" line="514"/>
        <source>Untitled</source>
        <translation>Adsız</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="414"/>
        <location filename="../../gui/main_window.py" line="422"/>
        <source>Connect: click the first device.</source>
        <translation>Bağla: ilk cihaza tıklayın.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="448"/>
        <source>%1 has no free ports.</source>
        <translation>%1 cihazında boş port yok.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="456"/>
        <source>Connect: click the second device.</source>
        <translation>Bağla: ikinci cihaza tıklayın.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="467"/>
        <source>%1 has no free port that fits %2.</source>
        <translation>%1 cihazında %2 ile uyumlu boş port yok.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="491"/>
        <source>Connected with: %1</source>
        <translation>Bağlandı: %1</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="506"/>
        <source>The project has unsaved changes. Save them?</source>
        <translation>Projede kaydedilmemiş değişiklikler var. Kaydedilsin mi?</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="522"/>
        <source>Open Project</source>
        <translation>Proje Aç</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="522"/>
        <location filename="../../gui/main_window.py" line="968"/>
        <source>Netrix projects (*%1)</source>
        <translation>Netrix projeleri (*%1)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="530"/>
        <source>The project could not be opened.</source>
        <translation>Proje açılamadı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="967"/>
        <source>Save Project</source>
        <translation>Projeyi Kaydet</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="975"/>
        <source>The project could not be saved.</source>
        <translation>Proje kaydedilemedi.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="622"/>
        <location filename="../../gui/main_window.py" line="981"/>
        <source>Saved: %1</source>
        <translation>Kaydedildi: %1</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="565"/>
        <source>No problems found</source>
        <translation>Sorun bulunmadı</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="568"/>
        <source>%1 errors, %2 warnings, %3 notes</source>
        <translation>%1 hata, %2 uyarı, %3 not</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="582"/>
        <location filename="../../gui/main_window.py" line="821"/>
        <source>Add a router or switch to generate a configuration.</source>
        <translation>Yapılandırma üretmek için bir router veya switch ekleyin.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="612"/>
        <source>Save Configuration</source>
        <translation>Yapılandırmayı Kaydet</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="613"/>
        <source>Text files (*.txt)</source>
        <translation>Metin dosyaları (*.txt)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="619"/>
        <location filename="../../gui/main_window.py" line="850"/>
        <source>The file could not be saved.</source>
        <translation>Dosya kaydedilemedi.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="632"/>
        <source>Import Running Configuration</source>
        <translation>Running-config İçe Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="633"/>
        <source>Configuration files (*.txt *.cfg *.conf *.log);;All files (*)</source>
        <translation>Yapılandırma dosyaları (*.txt *.cfg *.conf *.log);;Tüm dosyalar (*)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="649"/>
        <source>The file is too large.</source>
        <translation>Dosya çok büyük.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="652"/>
        <source>The file could not be read.</source>
        <translation>Dosya okunamadı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="661"/>
        <source>Packet Tracer files are encrypted and cannot be read directly. Import the devices&apos; running configurations instead:</source>
        <translation>Packet Tracer dosyaları şifrelidir ve doğrudan okunamaz. Bunun yerine cihazların running-config çıktılarını aktarın:</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="668"/>
        <source>Pasted text</source>
        <translation>Yapıştırılan metin</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="679"/>
        <source>&lt;ol&gt;&lt;li&gt;In Packet Tracer, click a router or switch and open the &lt;b&gt;CLI&lt;/b&gt; tab.&lt;/li&gt;&lt;li&gt;Type &lt;code&gt;enable&lt;/code&gt;, then &lt;code&gt;terminal length 0&lt;/code&gt;, then &lt;code&gt;show running-config&lt;/code&gt;.&lt;/li&gt;&lt;li&gt;Press &lt;b&gt;Copy&lt;/b&gt; under the CLI window.&lt;/li&gt;&lt;li&gt;In Netrix choose File → Import → Paste Running Configuration (Ctrl+Shift+I) and paste. You can paste several devices one after another.&lt;/li&gt;&lt;li&gt;Draw the cables on the canvas, and enter PC addresses from their Desktop → IP Configuration.&lt;/li&gt;&lt;/ol&gt;</source>
        <translation>&lt;ol&gt;&lt;li&gt;Packet Tracer&apos;da bir router ya da switch&apos;e tıklayın ve &lt;b&gt;CLI&lt;/b&gt; sekmesini açın.&lt;/li&gt;&lt;li&gt;Sırasıyla &lt;code&gt;enable&lt;/code&gt;, &lt;code&gt;terminal length 0&lt;/code&gt; ve &lt;code&gt;show running-config&lt;/code&gt; yazın.&lt;/li&gt;&lt;li&gt;CLI penceresinin altındaki &lt;b&gt;Copy&lt;/b&gt; düğmesine basın.&lt;/li&gt;&lt;li&gt;Netrix&apos;te Dosya → İçe Aktar → Running-config Yapıştır (Ctrl+Shift+I) yolunu izleyip yapıştırın. Birden çok cihazın çıktısını art arda yapıştırabilirsiniz.&lt;/li&gt;&lt;li&gt;Kabloları tuvalde çizin; PC adreslerini PT&apos;deki Desktop → IP Configuration ekranından girin.&lt;/li&gt;&lt;/ol&gt;</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="683"/>
        <source>Import from Packet Tracer</source>
        <translation>Packet Tracer&apos;dan Aktarma</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="721"/>
        <source>Topology from Image</source>
        <translation>Görüntüden Topoloji</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="722"/>
        <source>Images (*.png *.jpg *.jpeg *.bmp *.webp)</source>
        <translation>Görüntüler (*.png *.jpg *.jpeg *.bmp *.webp)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="735"/>
        <source>Image recognition is not included in this installation.</source>
        <translation>Bu kurulumda görüntü tanıma yok.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="749"/>
        <source>%1 devices and %2 connections were added from the image. Check them: names, models and ports are guesses.</source>
        <translation>Görüntüden %1 cihaz ve %2 bağlantı eklendi. Kontrol edin: adlar, modeller ve portlar tahmindir.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="751"/>
        <source>%1 connections were skipped because no free matching ports were left.</source>
        <translation>Uygun boş port kalmadığı için %1 bağlantı atlandı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="765"/>
        <source>The image could not be read.</source>
        <translation>Görüntü okunamadı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="767"/>
        <source>No device names (such as Router0, SW1 or PC2) were found in the image.</source>
        <translation>Görüntüde cihaz adı (Router0, SW1, PC2 gibi) bulunamadı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="794"/>
        <location filename="../../gui/main_window.py" line="795"/>
        <source>Export Topology Image</source>
        <translation>Topoloji Görüntüsünü Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="794"/>
        <source>PNG images (*.png)</source>
        <translation>PNG görüntüleri (*.png)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="795"/>
        <source>SVG images (*.svg)</source>
        <translation>SVG görüntüleri (*.svg)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="796"/>
        <source>Export Configuration Bundle</source>
        <translation>Yapılandırma Paketini Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="796"/>
        <source>ZIP archives (*.zip)</source>
        <translation>ZIP arşivleri (*.zip)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="797"/>
        <location filename="../../gui/main_window.py" line="798"/>
        <source>Export Report</source>
        <translation>Raporu Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="797"/>
        <source>Web pages (*.html)</source>
        <translation>Web sayfaları (*.html)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="798"/>
        <source>PDF documents (*.pdf)</source>
        <translation>PDF belgeleri (*.pdf)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="799"/>
        <source>Export Address Table</source>
        <translation>Adres Tablosunu Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="799"/>
        <source>CSV files (*.csv)</source>
        <translation>CSV dosyaları (*.csv)</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="815"/>
        <source>Add devices before exporting.</source>
        <translation>Dışa aktarmadan önce cihaz ekleyin.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="854"/>
        <source>Exported: %1</source>
        <translation>Dışa aktarıldı: %1</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="884"/>
        <source>Select one device to see its routing table.</source>
        <translation>Yönlendirme tablosunu görmek için bir cihaz seçin.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="897"/>
        <source>Choose a device and a valid IPv4 address.</source>
        <translation>Bir cihaz ve geçerli bir IPv4 adresi seçin.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="920"/>
        <source>Ping succeeded.</source>
        <translation>Ping başarılı.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="920"/>
        <source>Ping failed.</source>
        <translation>Ping başarısız.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="946"/>
        <source>Add at least two end devices.</source>
        <translation>En az iki uç cihaz ekleyin.</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1025"/>
        <source>VLANs</source>
        <translation>VLAN&apos;lar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1031"/>
        <source>Save &amp;As…</source>
        <translation>&amp;Farklı Kaydet…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1032"/>
        <source>&amp;Export</source>
        <translation>&amp;Dışa Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1032"/>
        <source>&amp;Import</source>
        <translation>İçe &amp;Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1033"/>
        <source>Running Configuration from &amp;Files…</source>
        <translation>&amp;Dosyadan Running-config…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1034"/>
        <source>&amp;Paste Running Configuration…</source>
        <translation>Running-config &amp;Yapıştır…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1035"/>
        <source>Import from Packet &amp;Tracer…</source>
        <translation>Packet &amp;Tracer&apos;dan Aktarma…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1036"/>
        <source>Topology from &amp;Image…</source>
        <translation>&amp;Görüntüden Topoloji…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1037"/>
        <source>Topology Image (&amp;PNG)…</source>
        <translation>Topoloji Görüntüsü (&amp;PNG)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1038"/>
        <source>Topology Image (&amp;SVG)…</source>
        <translation>Topoloji Görüntüsü (&amp;SVG)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1039"/>
        <source>&amp;Configuration Bundle (ZIP)…</source>
        <translation>&amp;Yapılandırma Paketi (ZIP)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1040"/>
        <source>&amp;Report (HTML)…</source>
        <translation>&amp;Rapor (HTML)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1041"/>
        <source>Report (P&amp;DF)…</source>
        <translation>Rapor (P&amp;DF)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1042"/>
        <source>&amp;Address Table (CSV)…</source>
        <translation>&amp;Adres Tablosu (CSV)…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1043"/>
        <source>&amp;Delete</source>
        <translation>&amp;Sil</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1043"/>
        <source>&amp;Connect Devices</source>
        <translation>Cihazları &amp;Bağla</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1044"/>
        <source>Zoom &amp;In</source>
        <translation>&amp;Yakınlaştır</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1044"/>
        <source>Zoom &amp;Out</source>
        <translation>&amp;Uzaklaştır</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1045"/>
        <source>&amp;Actual Size</source>
        <translation>&amp;Gerçek Boyut</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1046"/>
        <source>&amp;Analyze Topology</source>
        <translation>Topolojiyi &amp;Analiz Et</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1047"/>
        <source>&amp;Generate Configuration</source>
        <translation>Yapılandırma &amp;Üret</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1048"/>
        <source>&amp;Routing Table</source>
        <translation>&amp;Yönlendirme Tablosu</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1049"/>
        <source>&amp;Ping…</source>
        <translation>&amp;Ping…</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1050"/>
        <source>Reachability &amp;Matrix</source>
        <translation>Erişim &amp;Matrisi</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1051"/>
        <source>&amp;Quit</source>
        <translation>Çı&amp;kış</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1051"/>
        <source>&amp;About Netrix</source>
        <translation>Netrix &amp;Hakkında</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1054"/>
        <source>&amp;Education</source>
        <translation>&amp;Eğitim</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1055"/>
        <source>&amp;Professional</source>
        <translation>&amp;Uzman</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1059"/>
        <source>&amp;File</source>
        <translation>&amp;Dosya</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1060"/>
        <source>&amp;Edit</source>
        <translation>Dü&amp;zen</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1061"/>
        <source>&amp;View</source>
        <translation>&amp;Görünüm</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1062"/>
        <source>&amp;Tools</source>
        <translation>&amp;Araçlar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1063"/>
        <source>&amp;Settings</source>
        <translation>A&amp;yarlar</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1064"/>
        <source>&amp;Language</source>
        <translation>&amp;Dil</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1065"/>
        <source>&amp;Mode</source>
        <translation>&amp;Mod</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1066"/>
        <source>&amp;Help</source>
        <translation>&amp;Yardım</translation>
    </message>
    <message>
        <location filename="../../gui/main_window.py" line="1070"/>
        <source>Ready</source>
        <translation>Hazır</translation>
    </message>
</context>
<context>
    <name>Messages</name>
    <message>
        <location filename="../../gui/messages.py" line="16"/>
        <source>Add Device</source>
        <translation>Cihaz Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="17"/>
        <source>Delete Devices</source>
        <translation>Cihazları Sil</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="18"/>
        <source>Delete Selection</source>
        <translation>Seçimi Sil</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="19"/>
        <source>Move Devices</source>
        <translation>Cihazları Taşı</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="20"/>
        <source>Rename Device</source>
        <translation>Cihazı Yeniden Adlandır</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="21"/>
        <source>Install Module</source>
        <translation>Modül Tak</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="22"/>
        <source>Remove Module</source>
        <translation>Modülü Çıkar</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="23"/>
        <source>Connect</source>
        <translation>Bağla</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="24"/>
        <source>Disconnect</source>
        <translation>Bağlantıyı Kes</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="25"/>
        <source>Set IP Address</source>
        <translation>IP Adresi Ata</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="26"/>
        <source>Change Interface State</source>
        <translation>Arayüz Durumunu Değiştir</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="27"/>
        <source>Change Description</source>
        <translation>Açıklamayı Değiştir</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="28"/>
        <source>Change Switchport</source>
        <translation>Switchport Ayarını Değiştir</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="29"/>
        <source>Set Default Gateway</source>
        <translation>Varsayılan Ağ Geçidini Ata</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="30"/>
        <source>Set VLAN</source>
        <translation>VLAN Ayarla</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="31"/>
        <source>Delete VLAN</source>
        <translation>VLAN Sil</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="32"/>
        <source>Rename Project</source>
        <translation>Projeyi Yeniden Adlandır</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="33"/>
        <source>Add Sub-interface</source>
        <translation>Alt Arayüz Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="34"/>
        <source>Add VLAN Interface</source>
        <translation>VLAN Arayüzü Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="35"/>
        <source>Delete Interface</source>
        <translation>Arayüzü Sil</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="36"/>
        <source>Change IP Routing</source>
        <translation>IP Yönlendirmeyi Değiştir</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="37"/>
        <source>Add Static Route</source>
        <translation>Statik Rota Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="38"/>
        <source>Delete Static Route</source>
        <translation>Statik Rotayı Sil</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="39"/>
        <source>Change OSPF</source>
        <translation>OSPF&apos;i Değiştir</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="40"/>
        <source>Import Configuration</source>
        <translation>Yapılandırmayı İçe Aktar</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="41"/>
        <source>Topology from Image</source>
        <translation>Görüntüden Topoloji</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="42"/>
        <source>Mark as Checked</source>
        <translation>Kontrol Edildi Olarak İşaretle</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="43"/>
        <source>Assign VLAN</source>
        <translation>VLAN Ata</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="44"/>
        <source>Set Trunks Automatically</source>
        <translation>Trunk&apos;ları Otomatik Ayarla</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="52"/>
        <source>The hostname “%1” is already used by another device.</source>
        <translation>“%1” cihaz adı başka bir cihaz tarafından kullanılıyor.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="55"/>
        <source>The device no longer exists.</source>
        <translation>Cihaz artık mevcut değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="56"/>
        <source>%1 has no interface %2.</source>
        <translation>%1 cihazında %2 arayüzü yok.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="57"/>
        <source>The connection no longer exists.</source>
        <translation>Bağlantı artık mevcut değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="58"/>
        <source>The device model %1 is not in the library.</source>
        <translation>%1 cihaz modeli kütüphanede yok.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="61"/>
        <source>VLAN %1 does not exist.</source>
        <translation>VLAN %1 tanımlı değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="62"/>
        <source>%1 %2 is already connected.</source>
        <translation>%1 %2 zaten bağlı.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="63"/>
        <source>%1 %2 is not a physical port.</source>
        <translation>%1 %2 fiziksel bir port değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="64"/>
        <source>A port cannot be connected to itself.</source>
        <translation>Bir port kendisine bağlanamaz.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="67"/>
        <source>%1 %2 is not a switch port.</source>
        <translation>%1 %2 bir switch portu değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="68"/>
        <source>%1 has no default gateway setting.</source>
        <translation>%1 cihazında varsayılan ağ geçidi ayarı yok.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="69"/>
        <source>The module cannot be changed: %1</source>
        <translation>Modül değiştirilemiyor: %1</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="70"/>
        <source>Invalid value for %1: %2</source>
        <translation>%1 için geçersiz değer: %2</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="71"/>
        <source>The change would break the topology: %1</source>
        <translation>Bu değişiklik topolojiyi bozar: %1</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="74"/>
        <source>%1 does not support this setting.</source>
        <translation>%1 bu ayarı desteklemiyor.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="77"/>
        <source>%1 already has %2.</source>
        <translation>%1 cihazında %2 zaten var.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="78"/>
        <source>%1 %2 cannot carry sub-interfaces.</source>
        <translation>%1 %2 alt arayüz taşıyamaz.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="81"/>
        <source>%1 already has a sub-interface for VLAN %2 on this port.</source>
        <translation>%1 cihazında bu port üzerinde VLAN %2 için zaten bir alt arayüz var.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="84"/>
        <source>%1 already has this route to %2.</source>
        <translation>%1 cihazında %2 için bu rota zaten var.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="85"/>
        <source>The route no longer exists.</source>
        <translation>Rota artık mevcut değil.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="86"/>
        <source>%1 %2 is part of the device and cannot be deleted.</source>
        <translation>%1 %2 cihazın bir parçası, silinemez.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="89"/>
        <source>No IOS configuration was found in the text.</source>
        <translation>Metinde IOS yapılandırması bulunamadı.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="92"/>
        <source>Could not tell the model of %1 from its interfaces; choose the model.</source>
        <translation>%1 cihazının modeli arayüzlerinden anlaşılamadı; modeli seçin.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="95"/>
        <source>The configuration could not be applied: %1</source>
        <translation>Yapılandırma uygulanamadı: %1</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="122"/>
        <source>The change could not be made (%1).</source>
        <translation>Değişiklik yapılamadı (%1).</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="133"/>
        <source>Copper straight-through</source>
        <translation>Bakır düz</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="136"/>
        <source>Copper cross-over</source>
        <translation>Bakır çapraz</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="137"/>
        <source>Serial DCE/DTE</source>
        <translation>Seri DCE/DTE</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="138"/>
        <source>Fiber</source>
        <translation>Fiber</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="139"/>
        <source>Console</source>
        <translation>Konsol</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="140"/>
        <source>Wireless</source>
        <translation>Kablosuz</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="147"/>
        <source>Serial ports are connected with a serial cable; the first end you chose is the DCE and provides the clock rate.</source>
        <translation>Seri portlar seri kabloyla bağlanır; seçtiğiniz ilk uç DCE&apos;dir ve saat hızını (clock rate) sağlar.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="152"/>
        <source>Fiber ports need a fiber cable.</source>
        <translation>Fiber portlar fiber kablo gerektirir.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="153"/>
        <source>Both ends are the same kind of port (e.g. router–PC or switch–switch), so the transmit and receive pairs must cross.</source>
        <translation>İki uç da aynı tür port (ör. router–PC veya switch–switch), bu yüzden gönderme ve alma çiftleri çaprazlanmalıdır.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="158"/>
        <source>A switch connects to a router or end device with a straight-through cable.</source>
        <translation>Switch, router&apos;a veya uç cihaza düz kabloyla bağlanır.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="166"/>
        <source>This port does not take a cable.</source>
        <translation>Bu porta kablo takılmaz.</translation>
    </message>
    <message>
        <location filename="../../gui/messages.py" line="169"/>
        <source>These ports use different media and cannot be connected.</source>
        <translation>Bu portlar farklı ortam kullanıyor, birbirine bağlanamaz.</translation>
    </message>
</context>
<context>
    <name>OutputPanel</name>
    <message>
        <location filename="../../gui/panels/output.py" line="135"/>
        <source>CLI Commands</source>
        <translation>CLI Komutları</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="130"/>
        <source>Findings</source>
        <translation>Bulgular</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="136"/>
        <source>Analysis</source>
        <translation>Analiz</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="138"/>
        <source>Severity</source>
        <translation>Önem</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="138"/>
        <source>Device</source>
        <translation>Cihaz</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="138"/>
        <source>Interface</source>
        <translation>Arayüz</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="139"/>
        <source>Problem</source>
        <translation>Sorun</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="139"/>
        <source>Suggestion</source>
        <translation>Öneri</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="141"/>
        <source>Copy</source>
        <translation>Kopyala</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="142"/>
        <source>Save to File…</source>
        <translation>Dosyaya Kaydet…</translation>
    </message>
    <message>
        <location filename="../../gui/panels/output.py" line="144"/>
        <source>Select routers or switches and press F6 to generate their configuration. Netrix never sends commands to a device: review them, then paste.</source>
        <translation>Router veya switch seçip F6&apos;ya basarak yapılandırmalarını üretin. Netrix komutları hiçbir cihaza göndermez: gözden geçirip kendiniz yapıştırın.</translation>
    </message>
</context>
<context>
    <name>PingDialog</name>
    <message>
        <location filename="../../gui/dialogs/ping.py" line="19"/>
        <source>Ping</source>
        <translation>Ping</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/ping.py" line="38"/>
        <source>From</source>
        <translation>Kaynak</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/ping.py" line="39"/>
        <source>To (device or IP address)</source>
        <translation>Hedef (cihaz ya da IP adresi)</translation>
    </message>
</context>
<context>
    <name>PropertiesPanel</name>
    <message>
        <location filename="../../gui/panels/properties.py" line="245"/>
        <source>Recognised from an image: check the name, model and cables.</source>
        <translation>Görüntüden tanındı: adı, modeli ve kabloları kontrol edin.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="276"/>
        <source>VLAN %1</source>
        <translation>VLAN %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="321"/>
        <source>Plug it into a switch port to choose its VLAN.</source>
        <translation>VLAN seçmek için cihazı bir switch portuna bağlayın.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="327"/>
        <source>VLAN 1 (default)</source>
        <translation>VLAN 1 (varsayılan)</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="335"/>
        <source>(the port is a trunk)</source>
        <translation>(port trunk modunda)</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="338"/>
        <source>Sets %1 %2 to access mode on this VLAN.</source>
        <translation>%1 %2 portunu bu VLAN&apos;da erişim moduna alır.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="357"/>
        <source>Cable: %1</source>
        <translation>Kablo: %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="360"/>
        <source>DCE end: %1</source>
        <translation>DCE ucu: %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="382"/>
        <source>Select an interface</source>
        <translation>Bir arayüz seçin</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="415"/>
        <source>A hostname may only contain ASCII letters, digits and &apos;-&apos;. Suggestion: %1</source>
        <translation>Cihaz adı yalnızca ASCII harf, rakam ve &apos;-&apos; içerebilir. Öneri: %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="428"/>
        <source>“%1” is not a valid IPv4 address.</source>
        <translation>“%1” geçerli bir IPv4 adresi değil.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="451"/>
        <source>Invalid VLAN list: %1</source>
        <translation>Geçersiz VLAN listesi: %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="463"/>
        <source>Invalid IP address: %1</source>
        <translation>Geçersiz IP adresi: %1</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="496"/>
        <source>Add Sub-interface</source>
        <translation>Alt Arayüz Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="497"/>
        <source>VLAN for the new sub-interface of %1:</source>
        <translation>%1 için yeni alt arayüzün VLAN&apos;ı:</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="506"/>
        <source>Add VLAN Interface</source>
        <translation>VLAN Arayüzü Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="507"/>
        <source>VLAN number of the new interface:</source>
        <translation>Yeni arayüzün VLAN numarası:</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="532"/>
        <source>Select a device or connection to see its properties.</source>
        <translation>Özelliklerini görmek için bir cihaz veya bağlantı seçin.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="533"/>
        <source>Hostname</source>
        <translation>Cihaz adı</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="534"/>
        <source>Default gateway</source>
        <translation>Varsayılan ağ geçidi</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="535"/>
        <source>VLAN</source>
        <translation>VLAN</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="536"/>
        <source>I Checked It</source>
        <translation>Kontrol Ettim</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="537"/>
        <source>Interface</source>
        <translation>Arayüz</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="537"/>
        <source>Address / VLAN</source>
        <translation>Adres / VLAN</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="538"/>
        <source>Connected to</source>
        <translation>Bağlı olduğu</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="539"/>
        <source>Enabled (no shutdown)</source>
        <translation>Etkin (no shutdown)</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="540"/>
        <source>IPv4 address</source>
        <translation>IPv4 adresi</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="541"/>
        <source>Description</source>
        <translation>Açıklama</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="542"/>
        <source>Switchport mode</source>
        <translation>Switchport modu</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="543"/>
        <source>Access VLAN</source>
        <translation>Erişim VLAN&apos;ı</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="544"/>
        <source>Native VLAN</source>
        <translation>Native VLAN</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="545"/>
        <source>Allowed VLANs</source>
        <translation>İzin verilen VLAN&apos;lar</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="546"/>
        <source>Empty: all VLANs. Example: 10,20-30. “none”: no VLAN.</source>
        <translation>Boş: tüm VLAN&apos;lar. Örnek: 10,20-30. “none”: hiçbir VLAN.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="548"/>
        <source>IP routing (ip routing)</source>
        <translation>IP yönlendirme (ip routing)</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="549"/>
        <source>Static Routes and OSPF…</source>
        <translation>Statik Rotalar ve OSPF…</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="550"/>
        <source>Add Sub-interface…</source>
        <translation>Alt Arayüz Ekle…</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="551"/>
        <source>Add VLAN Interface…</source>
        <translation>VLAN Arayüzü Ekle…</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="552"/>
        <source>Delete Interface</source>
        <translation>Arayüzü Sil</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="553"/>
        <source>Apply</source>
        <translation>Uygula</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="554"/>
        <source>Dynamic auto</source>
        <translation>Dinamik otomatik</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="554"/>
        <source>Dynamic desirable</source>
        <translation>Dinamik istekli</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="555"/>
        <source>Access</source>
        <translation>Erişim (access)</translation>
    </message>
    <message>
        <location filename="../../gui/panels/properties.py" line="555"/>
        <source>Trunk</source>
        <translation>Trunk</translation>
    </message>
</context>
<context>
    <name>RoutingDialog</name>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="71"/>
        <source>Static Routes</source>
        <translation>Statik Rotalar</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="87"/>
        <location filename="../../gui/dialogs/routing.py" line="165"/>
        <source>Network</source>
        <translation>Ağ</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="87"/>
        <location filename="../../gui/dialogs/routing.py" line="109"/>
        <source>Next hop</source>
        <translation>Sonraki atlama</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="87"/>
        <location filename="../../gui/dialogs/routing.py" line="110"/>
        <source>Exit interface</source>
        <translation>Çıkış arayüzü</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="88"/>
        <source>Distance</source>
        <translation>Mesafe</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="103"/>
        <source>Add Route</source>
        <translation>Rota Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="105"/>
        <location filename="../../gui/dialogs/routing.py" line="179"/>
        <source>Delete Selected</source>
        <translation>Seçileni Sil</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="108"/>
        <source>Destination network</source>
        <translation>Hedef ağ</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="111"/>
        <source>Administrative distance</source>
        <translation>Yönetimsel uzaklık</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="115"/>
        <source>Give a next hop, an exit interface or both. A route to “default” (0.0.0.0/0) is the gateway of last resort.</source>
        <translation>Sonraki atlama, çıkış arayüzü ya da ikisini birden girin. “default” (0.0.0.0/0) rotası son çare ağ geçididir.</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="130"/>
        <location filename="../../gui/dialogs/routing.py" line="231"/>
        <location filename="../../gui/dialogs/routing.py" line="260"/>
        <source>Invalid address: %1</source>
        <translation>Geçersiz adres: %1</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="134"/>
        <source>Give a next hop or an exit interface.</source>
        <translation>Sonraki atlama ya da çıkış arayüzü girin.</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="154"/>
        <source>Run OSPF on this device</source>
        <translation>Bu cihazda OSPF çalıştır</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="160"/>
        <source>automatic</source>
        <translation>otomatik</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="161"/>
        <source>Advertise my default route (default-information originate)</source>
        <translation>Varsayılan rotamı duyur (default-information originate)</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="165"/>
        <location filename="../../gui/dialogs/routing.py" line="197"/>
        <source>Area</source>
        <translation>Alan</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="174"/>
        <source>Add Network</source>
        <translation>Ağ Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="176"/>
        <source>Add All My Networks</source>
        <translation>Tüm Ağlarımı Ekle</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="183"/>
        <source>Apply</source>
        <translation>Uygula</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="192"/>
        <source>Process ID</source>
        <translation>Süreç numarası</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="193"/>
        <source>Router ID</source>
        <translation>Router ID</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="203"/>
        <source>Passive interfaces (no OSPF neighbours, e.g. LAN ports towards PCs):</source>
        <translation>Pasif arayüzler (OSPF komşusu aranmaz, ör. PC&apos;lere bakan LAN portları):</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/routing.py" line="301"/>
        <source>Routing — %1</source>
        <translation>Yönlendirme — %1</translation>
    </message>
</context>
<context>
    <name>VlanPanel</name>
    <message>
        <location filename="../../gui/panels/vlans.py" line="156"/>
        <source>Name</source>
        <translation>Ad</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="156"/>
        <source>In use</source>
        <translation>Kullanım</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="157"/>
        <source>VLAN name, e.g. Students</source>
        <translation>VLAN adı, ör. Ogrenciler</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="158"/>
        <source>Add / Rename</source>
        <translation>Ekle / Yeniden Adlandır</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="159"/>
        <source>Delete</source>
        <translation>Sil</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="160"/>
        <source>Assign Switch Ports…</source>
        <translation>Switch Portlarını Ata…</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="161"/>
        <source>Set Trunks Automatically</source>
        <translation>Trunk&apos;ları Otomatik Ayarla</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="162"/>
        <source>Links between switches, and towards a router with sub-interfaces, become trunks.</source>
        <translation>Switch&apos;ler arasındaki ve alt arayüzlü router&apos;a giden bağlantılar trunk yapılır.</translation>
    </message>
    <message>
        <location filename="../../gui/panels/vlans.py" line="163"/>
        <source>1) Add a VLAN. 2) Select a PC and choose its VLAN in Properties, or assign switch ports here. 3) Set the trunks automatically.</source>
        <translation>1) VLAN ekleyin. 2) Bir PC seçip Özellikler&apos;de VLAN&apos;ını seçin ya da switch portlarını buradan atayın. 3) Trunk&apos;ları otomatik ayarlayın.</translation>
    </message>
</context>
<context>
    <name>VlanPortsDialog</name>
    <message>
        <location filename="../../gui/dialogs/vlan_ports.py" line="31"/>
        <source>Assign Ports to VLAN %1 (%2)</source>
        <translation>VLAN %1 (%2) için Port Ata</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/vlan_ports.py" line="43"/>
        <source>Port</source>
        <translation>Port</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/vlan_ports.py" line="43"/>
        <source>Current</source>
        <translation>Şu an</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/vlan_ports.py" line="44"/>
        <source>Connected to</source>
        <translation>Bağlı olduğu</translation>
    </message>
    <message>
        <location filename="../../gui/dialogs/vlan_ports.py" line="53"/>
        <source>Switch</source>
        <translation>Switch</translation>
    </message>
</context>
</TS>
