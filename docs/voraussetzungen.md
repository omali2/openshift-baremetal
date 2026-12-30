# Voraussetzungen

Diese Punkte müssen vor der Installation erfüllt sein. „Prüft das Projekt“ heißt:
Der Lauf bricht mit einer klaren Meldung ab, bevor ein Server gelöscht wird.

Beispielwerte: Cluster `bm-dev`, Domain `example.local`, Netz `10.10.160.0/24`.

## 1. DNS (prüft das Projekt)

| Eintrag | Ziel |
|---|---|
| `api.bm-dev.example.local` | Load Balancer |
| `api-int.bm-dev.example.local` | Load Balancer |
| `*.apps.bm-dev.example.local` | Load Balancer |
| `bootstrap`, `master-0` ... `worker-n` `.bm-dev.example.local` | eigene IP, A und PTR |

## 2. Netz

| Von | Nach | Port | Wofür |
|---|---|---|---|
| Runner / Installer-Rechner | Fernwartung der Server (BMC) | 443 | Server starten und ausschalten |
| Runner | Helper | 22, 8080 | einrichten, Abbilder prüfen |
| Runner | Load Balancer | 6443 | Cluster steuern |
| Runner | Vault, `mirror.openshift.com` | 8200, 443 | Geheimnisse, Werkzeuge |
| **Fernwartung (BMC)** | **Webserver** | **8080** | **Startabbild lesen, wird oft vergessen** |
| Bootstrap | Webserver | 8080 | `bootstrap.ign` laden |
| Server | Load Balancer | 6443, 22623 | Cluster-API, eigene Konfiguration |
| Server untereinander | alle Knoten | alle | Clusternetz |
| Helper | `rhcos.mirror.openshift.com` | 443 | Original-Startabbild |
| Server | `quay.io`, `registry.redhat.io` u. a. | 443 | Container-Images |
| Server | DNS, Zeitserver | 53, 123 | Namen, Uhrzeit |

- Fernwartung und Cluster gehören in getrennte Netze.
- Der Switch-Port liefert das Clusternetz ohne VLAN-Markierung („untagged“). Sonst
  `ocp_node_vlan` setzen.
- Bei zwei MAC-Adressen je Server gilt `ocp_bond_mode`. `active-backup` geht ohne
  Einstellung am Switch, `802.3ad` braucht dort LACP.
- Im Clusternetz ist kein DHCP nötig, alle Adressen sind fest.

## 3. Load Balancer

| Port | Ziel | Wofür |
|---|---|---|
| 6443 | Bootstrap + Master | API |
| 22623 | Bootstrap + Master | Konfiguration der Knoten, nur intern freigeben |
| 80, 443 | Infra + Worker (ohne beide: Master) | Anwendungen und Konsole |

Mit `helper_hosts` richtet das Projekt das ein und nimmt den Bootstrap danach heraus.
Bei einem eigenen Load Balancer macht ihr beides selbst.

## 4. Helper / Webserver

- RHEL 9 mit gültiger Subscription, SSH-Zugang als `root`.
- Etwa 1,3 GB freier Platz je Server unter `/var/www` und 2 GB unter `/var/lib`.
- Bei eigenem Webserver (`ocp_web_host`): SSH-Zugang und Paket `coreos-installer`.

## 5. Server

- UEFI-Start eingestellt, Uhrzeit in der Firmware auf UTC und richtig.
- Startreihenfolge: Installationsplatte zuerst. Das Abbild wird nur einmalig gestartet.
- Benutzer in der Fernwartung mit Rechten für „virtuelles Laufwerk“ und „Ein/Aus“.
- Gebrauchte Server: Datenplatten müssen leer sein, sonst `ocp_wipe_data_disks: true`.
- Auswahl neuer Server: [server-auswahl.md](server-auswahl.md)

## 6. Zugang

- Pull-Secret von https://console.redhat.com/openshift/install/pull-secret
- SSH-Schlüsselpaar für den Benutzer `core`
- Beides und die Zugangsdaten der Fernwartung in Vault, siehe [vault.md](vault.md)
