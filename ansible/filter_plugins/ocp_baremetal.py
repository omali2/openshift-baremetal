"""Filter für das Bare-Metal-Projekt.

ocp_parse_layout:      ocp_node_layout -> Knotenliste + Fehlerliste
ocp_network_keyfiles:  NetworkManager-Dateien für einen Knoten
"""
import ipaddress
import re
import uuid

ROLES = ("master", "infra", "worker")
MAC_RE = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")
NAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
KNOWN_KEYS = {"ip", "mac", "disk", "data_disks", "bmc", "bmc_system", "state"}


def _as_list(value):
    if not value:
        return []
    return [str(v) for v in value] if isinstance(value, (list, tuple)) else [str(value)]


def _node(role, defaults, raw):
    merged = dict(defaults or {})
    merged.update(raw or {})
    return {
        "role": role,
        "ip": str(merged.get("ip") or ""),
        # YAML liest manche MACs als Zahl, daher prüft die Regex unten den Text
        "macs": [m.lower().replace("-", ":") for m in _as_list(merged.get("mac"))],
        "disk": str(merged.get("disk") or ""),
        "data_disks": _as_list(merged.get("data_disks")),
        "bmc": str(merged.get("bmc") or ""),
        "bmc_system": str(merged.get("bmc_system") or ""),
        "boot": "redfish" if merged.get("bmc") else "manual",
        "state": str(merged.get("state") or "present"),
    }, sorted(set(merged) - KNOWN_KEYS)


def ocp_parse_layout(layout, machine_cidr, gateway, storage_type):
    """Liefert {'nodes': {...}, 'absent': {...}, 'errors': [...]}."""
    errors, nodes = [], {}
    layout = layout or {}

    entries = []
    if layout.get("bootstrap"):
        entries.append(("bootstrap", "bootstrap", {}, layout["bootstrap"]))
    for role in ROLES:
        spec = layout.get(role) or {}
        for name, raw in (spec.get("nodes") or {}).items():
            entries.append((str(name), role, spec.get("defaults"), raw))
    for role in sorted(set(layout) - set(ROLES) - {"bootstrap"}):
        errors.append(f"Unbekannte Rolle '{role}' (erlaubt: bootstrap, master, infra, worker)")

    try:
        net = ipaddress.ip_network(str(machine_cidr))
    except ValueError as exc:
        return {"nodes": {}, "absent": {}, "errors": [f"ocp_machine_network_cidr: {exc}"]}
    try:
        if ipaddress.ip_address(str(gateway)) not in net:
            errors.append(f"Gateway {gateway} liegt nicht im Netz {net}")
    except ValueError:
        errors.append(f"ocp_node_gateway '{gateway}' ist keine gültige IP-Adresse")

    seen = {"IP": {}, "MAC": {}, "BMC": {}}

    def unique(kind, value, name):
        other = seen[kind].setdefault(value, name)
        if other != name:
            errors.append(f"{name}: {kind} {value} wird schon von {other} benutzt")

    for name, role, defaults, raw in entries:
        if name in nodes:
            errors.append(f"{name}: Name doppelt vergeben")
            continue
        node, unknown = _node(role, defaults, raw)
        nodes[name] = node
        if unknown:
            errors.append(f"{name}: unbekannte Angabe {', '.join(unknown)} (erlaubt: {', '.join(sorted(KNOWN_KEYS))})")
        if not NAME_RE.match(name):
            errors.append(f"{name}: Name darf nur Kleinbuchstaben, Ziffern und '-' enthalten")
        try:
            addr = ipaddress.ip_address(node["ip"])
            if addr not in net:
                errors.append(f"{name}: IP {addr} liegt nicht im Netz {net}")
            elif addr in (net.network_address, net.broadcast_address) or str(addr) == str(gateway):
                errors.append(f"{name}: IP {addr} ist Netz-, Broadcast- oder Gateway-Adresse")
            unique("IP", node["ip"], name)
        except ValueError:
            errors.append(f"{name}: '{node['ip']}' ist keine gültige IP-Adresse")
        if not node["macs"]:
            errors.append(f"{name}: mac fehlt")
        for mac in node["macs"]:
            if not MAC_RE.match(mac):
                errors.append(f"{name}: '{mac}' ist keine gültige MAC-Adresse (Schreibweise \"aa:bb:cc:dd:ee:ff\", mit Anführungszeichen)")
            unique("MAC", mac, name)
        if len(set(node["macs"])) != len(node["macs"]):
            errors.append(f"{name}: gleiche MAC mehrfach angegeben")
        if not node["disk"].startswith("/dev/"):
            errors.append(f"{name}: disk fehlt oder beginnt nicht mit /dev/ (Installationsplatte)")
        for disk in node["data_disks"]:
            if not disk.startswith("/dev/disk/by-"):
                errors.append(f"{name}: data_disks '{disk}' muss ein fester Name unter /dev/disk/by-id/ oder by-path/ sein")
        if node["disk"] in node["data_disks"]:
            errors.append(f"{name}: Installationsplatte {node['disk']} steht auch in data_disks")
        if node["bmc"]:
            unique("BMC", node["bmc"] + node["bmc_system"], name)
        if node["state"] not in ("present", "absent"):
            errors.append(f"{name}: state muss present oder absent sein")
        if node["state"] == "absent" and role not in ("infra", "worker"):
            errors.append(f"{name}: state: absent ist nur für infra und worker erlaubt")

    present = {n: v for n, v in nodes.items() if v["state"] != "absent"}
    absent = {n: v for n, v in nodes.items() if v["state"] == "absent"}
    masters = [n for n, v in present.items() if v["role"] == "master"]
    if len(masters) != 3:
        errors.append(f"Es müssen genau 3 Master eingetragen sein (gefunden: {len(masters)})")

    storage_nodes = [n for n, v in present.items() if v["data_disks"]]
    for n in storage_nodes:
        if present[n]["role"] not in ("worker", "master"):
            errors.append(f"{n}: data_disks sind nur auf worker- oder master-Knoten vorgesehen")
    if any(v["role"] in ("worker", "infra") for v in present.values()):
        for n in storage_nodes:
            if present[n]["role"] == "master":
                errors.append(f"{n}: data_disks auf Mastern nur in einem Cluster ohne Worker und Infra")
    if storage_type == "odf" and len(storage_nodes) < 3:
        errors.append(f"ocp_storage_type odf braucht mindestens 3 Knoten mit data_disks (gefunden: {len(storage_nodes)})")
    if storage_type == "lvms" and not storage_nodes:
        errors.append("ocp_storage_type lvms braucht mindestens 1 Knoten mit data_disks")
    if storage_type not in ("odf", "lvms", "existing", "none"):
        errors.append(f"ocp_storage_type '{storage_type}' unbekannt (odf, lvms, existing, none)")
    return {"nodes": present, "absent": absent, "errors": errors}


def _keyfile(sections):
    out = []
    for title, values in sections:
        out.append(f"[{title}]")
        out.extend(f"{k}={v}" for k, v in values.items())
        out.append("")
    return "\n".join(out)


def ocp_network_keyfiles(node, fqdn, cidr, gateway, dns, search, vlan=None, bond_mode="active-backup"):
    """NetworkManager-Dateien: eine MAC = eine Karte, mehrere MACs = Bond, optional VLAN."""

    def uid(part):
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{part}.{fqdn}"))

    prefix = ipaddress.ip_network(str(cidr)).prefixlen
    ip_on = [
        ("ipv4", {
            "method": "manual",
            "address1": f"{node['ip']}/{prefix},{gateway}",
            "dns": "".join(f"{d};" for d in dns),
            "dns-search": f"{search};",
            "may-fail": "false",
        }),
        ("ipv6", {"method": "disabled"}),
    ]
    ip_off = [("ipv4", {"method": "disabled"}), ("ipv6", {"method": "disabled"})]
    base_ip = ip_off if vlan else ip_on
    files = []

    if len(node["macs"]) > 1:
        bond = {"mode": bond_mode, "miimon": "100"}
        if bond_mode == "802.3ad":
            bond["xmit_hash_policy"] = "layer3+4"
        files.append(("bond0", [
            ("connection", {"id": "bond0", "uuid": uid("base"), "type": "bond",
                            "interface-name": "bond0", "autoconnect": "true",
                            "autoconnect-slaves": "1"}),
            ("bond", bond),
        ] + base_ip))
        for i, mac in enumerate(node["macs"]):
            files.append((f"bond0-port{i}", [
                ("connection", {"id": f"bond0-port{i}", "uuid": uid(f"port{i}"), "type": "ethernet",
                                "autoconnect": "true", "master": uid("base"), "slave-type": "bond"}),
                ("ethernet", {"mac-address": mac.upper()}),
            ]))
    else:
        files.append(("lan0", [
            ("connection", {"id": "lan0", "uuid": uid("base"), "type": "ethernet", "autoconnect": "true"}),
            ("ethernet", {"mac-address": node["macs"][0].upper()}),
        ] + base_ip))

    if vlan:
        files.append((f"vlan{vlan}", [
            ("connection", {"id": f"vlan{vlan}", "uuid": uid("vlan"), "type": "vlan",
                            "interface-name": f"vlan{vlan}", "autoconnect": "true"}),
            ("vlan", {"flags": "1", "id": str(vlan), "parent": uid("base")}),
        ] + ip_on))
    return [{"name": f"{n}.nmconnection", "content": _keyfile(s)} for n, s in files]


class FilterModule:
    def filters(self):
        return {
            "ocp_parse_layout": ocp_parse_layout,
            "ocp_network_keyfiles": ocp_network_keyfiles,
        }
