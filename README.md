# Nova Task — Home Assistant integration

Connects your self-hosted **Nova Task** server to Home Assistant’s **To-do** lists. Each Nova Task list appears as its own to-do entity; tasks stay in sync through the server’s external HTTP API.

## What it does

- **Platform:** `todo` — one `TodoListEntity` per Nova Task list (title comes from the list name).
- **Sync:** A `DataUpdateCoordinator` polls `GET /api/external/sync` on a configurable interval (default **5 minutes**, range 1–60).
- **Features:** Create, rename, complete, delete tasks; set **due date** and **description** (mapped to Nova Task fields).
- **Auth:** Every request sends your API key in the `X-Api-Key` header. Setup validates credentials by calling the sync endpoint before saving.

Flow:

1. Config flow collects **API base URL** (e.g. `https://nova.example.com` or `http://homeassistant.local:3001`) and **API key**.
2. On success, entities are created from the lists returned in the sync payload.
3. Optional **integration options** let you change the poll interval without re-adding the integration.

If the key is rejected (HTTP 401), Home Assistant can prompt for **re-authentication** with a new key.

## Requirements

- Home Assistant **2024.x** or newer (uses the standard `todo` platform and `aiohttp`).
- A running Nova Task **API** reachable from Home Assistant (same LAN, reverse proxy, or tunnel).
- An **API key** created in the Nova Task app (keys are used for the `/api/external/*` routes).

Use a base URL with **no trailing slash**; paths such as `/api/external/sync` are appended in code.

## Installation

### HACS (recommended)

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add this repository URL, category **Integration**.
3. Install **Nova Task** and restart Home Assistant.
4. **Settings → Devices & services → Add integration → Nova Task**.

### Manual

Copy the `custom_components/nova_task` folder into your Home Assistant configuration directory:

```text
<config>/custom_components/nova_task/
```

Restart Home Assistant, then add the integration from the UI.

## Configuration

| Field | Description |
|--------|-------------|
| **API URL** | Base URL of your Nova Task server (scheme + host + optional port). |
| **API key** | Secret from Nova Task; sent as `X-Api-Key`. |

**Options** (after setup):

| Option | Description |
|--------|-------------|
| **Update interval** | Minutes between polls (1–60; default 5). |

Polling uses only the bundled sync endpoint; creating or editing a task in HA triggers the corresponding write API and then refreshes the coordinator.

## API usage (reference)

The integration talks to Nova Task’s external API:

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/external/sync` | Full snapshot (`lists` + `tasks`) — used by the coordinator and for setup validation |
| `POST` | `/api/external/tasks` | Create task |
| `PATCH` | `/api/external/tasks/{id}` | Update task |
| `DELETE` | `/api/external/tasks/{id}` | Delete task |

## Repository

Source and issues: [github.com/JonahFintzDev/nova-task-ha-integration](https://github.com/JonahFintzDev/nova-task-ha-integration)

## License

See the integration manifest and repository files bundled with the project you installed.
