import sqlite3
con = sqlite3.connect("/mnt/c[REDACTED_PATH]")
cur = con.cursor()
print("== largest 15 downloads ==")
for r in cur.execute("select target_path, total_bytes, datetime(start_time/1000000-11644473600,'unixepoch') from downloads order by total_bytes desc limit 15"):
    print(r)
print("== yudi/miui hits ==")
for r in cur.execute("select target_path, total_bytes from downloads where lower(target_path) like '%yudi%' or lower(target_path) like '%miui%' or target_path like '%TMHCNXM%'"):
    print(r)
print("== url chains for big files ==")
try:
    for r in cur.execute("select d.target_path, u.url from downloads d join downloads_url_chains u on d.id=u.id where d.total_bytes > 500000000"):
        print(r)
except Exception as e:
    print("chain query failed:", e)
