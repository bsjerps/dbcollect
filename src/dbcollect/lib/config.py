"""
config.py - DBCollect configuration/settings
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

DBCOLLECT_LOG     = '/tmp/dbcollect.log'
ROOTQUEUE_TIMEOUT = 10  # must be lower than the workqueue timeout
WORKQUEUE_TIMEOUT = 120 # must exceed max OS command timeout (60s)

versioninfo = {
    'author': "Bart Sjerps <info@dirty-cache.com>",
    'copyright': "Copyright 2025, Bart Sjerps",
    'license': "GPLv3+, https://www.gnu.org/licenses/gpl-3.0.html",
    'version': "1.20.7"
}

linux_config = {
    'commands': {
        'id': 'id',
        'lscpu': 'lscpu',
        'lsscsi': 'lsscsi',
        'lsmod': 'lsmod',
        'dmesg': 'dmesg',
        'ps_ef': 'ps -ef',
        'ps_faux': 'ps faux',
        'ps_long': 'ps -eo pid,ppid,lstart,cputimes,etimes,flags,nlwp,vsz,rss,drs,trs,sz,sched,policy,args',
        'df_PT': 'df -PT',
        'ip_links': 'ip -o link show',
        'ip_addrs': 'ip -o addr show',
        'sysctl': 'sysctl -a',
        'sar_v': 'sar -V',
        'numactl_hw': 'numactl --hardware',
        'numactl_show': 'numactl --show',
        'lspci': 'lspci',
        'lsblk_b': 'lsblk -b',
        'lsblk_el6': 'lsblk -PbnDo name,maj:min,kname,type,label,size,fstype,sched',
        'lsblk_long': 'lsblk -PbnDo name,maj:min,kname,type,label,size,fstype,sched,wwn,hctl,pkname,serial,vendor,model',
        'rpm_packages': 'rpm -qa --queryformat %{name}|%{version}|%{release}|%{summary}\\n',
        'rpm_packages_long': 'rpm -qa --queryformat %{name}|%{version}|%{release}|%{vendor}|%{packager}|%{distribution}|%{size}|%{url}|%{summary}\\n',
        'rpm_packages_desc': 'rpm -qa --queryformat %{name}|%{version}|%{release}|%{description}\\n',
        'dpkg_l': 'dpkg -l',
        'systemctl_units': 'systemctl list-units',
        'systemctl_timers': 'systemctl list-timers',
        'sysstat_timer': 'systemctl show sysstat-collect.timer',
        'multipath_t': 'multipath -t',
    },
    'rootcommands': {
        'multipath_ll': 'multipath -ll',
        'vgs': 'vgs --separator \t --units m --nosuffix -o +fmt,uuid',
        'pvs': 'pvs --separator \t --units m --nosuffix -o +uuid,missing,in_use',
        'lvs': 'lvs --separator \t --units m --nosuffix -o +uuid,stripes,stripe_size,chunk_size',
        'dmidecode': 'dmidecode',
        'lshw_short': 'lshw -short',
        'lshw': 'lshw',
        'lshw_json': 'lshw -json',
        #'rpm_va': 'rpm -Va',
    },
    'files': [
        '/proc/cmdline',
        '/proc/cpuinfo',
        '/proc/meminfo',
        '/proc/filesystems',
        '/proc/partitions',
        '/proc/devices',
        '/proc/mounts',
        '/proc/mdstat',
        '/proc/modules',
        '/proc/misc',
        '/proc/uptime',
        '/proc/self/limits',
        '/etc/os-release',
        '/etc/system-release',
        '/etc/issue',
        '/etc/motd',
        '/etc/multipath.conf',
        '/etc/nsswitch.conf',
        '/etc/oratab',
    ],
}
