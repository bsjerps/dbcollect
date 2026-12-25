DBCollect - Oracle Database Info Collector
======================

![logo](https://github.com/bsjerps/dbcollect/blob/master/artwork/dbcollect-logo.png)


## Online manuals

Detailed manuals for _dbcollect_ are available here:
- [DBCollect Manuals](https://dbcollect.dirty-cache.com)
- [Quickstart](https://dbcollect.dirty-cache.com/quickstart/)

## Legacy support

Currently, Version 1.20.7 is the last version to support non-Linux platfoms or Python 2. New releases will only support Python 3.6 or higher, and only Linux.

## Description

_dbcollect_ is a metadata collection tool for database hosts, providing workload and config data for:

- LoadMaster (The advanced DB workload analyzer tool I have developed - more info TBD)
- Dell LiveOptics (Oracle feature now obsolete)
- Dell internal database sizing tool (obsolete)

It is written in Python 3.6 or higher and runs on Linux. Component plugins
collect host and product-specific data when that plugin is detected. The Linux
plugin always runs and gathers OS configuration files, system command output,
custom systemd units and drop-in overrides from `/etc/systemd`,
and SAR/Sysstat data under the `linux/` ZIP prefix. The NMON plugin collects
NMON reports under the `nmon/` ZIP prefix when `--nmon` is set. Oracle is a
plugin and still collects instance metadata plus AWR or Statspack reports. The
Proxmox plugin collects version, cluster, VM, storage, and report output plus
core `/etc/pve` configuration when a Proxmox VE node is detected. The Docker
plugin collects engine version, daemon configuration, inspect data for
containers, images, networks, and volumes, volume sizes, plus Compose files
when Docker is detected. The PostgreSQL plugin collects `psql --version`,
per-cluster files (`pg_hba.conf`, `pg_ident.conf`, `postgresql.conf`,
`postgresql.auto.conf`) under `postgres/cluster_<port>/config`, and packaged
SQL inventory queries when a native PostgreSQL server process is running.
Containerized PostgreSQL is collected by running dbcollect inside the container. Additional
plugins for MinIO (Silo) and Trino are present as
detection stubs and will gain full collectors later.

The results are collected in a ZIP file named (default):
`/tmp/dbcollect-<hostname>-<timestamp>.zip`

For the advanced analyzer (LoadMaster), send the entire ZIP file (via secure FTP or other means).

## Collected data

- Host system configuration (CPU type, memory, storage, ...) under `linux/`, including custom systemd units and drop-in override files from `/etc/systemd`
- Host performance data (SAR/Sysstat under `linux/`, or NMON under `nmon/` when `--nmon` is set)
- Oracle configuration for each instance (various details from system tables)
- Oracle AWR reports (for a default period of 10 days for each instance) or (alternatively) Statspack
- Proxmox commands (`pveversion -v`, `pvecm status`, `qm list --full`, `pvesm status`, `pvereport`), `/etc/pve` files (`corosync.conf`, `storage.cfg`, `datacenter.cfg`), and VM configs (`/etc/pve/nodes/*/qemu-server/*.conf`) when a Proxmox VE node is detected
- Docker commands (`docker version`, `docker info`, container/image/network/volume lists, `docker compose ls`), inspect output for containers, images, networks, and volumes, `du -ms` size for each volume mountpoint, daemon and systemd files (`/etc/docker/daemon.json`, `docker.service`), and Compose files referenced by stacks when Docker is detected
- PostgreSQL `psql --version`, per-cluster files (`pg_hba.conf`, `pg_ident.conf`, `postgresql.conf`, `postgresql.auto.conf`) under `postgres/cluster_<port>/config`, and SQL inventory output when a native PostgreSQL server process is running. Containerized PostgreSQL is collected by running dbcollect inside the container
- Plugin detection markers for MinIO (Silo) and Trino when those components are present

## License

*dbcollect* is licensed under GPLv3. See `COPYING` for more info or go to [GPLv3+ License Info](https://www.gnu.org/licenses/gpl-3.0.html)

## Author

Bart Sjerps (bart &lt;at&gt; dirty-cache &lt;dot&gt; com) - with great contributions from others
