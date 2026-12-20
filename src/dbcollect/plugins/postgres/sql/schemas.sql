SELECT n.nspname AS schema, c.relkind, count(*) AS relations
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'i', 'S')
GROUP BY n.nspname, c.relkind
ORDER BY n.nspname, c.relkind;
