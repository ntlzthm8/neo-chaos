<div align="center">

# neo-chaos

**AWX-orchestrated chaos experiments with Ansible, ChaosBlade, Kubernetes and Zabbix**

[![Ansible/AWX](https://img.shields.io/badge/Ansible%20%2F%20AWX-orchestration-EE0000?logo=ansible&logoColor=white)](https://www.ansible.com/)
[![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![ChaosBlade](https://img.shields.io/badge/ChaosBlade-1.7.1-F26B38)](https://github.com/chaosblade-io/chaosblade)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

</div>

`neo-chaos` is a reference workflow for running controlled host and Kubernetes faults. AWX chains small Ansible job templates, while `set_stats` passes experiment IDs, target hosts and timestamps to stop and reporting jobs. ChaosBlade executes faults; Zabbix supplies metrics; the report branch generates graphs and publishes an HTML report. Deployment and reporting are optional integrations, not requirements for the core fault lifecycle.

> [!CAUTION]
> These playbooks intentionally degrade systems. Use a dedicated inventory, explicit limits and tested recovery procedures. Never point example values at production.

## Workflow

```mermaid
flowchart LR
    A["install_chaos"] --> B["exp_*.yml"]
    B --> C["pause_task"]
    C --> D["stop_exp"]
    D --> E["health_check"]
    E --> F["create_graph"]
    F --> G["create_html → report_host"]
    B -. "set_stats: IDs, name, targets" .-> D
    A -. "set_stats: workflow time" .-> F
    B -. "experiment metadata" .-> G
```

Core scenarios cover CPU, memory, disk, process, JVM and network faults on hosts, plus pod and node faults in Kubernetes. Each `exp_*.yml` binds scenario inputs to a command from [`vars/blade_opt.yml`](vars/blade_opt.yml); the shared executor stores the ChaosBlade ID per target host so recovery can destroy the matching experiment.

## Versions

| Component | Project baseline |
| --- | --- |
| ChaosBlade | `1.7.1`; the official Linux AMD64 archive is downloaded separately |
| Ansible/AWX | Supplied by the controller/Execution Environment and not pinned here |
| Python | `3.12+` recommended on the controller/reporting host |
| Requests | `2.34.2`, pinned in `requirements.txt` |
| Matplotlib | `3.11.0`, pinned in `requirements.txt` |
| Kubernetes, Zabbix | Environment integrations; versions are not pinned by this repository |

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

cp inventory.example.yml inventory.yml
cp vars/project.example.yml vars/project.yml
cp files/kubeconfig.example files/kubeconfig  # Kubernetes only

curl -L \
  https://github.com/chaosblade-io/chaosblade/releases/download/v1.7.1/chaosblade-1.7.1-linux-amd64.tar.gz \
  -o files/chaosblade.tar.gz
echo "4433b64a8e87f2b51a65365a10374efd652391ad67af7710aae159a66dbc2d6b  files/chaosblade.tar.gz" \
  | sha256sum -c -
```

The local ChaosBlade archive is required by `install_chaos.yml` and is ignored by Git. Edit the copied configuration files, keep credentials out of Git, then inspect the inventory and run the preparation job:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml install_chaos.yml -e @vars/project.yml
```

Run the complete lifecycle through AWX: independent CLI processes do not persist `set_stats` artifacts for the later stop/report playbooks. Create job templates for the playbooks in the workflow diagram and connect them in that order. Enable launch-time inventory/variables where a scenario requires an explicit target. Put SSH, Zabbix, kubeconfig and deployment secrets in AWX Credentials or encrypted inventory, not in project files. Downstream workflow jobs receive `set_stats` artifacts automatically.

## Inventory contract

The project expects these inventory groups:

| Group | Purpose |
| --- | --- |
| `local` | ChaosBlade installation and Kubernetes command runner; despite the historical name, it may be remote |
| `chaosvictim` | Bare-metal/VM fault targets and optional deployment targets |
| `test-k8s` | Applies Kubernetes group variables to the runner host |
| `report_host` value | Exact inventory host used to publish HTML reports and graph assets |

Start from [`inventory.example.yml`](inventory.example.yml). Use AWX limits for an additional safety boundary.

## Variable contract

[`vars/project.example.yml`](vars/project.example.yml) is the complete external-input example. Existing variables are retained; values may come from inventory, `group_vars`, a vars file, an AWX survey or a Credential.

| Area | Variables |
| --- | --- |
| Installation | `blade_platform`, `blade_install_path` |
| Kubernetes access | `kubeconfig_name`, `kubeconfig_source`, `namespace` |
| Workflow timing | `warm_time`, `baseline_window_minutes` |
| Zabbix | `zabbix_url`, `zabbix_user`, `zabbix_password`, `graph_items`, `ignored_item_ids` |
| HTML publication | `http_report_server`, `http_report_folder`, `report_host` |
| Health check | `checking_host`, `checking_port`, `checking_time` |
| Host load/disk | `percent_to_load`, `mem_load_percent`, `disk_path`, `disk_fill_percent`, `disk_fill_reserve_mb` |
| Process/JVM | `process_name`, `process_regexp`, `oom_area`, `wild_mode` |
| Network | `net_loss_percent`, `net_loss_exclude`, `net_loss_target_ip`, `net_loss_interface`, `net_delay_time`, `net_delay_target_ip`, `net_delay_target_port`, `net_delay_local_port`, `interface` |
| Kubernetes targets | `pod_labels`, `node_name` |
| Deployment paths | `deploy_wlst_path`, `deploy_script_path`, `deploy_artifact_path` |
| Deployment connection | `deploy_admin_host`, `deploy_admin_port`, `deploy_admin_user`, `deploy_admin_password` |
| Deployment request | `deploy_name`, `deploy_application_name`, `deploy_target`, `deploy_timeout`, `deploy_use_plan`, `deploy_plan_path`, `deploy_extra_argument` |

The workflow itself publishes these artifacts; users should not predefine them:

| Producer | Artifacts |
| --- | --- |
| `install_chaos` | `workflow_started_at`, `workflow_started_epoch` |
| `exp_*` | `chaosblade_experiment_ids`, `experiment_name`, `experiment_target_hosts` |
| `exp_java_oom` | `chaosblade_java_prepare_ids` |

`zabbix_password` and `deploy_admin_password` are secret-bearing variables. Tasks that consume them use `no_log`; they still belong in a secret store.

## Project layout

```text
exp_*.yml                 scenario entrypoints
install_chaos.yml         ChaosBlade preparation
stop_exp.yml              fault rollback by per-host experiment ID
create_graph.yml          Zabbix graph generation
create_html.yml           report publication
roles/explib/blade_exp    shared fault executor
roles/commons             installation, recovery and integrations
vars/blade_opt.yml        ChaosBlade command catalog
```

## License

Project code is available under the [MIT License](LICENSE). The separately downloaded ChaosBlade archive remains subject to its upstream Apache License 2.0; other third-party assets retain their own licenses.
