#!/bin/bash
# $1 = county zip URL. Prints schema only.
set -x
mkdir -p /tmp/mt && cd /tmp/mt
curl -sSL -o c.zip "$1" && unzip -o -q c.zip && ls -la
chmod -R 777 /tmp/mt
PW="P$(openssl rand -hex 10)a!"
docker run -d --name sql -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$PW" -v /tmp/mt:/data mcr.microsoft.com/mssql/server:2022-latest
set +x
Q() { docker exec sql /opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P "$PW" -y 0 -W -h -1 -Q "$1"; }
for i in $(seq 1 60); do Q "SELECT 1" >/dev/null 2>&1 && break; sleep 3; done
MDF=$(ls /tmp/mt/*.mdf | head -1 | xargs basename)
Q "CREATE DATABASE c ON (FILENAME='/data/$MDF') FOR ATTACH_REBUILD_LOG"
echo "== tables"
Q "SET NOCOUNT ON; USE c; SELECT s.name+'.'+t.name+' '+CAST(SUM(p.rows) AS varchar) FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.partitions p ON p.object_id=t.object_id AND p.index_id IN (0,1) GROUP BY s.name,t.name ORDER BY SUM(p.rows) DESC"
echo "== columns"
Q "SET NOCOUNT ON; USE c; SELECT TABLE_SCHEMA+'.'+TABLE_NAME+': '+STRING_AGG(CAST(COLUMN_NAME+':'+DATA_TYPE AS nvarchar(max)), ' | ') FROM INFORMATION_SCHEMA.COLUMNS GROUP BY TABLE_SCHEMA,TABLE_NAME"
docker logs sql 2>&1 | grep -iE 'error|attach' | tail -5
