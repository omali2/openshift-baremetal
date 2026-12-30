# Welche Server kaufen? Worauf es ankommt

Das Projekt ist herstellerneutral. Die Punkte unten gehören in die Anfrage an
den Hersteller oder Händler.

## Die fünf wichtigsten Fragen an den Händler

1. **Kann die Fernwartung per Redfish ein ISO über HTTP einbinden, und ist die
   Lizenz dafür im Angebot?** Bei vielen Herstellern ist das „virtuelle
   Laufwerk“ eine kostenpflichtige Zusatzfunktion. Ohne sie muss jeder Server
   von Hand gestartet werden. Das geht mit diesem Projekt auch, ist aber mühsam.
2. **Ist das Modell für Red Hat Enterprise Linux 9 und OpenShift 4 zertifiziert?**
   Nachsehen im [Red Hat Ecosystem Catalog](https://catalog.redhat.com/hardware).
3. **Gibt es eine getrennte, gespiegelte Systemplatte (RAID 1)?** Sie nimmt das
   Betriebssystem auf und bleibt von den Datenplatten getrennt.
4. **Sind die Datenplatten SSD oder NVMe und einzeln sichtbar** (kein RAID, „HBA“-
   oder „Passthrough“-Modus)? Das braucht der Storage im Cluster.
5. **Zwei Netzwerkanschlüsse mit mindestens 10 Gbit/s** je Server, besser 25?

## Wie viele Server?

| Variante | Server | Geeignet für |
|---|---|---|
| Klein (`bm-dev.yml`) | 3 (Master und Worker zugleich) | Test, Entwicklung, kleine Umgebungen |
| Mittel | 3 Master + 3 Worker | Produktion |
| Groß (`bm-prod.yml`) | 3 Master + 3 Infra + ab 3 Worker | Produktion mit vielen Anwendungen |

Dazu immer:

- **1 Bootstrap-Rechner** für etwa eine bis zwei Stunden während der Installation.
  Eine VM im gleichen Netz oder ein späterer Worker reicht.
- **1 Helper** mit RHEL 9 als Load Balancer und Webserver. Eine kleine VM reicht. Für
  Produktion besser ein ausfallsicherer Load Balancer, denn fällt der Helper aus, ist
  der Cluster nicht erreichbar.

## Größe je Server

| Rolle | Untergrenze von Red Hat | Unser Vorschlag zum Kaufen |
|---|---|---|
| Master | 4 CPU-Threads, 16 GB RAM, 100 GB Platte | 16 Kerne, 64 GB RAM, 2 × 480 GB SSD (RAID 1) |
| Worker | 2 CPU-Threads, 8 GB RAM, 100 GB Platte | 32 Kerne, 256 GB RAM, 2 × 480 GB SSD (RAID 1) + Datenplatten |
| Infra | wie Worker | 16 Kerne, 64 bis 128 GB RAM, 2 × 480 GB SSD (RAID 1) |
| 3er-Cluster | Summe aus Master und Worker | 32 Kerne, 256 GB RAM, RAID 1 + Datenplatten |

Der Vorschlag ist ein Startpunkt. Wie viel ihr wirklich braucht, hängt von euren
Anwendungen ab. Master brauchen eine schnelle SSD, weil dort die
Cluster-Datenbank (etcd) läuft.

## Storage

| `ocp_storage_type` | Was ihr braucht | Fällt ein Server aus |
|---|---|---|
| `lvms` | mind. 1 Datenplatte je Server | Daten dieses Servers sind weg, bis er wieder läuft |
| `odf` | mind. 3 Server mit SSD/NVMe ab 100 GB, zusammen mind. 24, besser 30 CPUs und 72 GB RAM nur für den Storage, eigene Subscription prüfen | Anwendungen haben weiter Zugriff |
| `existing` | Storage-System (z. B. SAN/NAS) mit CSI-Treiber für OpenShift | hängt vom Storage-System ab |

Bei `odf` bleibt durch die drei Kopien ungefähr ein Drittel der gekauften
Plattengröße nutzbar.

## Fernwartung: getestete Firmware

Red Hat nennt für OpenShift 4.18 diese Stände für das virtuelle Laufwerk
([Quelle](https://github.com/openshift/openshift-docs/blob/enterprise-4.18/modules/ipi-install-firmware-requirements-for-installing-with-virtual-media.adoc);
die Liste gehört zu einer anderen Installationsart (IPI), nutzt aber dieselbe Technik):

| Hersteller | Fernwartung | Firmware |
|---|---|---|
| HPE Gen10 / Gen11 | iLO 5 / iLO 6 | ab 2.63 / ab 1.57 |
| Dell 14G / 15G / 16G | iDRAC 9 | 6.10.30.00 / 6.10.30.00, 7.10.50.00, 7.10.70.00 / 7.10.70.00 |
| Cisco UCS C-Serie, eigenständig | CIMC | ab 4.3 |

Andere Hersteller (z. B. Lenovo, Supermicro, Fujitsu) sind möglich. Dann am besten
vor dem Kauf ein Testgerät geben lassen und
`ansible-playbook plan.yml -e cluster=<name>` dagegen laufen lassen.

## Was ihr je Server notieren müsst

Sobald die Server da sind, gehören diese Angaben in die Cluster-Datei:

| Angabe | Wo ihr sie findet |
|---|---|
| MAC-Adresse der Netzwerkkarte | Lieferschein, Aufkleber oder Fernwartung |
| Adresse der Fernwartung (BMC) | legt ihr beim Einbau fest |
| Name der Installationsplatte | siehe README, Abschnitt „Plattennamen herausfinden“ |
| Namen der Datenplatten | ebenso |
