# OpenShift auf echten Servern (Bare Metal) mit Ansible

Installiert einen Red Hat OpenShift Cluster auf physischen Servern. Das ist die
gleiche Methode wie im vSphere-Projekt (User Provisioned Infrastructure, eine Datei je
Cluster, GitLab-Pipeline, HashiCorp Vault), nur ohne VMs und Terraform.

- **Neu hier?** Schaubild und einfache Erklärungen: [docs/uebersicht.md](docs/uebersicht.md)
- **Noch keine Server?** Worauf es beim Kauf ankommt: [docs/server-auswahl.md](docs/server-auswahl.md)
- **Hardware-Landschaft:** Schaubild und Einkaufsliste: [docs/hardware-landschaft.md](docs/hardware-landschaft.md)
- **Vor dem Start:** DNS, Netz, Load Balancer: [docs/voraussetzungen.md](docs/voraussetzungen.md)
- **Geheimnisse:** [docs/vault.md](docs/vault.md)
- **Operatoren und GitOps:** [docs/gitops.md](docs/gitops.md)

> **Achtung:** Die Installation löscht die Installationsplatte jedes eingetragenen
> Servers. Deshalb gibt es vorher einen Prüflauf (`plan`), und ihr müsst den Namen des
> Clusters zur Bestätigung eingeben (`CONFIRM_ERASE`).

## Ablauf

```
site.yml
 ├─ helper            Load Balancer (HAProxy) und Webserver (Apache)
 ├─ prerequisites     Zugangsdaten und DNS prüfen
 ├─ tools             openshift-install und oc laden
 ├─ ignition          Konfiguration des Clusters erzeugen
 ├─ boot_iso          je Server ein Startabbild: IP, Name, Platte, Ignition
 ├─ hardware_check    passen Fernwartung und MAC-Adresse zusammen?
 ├─ server_boot       Abbild einlegen, einmalig davon starten
 ├─ bootstrap         warten, Bootstrap aus dem Load Balancer nehmen und ausschalten
 ├─ csr_approve       neue Knoten aufnehmen, Abbilder auswerfen
 ├─ install_complete  auf den fertigen Cluster warten, Abbilder löschen
 ├─ certificates, infra_nodes, storage
 └─ operators, gitops Operatoren installieren, Argo CD mit GitLab verbinden
```

Server **ohne** Fernwartung (kein `bmc` in der Cluster-Datei) startet ihr von Hand. Das
Playbook zeigt an, welches Abbild auf welchen Server gehört, und wartet dann.

## Anleitung

### 1. Werkzeuge installieren (Mac oder Linux)

```bash
brew install ansible                                # Linux: sudo dnf install ansible-core
cd ~/develop/openshift-baremetal/ansible
ansible-galaxy collection install -r requirements.yml
```

`openshift-install` und `oc` lädt das Playbook selbst. Die Startabbilder werden auf dem
Helper gebaut, auf dem Mac ist dafür nichts nötig. Blockiert macOS die Programme beim
ersten Start:
`xattr -d com.apple.quarantine install/bin/openshift-install install/bin/oc`

### 2. Cluster-Datei anlegen

```bash
cp clusters/beispiel.yml.example clusters/neu.yml
```

Jeder Server ist ein Eintrag:

```yaml
worker-0:
  ip: 10.10.180.51
  mac: ["02:00:00:18:01:51", "02:00:00:18:02:51"]   # zwei MACs = Bond
  bmc: 10.10.200.51                                  # Fernwartung
  disk: /dev/disk/by-path/pci-0000:00:17.0-ata-1     # wird gelöscht
  data_disks: [/dev/disk/by-id/nvme-BEISPIEL-W0]     # für Storage
```

Das Projekt prüft die Datei sofort: doppelte IP- und MAC-Adressen, IP außerhalb des
Netzes, fehlende Angaben, genau 3 Master, genug Datenplatten für den Storage und ob ein
Webserver eingetragen ist.

**Plattennamen herausfinden:** Startet den Server einmal mit einer beliebigen
Linux-Live-DVD (oder dem RHCOS-Live-Abbild) und führt aus:

```bash
lsblk -o NAME,SIZE,MODEL,SERIAL
ls -l /dev/disk/by-id/ /dev/disk/by-path/
```

Bei gleichen Servern ist `by-path` praktisch, weil der Name überall derselbe ist.
`/dev/sda` geht auch, kann aber bei mehreren Platten wechseln.

### 3. Geheimnisse ablegen

In Vault, siehe [docs/vault.md](docs/vault.md):

```bash
export VAULT_ADDR=https://vault.example.local:8200
vault login -method=oidc
vault kv put secret/openshift/common pull_secret=@pull-secret.json \
  ssh_public_key=@$HOME/.ssh/id_ed25519.pub helper_ssh_private_key=@helper_id_ed25519
vault kv put secret/openshift/bm-dev bmc_username=ocp-installer bmc_password='...'
```

Ohne Vault: `export OCP_SECRETS_BACKEND=local`, dann
`ansible/inventory/group_vars/all/vault.yml.example` nach `vault.yml` kopieren, ausfüllen,
mit `ansible-vault encrypt` verschlüsseln und jeden Lauf mit `--ask-vault-pass` starten.

### 4. Prüfen (ändert nichts an den Servern)

```bash
cd ansible
ansible-playbook plan.yml -e cluster=bm-dev
```

Zeigt je Server Hersteller, Modell, Seriennummer, ob er läuft, und **welche Platten
gelöscht werden**. Gehört die eingetragene MAC-Adresse nicht zu dem Server hinter der
Fernwartung, bricht der Lauf ab.

### 5. Installieren

```bash
ansible-playbook site.yml -e cluster=bm-dev -e confirm_erase=bm-dev
```

Rechnet mit etwa 1,5 bis 3 Stunden, weil echte Server langsam starten. Bricht etwas ab,
denselben Befehl noch einmal starten. Antwortet die Cluster-API schon, wird dabei kein
Server erneut gelöscht.

### 6. Anmelden

```bash
export KUBECONFIG=$PWD/../install/bm-dev/auth/kubeconfig
../install/bin/oc get nodes
cat ../install/bm-dev/auth/kubeadmin-password
```

Konsole: `https://console-openshift-console.apps.<cluster>.<domain>`, Benutzer `kubeadmin`.

## GitLab-Pipeline

**Build → Pipelines → Run pipeline**, dann wählen:

| `PIPELINE_ACTION` | Läuft automatisch | Startet ihr mit ▶ | Zusätzlich angeben |
|---|---|---|---|
| `install` | `prepare`, `plan`, am Ende `storage` und `operators` | `install` | `CONFIRM_ERASE` = Clustername |
| `scale` | `scale-plan` | `scale` | bei neuen Servern `CONFIRM_ERASE` |
| `upgrade` | `upgrade-check` | `upgrade` | `UPGRADE_TYPE`, optional `UPGRADE_VERSION`, `UPGRADE_ACK` |
| `storage` | `storage` | | |
| `operators` | `operators` | | |
| `destroy` | | `destroy` | `CONFIRM_DESTROY` = Clustername |

`install` muss innerhalb von 23 Stunden nach `prepare` starten, sonst sind die
Zertifikate in den Abbildern abgelaufen.

Einrichtung:

1. Repository nach GitLab bringen.
2. Runner mit dem Tag `ocp-baremetal` bereitstellen. Er muss die Fernwartung der Server,
   den Helper, den Load Balancer und Vault erreichen (Ports:
   [docs/voraussetzungen.md](docs/voraussetzungen.md)).
3. *Settings → CI/CD → General pipelines → Timeout* auf mindestens 5 Stunden stellen.
4. Vault anbinden ([docs/vault.md](docs/vault.md)) und in GitLab `VAULT_ADDR`, bei eigener
   CA `VAULT_CACERT` (File) und `HELPER_SSH_KNOWN_HOSTS` (File, Ausgabe von
   `ssh-keyscan <helper>`) anlegen.
5. Für bm-prod die Umgebung `ocp/bm-prod` schützen und Freigaben verlangen.

Der erste Push auf `main` baut das Werkzeug-Image.

## Server hinzufügen oder entfernen

**Hinzufügen:** Server in der Cluster-Datei unter `worker` oder `infra` eintragen,
DNS-Eintrag anlegen.
**Entfernen:** beim Server `state: absent` ergänzen, die Zeile aber stehen lassen. Die
Adresse der Fernwartung wird noch gebraucht. Nach dem Lauf die Zeile löschen.

```bash
ansible-playbook scale.yml -e cluster=bm-dev -e scale_mode=plan
ansible-playbook scale.yml -e cluster=bm-dev -e confirm_erase=bm-dev
```

- Beim Entfernen werden die Anwendungen verschoben, dann wird der Server ausgeschaltet.
- Server mit `data_disks` lassen sich nur mit `-e ocp_scale_remove_storage_nodes=true`
  entfernen, weil Daten verloren gehen können.
- Haben neue Server Datenplatten, danach `storage` starten.
- **Bootstrap-Server weiterverwenden:** nach der Installation die Zeile `bootstrap`
  löschen, denselben Server als `worker-n` eintragen und `scale` starten.

## Cluster-Update (Patch und Minor)

| Art | Beispiel | Wie |
|---|---|---|
| **Patch** | 4.18.12 → 4.18.20 | im gleichen Kanal auf die neueste (oder angegebene) Version |
| **Minor** | 4.18 → 4.19 | Kanal auf `stable-4.19` umstellen, Admin-Acks setzen, Update |
| **Major** | 4 → 5 | gibt es bei OpenShift nicht als In-Place-Update. Dafür wird ein neuer Cluster gebaut und die Anwendungen werden migriert. |

Ablauf:

1. GitLab: *Run pipeline* mit `PIPELINE_ACTION=upgrade`, `UPGRADE_TYPE`
   (`patch` oder `minor`), optional `UPGRADE_VERSION`.
   Lokal: `ansible-playbook upgrade.yml -e cluster=bm-dev -e upgrade_type=patch -e upgrade_mode=check`
2. `upgrade-check` prüft und zeigt:
   - alle Cluster-Operatoren `Available` und nicht `Degraded`
   - alle MachineConfigPools aktualisiert, kein laufendes Update
   - aktuelle Version, Kanal und Zielversion
   - bei Minor: nötige **Admin-Acks** (z. B. für entfernte Kubernetes-APIs)
3. `upgrade` (manuell ▶) legt zuerst ein **etcd-Backup** auf dem ersten
   Master an (`/home/core/assets/backup`), startet das Update und wartet,
   bis Control Plane und alle Knoten fertig sind.

Bei einem Minor-Update mit Admin-Acks bricht die Prüfung ab, bis du die
Release Notes gelesen hast und `UPGRADE_ACK=true` setzt. Vor einem
Minor-Update zuerst per Patch-Update auf den neuesten Stand der aktuellen
Version gehen.

Nach dem Update in `clusters/<cluster>.yml` `ocp_release` auf die neue Version
setzen. Neue Server bekommen dann automatisch das passende Startabbild. Nach einem
Minor-Update zusätzlich `PIPELINE_ACTION=storage` starten, damit bei `odf` auch der
Storage-Operator auf den neuen Kanal wechselt.

## Cluster abschalten

```bash
ansible-playbook destroy.yml -e cluster=bm-dev
```

Schaltet alle Server hart aus. Die Daten bleiben auf den Platten. Vor dem Verkauf oder
der Rückgabe die Platten über die Fernwartung sicher löschen.

## Variablen

Standardwerte stehen in `ansible/inventory/group_vars/all/main.yml`. Ein Wert in
`clusters/<name>.yml` hat Vorrang.

| Variable | Standard | Beschreibung |
|---|---|---|
| `ocp_release` | `stable-4.18` | OpenShift-Version, für wiederholbare Installationen fest angeben |
| `ocp_node_layout` | Cluster-Datei | Server je Rolle, siehe [beispiel.yml.example](clusters/beispiel.yml.example) |
| `ocp_node_vlan` | leer | VLAN-ID bei „tagged“ Switch-Ports |
| `ocp_bond_mode` | `active-backup` | Bond-Art bei zwei MACs, oder `802.3ad` |
| `ocp_ntp_servers` | `[]` | eigene Zeitserver |
| `helper_hosts` | `[]` | RHEL-9-Rechner für Load Balancer und Webserver |
| `ocp_web_host`, `ocp_web_url` | erster Helper, Cluster-Datei | Webserver für die Startabbilder |
| `ocp_storage_type` | `lvms` | `odf`, `lvms`, `existing`, `none` |
| `ocp_wipe_data_disks` | `false` | Datenplatten beim Installieren löschen |
| `ocp_registry_storage_size` | `100Gi` | Platz für die interne Image Registry |
| `bmc_check_mac` | `true` | Abbruch, wenn MAC und Server nicht zusammenpassen |
| `bmc_validate_certs` | `false` | Zertifikat der Fernwartung prüfen |
| `bmc_boot_mode` | `UEFI` | oder `Legacy` |
| `ocp_wait_attempts`, `ocp_node_ready_minutes` | `3`, `90` | Wartezeiten bei langsamen Servern erhöhen |
| `ocp_infra_taint`, `ocp_infra_move_*` | siehe Datei | was auf Infra-Knoten läuft. Die Registry bleibt bei `odf` und `lvms` auf den Workern, weil nur dort die Volumes sind |

### Operatoren und GitOps

Alle Einstellungen: [docs/gitops.md](docs/gitops.md)

| Variable | Standard | Beschreibung |
|---|---|---|
| `ocp_operators` | `[openshift-gitops-operator]` | Operatoren, die nach dem Storage installiert werden |
| `ocp_gitops_source` | `auto` | `repo` = ein GitOps-Repository, `group` = alle Repositories einer GitLab-Gruppe |
| `vault_gitlab_path`, `ocp_gitlab_vault_keys` | leer, `gitlab_*` | wo die GitLab-Angaben in Vault stehen |

### Secrets und Zertifikate

| Variable | Standard | Beschreibung |
|---|---|---|
| `ocp_secrets_backend` | `hashicorp_vault` | `local` = Ansible-Vault/CI-Variablen statt HashiCorp Vault (auch über `OCP_SECRETS_BACKEND`) |
| `vault_kv_mount` | `secret` | KV-v2-Mount |
| `vault_common_path` | `openshift/common` | Secrets für alle Cluster |
| `vault_cluster_path` | `openshift/<cluster>` | Secrets je Cluster (haben Vorrang) |
| `vault_credentials_path` | `openshift/<cluster>/credentials` | Ziel für kubeconfig und kubeadmin-Passwort |
| `vault_auth_method` | `jwt` in GitLab, sonst `token` | Anmeldung an Vault |
| `vault_jwt_mount`, `vault_jwt_role` | `jwt`, `ocp-<cluster>` | JWT-Mount und Rolle |
| `vault_store_credentials` | `true` | Zugangsdaten nach der Installation in Vault schreiben |
| `ocp_ingress_cert_source` | `none` | `kv` = Zertifikat aus Vault-KV, `pki` = von der Vault-PKI ausstellen lassen |
| `vault_pki_mount`, `vault_pki_role`, `vault_pki_ttl` | `pki`, `openshift-ingress`, `8760h` | PKI-Einstellungen |

## Einzelne Phasen

```bash
ansible-playbook site.yml -e cluster=bm-dev --tags prereq           # nur prüfen
ansible-playbook site.yml -e cluster=bm-dev --tags ignition,iso     # Abbilder bauen
ansible-playbook site.yml -e cluster=bm-dev --tags boot -e confirm_erase=bm-dev
ansible-playbook site.yml -e cluster=bm-dev --tags bootstrap,csr,complete
ansible-playbook site.yml -e cluster=bm-dev --tags certs,infra,storage
ansible-playbook site.yml -e cluster=bm-dev --tags operators,gitops # Operatoren, GitLab
# einen einzelnen Server neu installieren (löscht seine Installationsplatte)
ansible-playbook site.yml -e cluster=bm-dev --tags boot -e confirm_erase=bm-dev \
  -e force_boot_nodes=worker-1
```

Die letzte Zeile geht nur während der Installation. Später `scale.yml` benutzen.

## Sicherheit

- Die Abbilder und `bootstrap.ign` enthalten Geheimnisse. Sie liegen in einem Verzeichnis
  mit zufälligem Namen und werden nach der Installation gelöscht.
- Die Übertragung läuft über HTTP. Deshalb Webserver und Fernwartung nur in internen
  Netzen betreiben. Der Bootstrap prüft die geladene Datei mit einer Prüfsumme.
- `install/` enthält Zugangsdaten und steht in `.gitignore`.

## Fehlersuche

| Problem | Ursache und Lösung |
|---|---|
| `plan`: Fernwartung antwortet nicht richtig | Adresse, Benutzer, Passwort prüfen; Redfish in der Fernwartung einschalten |
| „Unable to find an available VirtualMedia resource“ | Lizenz für virtuelles Laufwerk fehlt, oder ein Laufwerk ist noch über die Weboberfläche verbunden |
| Server startet das Abbild nicht | Kommt die Fernwartung an Port 8080 des Webservers? Steht der Server auf UEFI? Sonst Abbild von Hand starten |
| Server installiert sich immer wieder | Startreihenfolge in der Firmware: Installationsplatte zuerst |
| Server hat kein Netz | MAC-Adresse, VLAN und Bond-Einstellung am Switch prüfen |
| Zertifikatsfehler | Uhrzeit in der Firmware der Server prüfen |
| `lvms`/`odf` findet keine Platten | Namen in `data_disks` prüfen; gebrauchte Platten sind nicht leer (`ocp_wipe_data_disks`) |

```bash
../install/bin/openshift-install gather bootstrap --dir ../install/bm-dev \
  --bootstrap 10.10.160.20 --master 10.10.160.21
ssh core@master-0.bm-dev.example.local journalctl -b -f -u kubelet -u crio
```

## Grenzen

- Nicht abgedeckt: Installation ohne Internet (Mirror-Registry), ARM-Server, IPv6.
- Getestet: Starten, Skalieren und Abschalten gegen simulierte Fernwartungen; Startabbild
  mit dem echten Red-Hat-Abbild in einer VM. Noch nicht getestet: ein kompletter Cluster
  und echte Hardware. Storage (`lvms`, `odf`) ist nur als Vorlage geprüft.
