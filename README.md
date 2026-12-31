# Atlas · Network IPAM

A local IPv4 address manager for a small network lab. Register subnets with VLAN IDs, assign specific addresses or claim the first free host, and search the inventory by IP, device, subnet name or VLAN.

![Desktop inventory with four example subnets](template/previews/preview-1360.png)

[Mobile layout](template/previews/preview-375.png) · [API implementation](frontend/app.py) · [Concurrency tests](frontend/test_app.py)

## Start with Docker

```sh
docker compose up --build -d
docker compose exec atlas python demo.py
```

Open [the dashboard](http://127.0.0.1:8173) or [interactive REST docs](http://127.0.0.1:8173/docs). The optional demo command requires an empty inventory. It inserts 72 fictional assignments across four /27 networks. Stop with `docker compose down`. The named volume persists.

## Try an allocation

1. Click **Subnet** and add Lab, 192.0.2.0/30, VLAN 75.
2. Select Lab, click **Assign IP** and enter a device name. Leave the IP blank to claim 192.0.2.1.
3. Request that same IP again. The API returns HTTP 409. A second automatic allocation gets 192.0.2.2 and fills the subnet.
4. Release both assignments before removing Lab.

## Local development

Use Python 3.12 and Node 24. From the repository root on Linux or macOS run

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r frontend/requirements.txt
pnpm install --frozen-lockfile
pnpm run build
python -m unittest discover -s frontend -v
node --experimental-strip-types --test frontend/inventory-request.test.mjs
python frontend/demo.py
pnpm dev
```

Rebuild after editing React. The local default database is `frontend/atlas.db`, regardless of the working directory, so the demo command and `pnpm dev` use the same inventory. Set `IPAM_DB` to an absolute path to choose another SQLite file (and use the same value for both commands). Tests create temporary databases.

If you ran a previous version from the repository root, it may have created a separate `atlas.db` there. That file is not moved or merged automatically. Back it up first, then set `IPAM_DB` to its absolute path if you want to use that inventory.

If multiple inventory reads overlap, only the most recently started request can update the display or report an error. A refresh that removes the selected subnet resets the filter to All subnets. The frontend request-ordering tests run in CI; optional browser regression `python frontend/browser_refresh.py` requires Python Playwright and Chromium and intercepts only synthetic inventory responses (set `APP_URL` and `CHROMIUM_PATH`).

## Design and limits

FastAPI serves the compiled React client and JSON endpoints from one origin. SQLite serializes validation and allocation with BEGIN IMMEDIATE. A unique IP constraint prevents duplicate assignments. Foreign keys prevent deletion of occupied networks. The concurrency test races six requests against two usable addresses.

One routing domain is supported. IPv4 prefixes /8 through /30 must be aligned and disjoint even on different VLANs. VLAN IDs are metadata and can repeat. Capacity excludes network and broadcast addresses. Assign gateways explicitly. Utilization reflects recorded assignments only. Atlas does not scan devices or control DHCP.

This single-operator demo has no authentication or TLS. Keep it on localhost with synthetic data. The /docs UI loads Swagger assets from a CDN.
