SELECT spcname,
       pg_get_userbyid(spcowner) AS owner,
       pg_tablespace_location(oid) AS location,
       pg_tablespace_size(oid) AS size_bytes
FROM pg_tablespace
ORDER BY spcname;
