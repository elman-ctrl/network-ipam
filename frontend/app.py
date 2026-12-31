import os
import sqlite3
from contextlib import contextmanager
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="Atlas IPAM")
DEFAULT_DB = str(Path(__file__).resolve().with_name("atlas.db"))


@contextmanager
def database():
    db = sqlite3.connect(os.getenv("IPAM_DB", DEFAULT_DB))
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS nets(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, cidr TEXT, vlan INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS hosts(
                id INTEGER PRIMARY KEY AUTOINCREMENT, net INTEGER REFERENCES nets(id),
                ip TEXT UNIQUE, name TEXT)""")
            yield db
    finally:
        db.close()


class Named(BaseModel):
    name: str = Field(min_length=1, max_length=48, pattern=r"^\S.*$")


class Network(Named):
    cidr: str
    vlan: int = Field(ge=1, le=4094)


class Host(Named):
    net: int
    ip: str = ""


@app.get("/api/inventory")
def inventory():
    with database() as db:
        return [dict(n, capacity=IPv4Network(n["cidr"]).num_addresses - 2,
                     hosts=[dict(h) for h in db.execute(
                         "SELECT * FROM hosts WHERE net=? ORDER BY id DESC", (n["id"],))])
                for n in db.execute("SELECT * FROM nets ORDER BY id")]


@app.post("/api/networks", status_code=201)
def create(item: Network):
    try:
        network = IPv4Network(item.cidr)
        if not 8 <= network.prefixlen <= 30:
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Enter an aligned IPv4 subnet from /8 to /30.")
    with database() as db:
        for row in db.execute("SELECT cidr FROM nets"):
            if network.overlaps(IPv4Network(row[0])):
                raise HTTPException(409, "Overlaps " + row[0])
        cursor = db.execute("INSERT INTO nets(name,cidr,vlan) VALUES(?,?,?)",
                            (item.name, str(network), item.vlan))
        return {"id": cursor.lastrowid}


@app.post("/api/hosts", status_code=201)
def assign(item: Host):
    with database() as db:
        row = db.execute("SELECT cidr FROM nets WHERE id=?", (item.net,)).fetchone()
        if not row:
            raise HTTPException(404, "Subnet no longer exists.")
        network = IPv4Network(row[0])
        used = {r[0] for r in db.execute("SELECT ip FROM hosts WHERE net=?", (item.net,))}
        if item.ip:
            try:
                ip = IPv4Address(item.ip)
            except ValueError:
                raise HTTPException(422, "Invalid IPv4 address.")
            if not network.network_address < ip < network.broadcast_address:
                raise HTTPException(422, "Select a usable address in this subnet.")
            if str(ip) in used:
                raise HTTPException(409, "Address already assigned.")
        else:
            ip = next((h for h in network.hosts() if str(h) not in used), None)
            if ip is None:
                raise HTTPException(409, "Subnet full.")
        cursor = db.execute("INSERT INTO hosts(net,ip,name) VALUES(?,?,?)",
                            (item.net, str(ip), item.name))
        return {"id": cursor.lastrowid, "ip": str(ip)}


def remove(table, key):
    with database() as db:
        try:
            if not db.execute(f"DELETE FROM {table} WHERE id=?", (key,)).rowcount:
                raise HTTPException(404, "Record no longer exists.")
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Release all addresses first.")
    return {"deleted": key}


@app.delete("/api/hosts/{key}")
def release(key: int):
    return remove("hosts", key)


@app.delete("/api/networks/{key}")
def drop(key: int):
    return remove("nets", key)


app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "dist"), html=True, check_dir=False))
