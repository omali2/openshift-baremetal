# Hardware-Landschaft

Bare-Metal-Cluster mit 3 Mastern und 3 Workern hinter dem vorhandenen NetScaler.

![Hardware-Landschaft: Anwender gehen über den NetScaler zu 3 Mastern und 3 Workern, dazu Management-VM, Bootstrap-VM, Clusternetz und Verwaltungsnetz](hardware-landschaft.svg)

## Zu kaufen

| Anzahl | Was | Vorschlag je Server |
|---|---|---|
| 3 | Master | 16 Kerne, 64 GB RAM, 2 × 480 GB SSD (RAID 1) |
| 3 | Worker | 32 Kerne, 256 GB RAM, 2 × 480 GB SSD (RAID 1) + Datenplatten |
| 12 | Switch-Ports mit 10 oder 25 Gbit/s | 2 je Server |
| 6 | Switch-Ports für die Fernwartung | 1 je Server. Lizenz für das virtuelle Laufwerk mitbestellen |

Worauf es beim Kauf ankommt: [server-auswahl.md](server-auswahl.md)

## Vorhanden oder als VM

| Was | Größe | Aufgabe |
|---|---|---|
| NetScaler | vorhanden | Load Balancer für `api`, `api-int` und `*.apps` |
| Management-VM (RHEL 9) | 2 vCPU, 8 GB RAM, 100 GB | Webserver für die Startabbilder, `oc`, SSH |
| Bootstrap-VM | 4 vCPU, 16 GB RAM, 100 GB | nur für die Installation, danach löschen |
| DNS, NTP, GitLab, Vault | Annahme: vorhanden | zentrale Dienste |

## Regeln am NetScaler

| Port | Ziel | Hinweis |
|---|---|---|
| 6443 | Master, bei der Installation auch Bootstrap | Cluster-API |
| 22623 | Master, bei der Installation auch Bootstrap | nur intern freigeben |
| 80, 443 | Worker | Anwendungen und Konsole |

Alle Ports als TCP durchreichen, ohne TLS am NetScaler zu beenden. Den Bootstrap nehmt ihr
nach der Meldung „bootstrap-complete“ von Hand aus 6443 und 22623 heraus.

In der Cluster-Datei gehört dazu die „Variante B“ aus
[beispiel.yml.example](../clusters/beispiel.yml.example): `helper_hosts: []` und
`ocp_web_host` = Management-VM.

## Noch offen

- Die Größe der Worker ist ein Startwert.
- Anzahl und Größe der Datenplatten hängen vom Storage ab.
- Die IP-Netze sind Beispiele.
- Ob DNS, NTP, GitLab und Vault schon da sind, ist noch zu bestätigen.
