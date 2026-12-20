SELECT d.datname,
       pg_get_userbyid(d.datdba) AS owner,
       d.encoding,
       d.datcollate,
       d.datctype,
       d.datistemplate,
       d.datallowconn,
       d.datconnlimit,
       pg_database_size(d.oid) AS size_bytes
FROM pg_database d
ORDER BY d.datname;
