# Cluster-Definitionen

Eine Datei je Cluster. Der Dateiname ist die Cluster-ID für Ansible
(`-e cluster=<name>`) und GitLab (`CLUSTER=<name>`).

| Datei | Zweck |
|---|---|
| `beispiel.yml.example` | ausführlich kommentierte Vorlage |
| `bm-dev.yml` | kleinster sinnvoller Cluster: 3 Server |
| `bm-prod.yml` | 9 Server mit Infra-Knoten und ausfallsicherem Storage |

Neuen Cluster anlegen: Vorlage kopieren, Werte eintragen und den Namen in
`.gitlab-ci.yml` bei `CLUSTER.options` ergänzen. Die Namen beginnen mit `bm-`,
damit sie sich in Vault nicht mit den vSphere-Clustern überschneiden.
