import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Plus,
  Search,
  Trash2,
  X,
  ArrowUpRight,
  RefreshCw,
  Monitor,
  Network,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import "./style.css";
import { createLatestRequest, existingSelection } from "./inventory-request";
type Host = { name: string; ip: string; id: number };
type Net = {
  name: string;
  cidr: string;
  id: number;
  vlan: number;
  capacity: number;
  hosts: Host[];
};
type Action = {
  kind: "Assign address" | "New subnet" | "Release address" | "Remove subnet";
  path: string;
  label?: string;
};
function App() {
  const [nets, set] = useState<Net[]>([]),
    [selected, pick] = useState(0),
    [query, search] = useState(""),
    [page, go] = useState(0),
    [modal, open] = useState<Action | null>(null),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  const loadLatest = useRef(createLatestRequest<Net[]>()).current;
  async function load() {
    await loadLatest(
      async () => {
        const res = await fetch("/api/inventory");
        if (!res.ok) throw Error();
        return (await res.json()) as Net[];
      },
      (data) => {
        set(data);
        pick((id) => existingSelection(id, data));
        go(0);
      },
    );
  }
  function refresh() {
    warn("");
    load().catch(() => warn("Inventory unavailable. Retry refresh."));
  }
  useEffect(refresh, []);
  function show(action: Action | null) {
    warn("");
    open(action);
  }
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!modal || busy) return;
    wait(true);
    const data = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const res = await fetch("/api/" + modal.path, {
        method: modal.label ? "DELETE" : "POST",
        headers: { "Content-Type": "application/json" },
        body: modal.label ? undefined : JSON.stringify(data),
      });
      const result = await res.json();
      if (!res.ok) {
        warn(
          typeof result.detail === "string"
            ? result.detail
            : "Check the fields and remove leading spaces.",
        );
        return;
      }
      show(null);
      pick(modal.path === "hosts" ? Number(data.net) : 0);
      search("");
      await load();
    } catch {
      warn("Connection interrupted. Refresh before retrying.");
    } finally {
      wait(false);
    }
  }
  const total = nets.reduce((s, n) => s + n.capacity, 0),
    used = nets.reduce((s, n) => s + n.hosts.length, 0);
  const rows = nets
    .filter((n) => !selected || selected === n.id)
    .flatMap((n) => n.hosts.map((h) => ({ ...h, n })))
    .filter((h) =>
      [h.name, h.ip, h.n.name, h.n.vlan]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
    );
  const pages = Math.max(1, Math.ceil(rows.length / 8));
  const field = <input required name="name" maxLength={48} autoFocus />;
  return (
    <>
      <header>
        <nav>
          <strong>
            <Layers /> Atlas
          </strong>
          <span>IP address manager</span>
          <a href="/docs" target="_blank">
            API docs <ArrowUpRight size={15} />
          </a>
        </nav>
      </header>
      <main>
        <div className="row top">
          <h1>Network overview</h1>
          <button aria-label="Refresh" onClick={refresh}>
            <RefreshCw />
          </button>
          <button
            onClick={() => show({ kind: "New subnet", path: "networks" })}
          >
            <Plus /> Subnet
          </button>
          <button
            className="primary"
            disabled={!nets.length}
            onClick={() => show({ kind: "Assign address", path: "hosts" })}
          >
            <Plus /> Assign IP
          </button>
        </div>
        {!modal && error && <p role="alert">{error}</p>}
        <section>
          <div className="summary">
            <div
              className="ring"
              style={{
                background:
                  "conic-gradient(#65e4bf " +
                  (total ? (used / total) * 100 : 0) +
                  "%,#345361 0)",
              }}
            >
              <b>{total ? Math.round((100 * used) / total) : 0}%</b>
            </div>
            <div>
              Capacity used
              <h2>
                {used} / {total}
              </h2>
              {total - used} available
            </div>
          </div>
          <article>
            <div className="row">
              <h3>Subnets · {nets.length}</h3>
              <small>Assigned / usable</small>
            </div>
            <div className="list">
              {nets.map((n) => (
                <div className="row net" key={n.id}>
                  <button
                    className="choice"
                    aria-pressed={n.id === selected}
                    onClick={() => {
                      pick(n.id === selected ? 0 : n.id);
                      go(0);
                    }}
                  >
                    <Network />
                    {n.name}
                    <code>{n.cidr}</code>
                    <progress
                      className={
                        n.hosts.length / n.capacity >= 0.85 ? "high" : ""
                      }
                      value={n.hosts.length}
                      max={n.capacity}
                    />
                    <span>
                      {n.hosts.length} / {n.capacity}
                    </span>
                  </button>
                  <button
                    aria-label={"Remove " + n.name}
                    onClick={() =>
                      show({
                        kind: "Remove subnet",
                        path: "networks/" + n.id,
                        label: n.name + " · " + n.cidr,
                      })
                    }
                  >
                    <Trash2 />
                  </button>
                </div>
              ))}
              {!nets.length && (
                <p>Create a subnet to start assigning addresses.</p>
              )}
            </div>
          </article>
        </section>
        <article>
          <div className="row tools">
            <h3>Addresses · {rows.length}</h3>
            <label className="find">
              <Search />
              <input
                aria-label="Search"
                placeholder="Search device or IP"
                value={query}
                onChange={(e) => {
                  search(e.target.value);
                  go(0);
                }}
              />
            </label>
            <select
              aria-label="Filter subnet"
              value={selected}
              onChange={(e) => {
                pick(+e.target.value);
                go(0);
              }}
            >
              <option value={0}>All subnets</option>
              {nets.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.name} · {n.cidr}
                </option>
              ))}
            </select>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {["Device", "IPv4 address", "Subnet", "VLAN", "Action"].map(
                    (x) => (
                      <th key={x}>{x}</th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {rows.slice(page * 8, page * 8 + 8).map((h) => (
                  <tr key={h.id}>
                    <td>
                      <Monitor />
                      {h.name}
                    </td>
                    <td>
                      <code>{h.ip}</code>
                    </td>
                    <td>{h.n.name}</td>
                    <td>
                      <em>VLAN {h.n.vlan}</em>
                    </td>
                    <td>
                      <button
                        onClick={() =>
                          show({
                            kind: "Release address",
                            path: "hosts/" + h.id,
                            label: h.ip + " · " + h.name,
                          })
                        }
                      >
                        Release
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && <p>No matching addresses.</p>}
          <div className="row bottom">
            <small>
              Page {page + 1} of {pages}
            </small>
            <button
              aria-label="Previous"
              disabled={!page}
              onClick={() => go(page - 1)}
            >
              <ChevronLeft />
            </button>
            <button
              aria-label="Next"
              disabled={page + 1 >= pages}
              onClick={() => go(page + 1)}
            >
              <ChevronRight />
            </button>
          </div>
        </article>
        {modal && (
          <dialog
            ref={(d) => {
              if (d && !d.open) d.showModal();
            }}
            onCancel={() => show(null)}
          >
            <form onSubmit={submit}>
              <div className="row">
                <h3>{modal.kind}</h3>
                <button
                  type="button"
                  aria-label="Close"
                  onClick={() => show(null)}
                >
                  <X />
                </button>
              </div>
              {modal.label ? (
                <p>{modal.label} — This cannot be undone.</p>
              ) : modal.path === "hosts" ? (
                <>
                  <label>Device name{field}</label>
                  <label>
                    Subnet
                    <select name="net" defaultValue={selected || nets[0]?.id}>
                      {nets.map((n) => (
                        <option value={n.id} key={n.id}>
                          {n.name} · {n.cidr}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    IPv4 address
                    <input
                      name="ip"
                      placeholder="Automatic · first available"
                    />
                  </label>
                </>
              ) : (
                <>
                  <label>Subnet name{field}</label>
                  <label>
                    IPv4 CIDR
                    <input name="cidr" required placeholder="10.0.0.0/24" />
                  </label>
                  <label>
                    VLAN ID
                    <input
                      name="vlan"
                      required
                      type="number"
                      min="1"
                      max="4094"
                    />
                  </label>
                </>
              )}
              {error && <p role="alert">{error}</p>}
              <button className="primary" disabled={busy}>
                {modal.kind === "New subnet" ? "Create subnet" : modal.kind}
              </button>
            </form>
          </dialog>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
