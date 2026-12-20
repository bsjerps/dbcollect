SELECT pid, usename, application_name, client_addr::text AS client_addr,
       state, sync_state, replay_lag::text AS replay_lag
FROM pg_stat_replication
ORDER BY pid;

SELECT slot_name, plugin, slot_type, database, active, restart_lsn::text AS restart_lsn
FROM pg_replication_slots
ORDER BY slot_name;
