from app import database

with database() as db:
    if db.execute("SELECT count(*) FROM nets").fetchone()[0]:
        raise SystemExit("Demo requires an empty inventory.")
    for i, (name, count) in enumerate([
        ("Engineering", 23), ("Studio", 14), ("Infrastructure", 27), ("Guest Wi-Fi", 8)
    ], 1):
        prefix = f"10.24.{i}."
        key = db.execute("INSERT INTO nets(name,cidr,vlan) VALUES(?,?,?)",
                         (name, prefix + "0/27", i * 10)).lastrowid
        for j in range(count):
            device = ["gateway", "switch", "laptop", "desktop", "printer"][j % 5]
            db.execute("INSERT INTO hosts(net,ip,name) VALUES(?,?,?)",
                       (key, prefix + str(j+1), f"{device}-{i}{j+1:02}"))
