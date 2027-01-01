# Übersicht: So entsteht ein OpenShift-Cluster auf echten Servern

Du startest eine Pipeline. Sie baut für jeden Server ein eigenes Startabbild und
legt es über die Fernwartung in ein virtuelles Laufwerk ein. Der Server startet
davon, installiert sich selbst und meldet sich beim Cluster an.

## Landschaft

```mermaid
flowchart TB
  DU["Du<br/>im Browser"] -->|"startet Pipeline"| GL["GitLab<br/>Code und Pipeline"]
  GL --> RU["Runner<br/>Ansible steuert alles"]
  RU -->|"Geheimnisse"| VA["Vault"]
  RU -->|"baut Startabbilder"| HE["Helper<br/>Load Balancer und Webserver"]
  RU -->|"Abbild einlegen, einschalten"| BMC["Fernwartung der Server<br/>iDRAC, iLO, XCC ..."]
  BMC -->|"liest Abbild, 8080"| HE
  subgraph SRV["Server"]
    BO["Bootstrap<br/>nur beim Aufbau"]
    MA["Master<br/>immer 3"]
    IN["Infra<br/>optional"]
    WO["Worker<br/>mit Datenplatten"]
  end
  BMC -->|"startet"| SRV
  HE -->|"API, 6443"| MA
  HE -->|"Anwendungen, 80 und 443"| WO
  DU -->|"Konsole, 443"| HE
```

## Unterschied zum vSphere-Projekt

| Thema | vSphere | Bare Metal |
|---|---|---|
| Rechner entstehen durch | Terraform klont VMs | echte Server, Start über Fernwartung |
| Betriebssystem kommt aus | RHCOS-Template | Startabbild (ISO) je Server |
| Server wird erkannt an | VM-Name | MAC-Adresse |
| Storage | `thin-csi` vom vCenter | eigene Platten (`lvms`, `odf`) oder Storage-System |
| Terraform | ja | nein, es gibt keine VMs anzulegen |
| `plan` zeigt | Terraform-Plan | gefundene Server und Platten, die gelöscht werden |
| `destroy` | löscht VMs | schaltet Server aus, Daten bleiben auf den Platten |
| Knoten entfernen | Zeile löschen | `state: absent` ergänzen, danach Zeile löschen |

Gleich geblieben sind Pipeline, Cluster-Dateien, Vault, Zertifikate, Infra-Knoten und
Updates.

## Bausteine in einfachen Worten

| Baustein | Was er ist |
|---|---|
| Fernwartung (BMC) | Kleiner Zusatzrechner im Server mit eigenem Netzwerkanschluss. Kann den Server ein- und ausschalten und ihm ein virtuelles Laufwerk geben |
| Redfish | Die gemeinsame Sprache, die Fernwartungen vieler Hersteller verstehen |
| Startabbild (ISO) | Installations-DVD als Datei. Hier je Server eine, mit seiner IP, seinem Namen und seiner Platte |
| Ignition | Konfiguration, die ein Server beim ersten Start liest |
| Bootstrap | Hilfsrechner, der die Master beim ersten Start versorgt und danach ausgeschaltet wird |
| Bond | Zwei Netzwerkkabel, die wie eines arbeiten. Eines darf ausfallen |

## Ansible-Rollen in ihrer Reihenfolge

1. `cluster_config`: lädt und prüft die Cluster-Datei
2. `vault_secrets`: holt Geheimnisse aus Vault
3. `helper`: richtet Load Balancer und Webserver ein
4. `prerequisites`: prüft Zugangsdaten und DNS
5. `tools`: lädt `openshift-install` und `oc`
6. `install_config`, `ignition`: erzeugen die Konfiguration des Clusters
7. `boot_iso`: baut je Server ein Startabbild
8. `hardware_check`: vergleicht Server und MAC-Adressen über die Fernwartung
9. `server_boot`: legt das Abbild ein und startet die Server
10. `bootstrap`: wartet, bis die Master übernehmen; danach wird der Bootstrap ausgeschaltet
11. `csr_approve`: nimmt die neuen Knoten auf
12. `install_complete`: wartet auf den fertigen Cluster, legt Zugangsdaten in Vault ab
13. `certificates`, `infra_nodes`, `storage`: Feinschliff
14. `operators`, `gitops`: Operatoren installieren, Argo CD mit GitLab verbinden ([gitops.md](gitops.md))

Später im Betrieb: `node_scale` (Server hinzufügen/entfernen), `cluster_upgrade` (Update).
