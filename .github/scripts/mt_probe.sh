#!/bin/bash
# $1 = county zip URL. Prints schema only.
set -x
mkdir -p /tmp/mt && cd /tmp/mt
curl -sSL -o c.zip "$1" && unzip -o -q c.zip && ls -la
chmod -R 777 /tmp/mt; set +x
PW="P$(openssl rand -hex 10)a!"
docker run -d --name sql -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$PW" -v /tmp/mt:/data mcr.microsoft.com/mssql/server:2022-latest
Q() { docker exec sql /opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P "$PW" -y 0 -Q "$1"; }
for i in $(seq 1 60); do Q "SELECT 1" >/dev/null 2>&1 && break; sleep 3; done
MDF=$(ls /tmp/mt/*.mdf | head -1 | xargs basename)
Q "CREATE DATABASE c ON (FILENAME='/data/$MDF') FOR ATTACH_REBUILD_LOG"
echo "== tables"
Q "SET NOCOUNT ON; USE c; SELECT s.name+'.'+t.name+' '+CAST(SUM(p.rows) AS varchar) FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.partitions p ON p.object_id=t.object_id AND p.index_id IN (0,1) GROUP BY s.name,t.name ORDER BY SUM(p.rows) DESC"
echo "== columns"
Q "SET NOCOUNT ON; USE c; SELECT TABLE_SCHEMA+'.'+TABLE_NAME+': '+STRING_AGG(CAST(COLUMN_NAME+':'+DATA_TYPE AS nvarchar(max)), ' | ') FROM INFORMATION_SCHEMA.COLUMNS GROUP BY TABLE_SCHEMA,TABLE_NAME"
docker logs sql 2>&1 | grep -iE 'error|attach' | tail -5
echo "== stats"
for q in \
 "SELECT 'sys', CONVERT(varchar,RefreshDate,120), '' FROM SystemInfo" \
 "SELECT 'county', County, COUNT(*) FROM Property GROUP BY County" \
 "SELECT 'ptax', CAST(TaxYear AS varchar), COUNT(*) FROM Property GROUP BY TaxYear" \
 "SELECT 'atax', CAST(TaxYear AS varchar), COUNT(*) FROM Assessment GROUP BY TaxYear" \
 "SELECT 'ftax', CAST(TaxYear AS varchar), COUNT(*) FROM FinalVal GROUP BY TaxYear" \
 "SELECT 'rtax', CAST(TaxYear AS varchar), COUNT(*) FROM Res GROUP BY TaxYear" \
 "SELECT 'proptype', PropType, COUNT(*) FROM Property GROUP BY PropType ORDER BY 3 DESC" \
 "SELECT 'cat', ISNULL(PropCategory,'')+'/'+ISNULL(PropSubCategory,'')+' '+ISNULL(PropSubCategory_Desc,''), COUNT(*) FROM Property GROUP BY PropCategory,PropSubCategory,PropSubCategory_Desc ORDER BY 3 DESC" \
 "SELECT 'restype', ResType, COUNT(*) FROM Res GROUP BY ResType ORDER BY 3 DESC" \
 "SELECT 'style', ISNULL(Style,'')+' '+ISNULL(Style_Desc,''), COUNT(*) FROM Res GROUP BY Style,Style_Desc ORDER BY 3 DESC" \
 "SELECT 'rclass', r.ClassCode+' '+ISNULL(c.Description,''), COUNT(*) FROM Res r LEFT JOIN ClassCodes c ON c.Code=r.ClassCode GROUP BY r.ClassCode,c.Description ORDER BY 3 DESC" \
 "SELECT 'aclass', a.ClassCode+' '+ISNULL(c.Description,''), COUNT(*) FROM Assessment a LEFT JOIN ClassCodes c ON c.Code=a.ClassCode GROUP BY a.ClassCode,c.Description ORDER BY 3 DESC" \
 "SELECT 'cdu', ISNULL(CDU,'')+' '+ISNULL(CDU_Desc,''), COUNT(*) FROM Res GROUP BY CDU,CDU_Desc ORDER BY 3 DESC" \
 "SELECT 'grade', Grade, COUNT(*) FROM Res GROUP BY Grade ORDER BY 3 DESC" \
 "SELECT 'city', Addr_City, COUNT(*) FROM Property GROUP BY Addr_City ORDER BY 3 DESC" \
 "SELECT 'resper', CAST(n AS varchar), COUNT(*) FROM (SELECT PropertyID,TaxYear,COUNT(*) n FROM Res GROUP BY PropertyID,TaxYear) x GROUP BY n" \
 "SELECT TOP 3 'geo', GeoCode, PropertyID FROM Property" \
 "SELECT 'sfla', CAST(MIN(SFLA) AS varchar)+'..'+CAST(MAX(SFLA) AS varchar), CAST(AVG(SFLA) AS int) FROM Res WHERE SFLA>0" \
 "SELECT 'heated', CAST(AVG(HeatedArea) AS varchar), SUM(CASE WHEN HeatedArea>0 THEN 1 ELSE 0 END) FROM Res" \
 ; do Q "SET NOCOUNT ON; USE c; $q" | grep -v 'Changed database' | head -40; done
