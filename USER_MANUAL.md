# Wi-Fi Network Manager — User Manual

Welcome to **Wi-Fi Network Manager**, a multi-site asset inventory, GIS mapping, live status monitoring, and MikroTik reconciliation platform.

---

## 1. Getting Started (First-Time Setup)

1. **Open the App**: Go to `http://localhost:5173/` in your browser (or your server's network URL).
2. **Create Your First Site**:
   - Click **Sites** in the left sidebar (or **+ Add Your First Site** on the Dashboard).
   - Click **Add Site** and fill in:
     - **Site Name** *(required)* — e.g., `North Campus` or `Estate Phase 1`
     - **Site Code / Tag Prefix** *(required, max 16 chars)* — e.g., `NC` or `EP1`
     - **Location / Address** — city, street, or landmark
     - **Uplink ISP / Provider & Capacity (Mbps)** — e.g., `Fibre ISP`, `300`
     - **Default Map Latitude / Longitude** — used to center the map before routers have GPS pins
   - Click **Create Site**.

---

## 2. Switching Between Sites

At the top of the left sidebar is the **Active Site** dropdown:
- Select **All Sites** to view combined stats, inventory, map pins, and outages across every site.
- Select a specific site (e.g., `NC · North Campus`) to scope **Dashboard**, **Inventory**, **Map**, and **Monitor** to that site only.
- You can also click **Focus This Site** on any card in the **Sites** page.

---

## 3. Managing Router Inventory

Open **Inventory** from the sidebar to view, search, and manage all routers.

### Adding a Router
1. Click **Add Router**.
2. Select the **Site** and enter:
   - **Tag ID** *(required, unique per site)* — physical sticker/label ID (e.g., `NC-001`)
   - **Router Name** *(required, unique per site)* — logical name (e.g., `BlockA-3F-02`)
   - **BSSID 2.4GHz** & **Management IP** — radio MAC and IP used for live ping monitoring
   - **Building / Landmark**, **Floor / Pole**, **Hardware Model**, **SSID**
   - **GPS Latitude & Longitude** — required for the router to appear on the **Map**
   - **Power Source** — type any label or pick a suggestion (`Grid-A`, `Grid-B`, `Grid-C`, `Solar`, `Generator`, `UPS`, `Unknown`)
   - **Power Chain Order #** — position in the power daisy chain (`1` = closest to power source)
   - **Upstream Router** — select the parent router that feeds data to this unit (leave `None (root)` for top-level routers)
3. Click **Create Router**.

### Uploading a Photo, Editing, or Deleting
In the **Actions** column of any router row:
- **Edit** (pencil icon): Update any field.
- **Upload Photo** (upload icon): Attach an installation photo directly from your computer or phone camera. Photos appear in Map popups.
- **Delete** (trash icon): Remove the router record.

### Filtering & Searching
Use the top bar to search by **name, tag, IP, or BSSID**, or filter by **Building**, **Power Source**, and **Status** (`ONLINE`, `OFFLINE`, `UNKNOWN`).

---

## 4. Using the Interactive Map & Blast Radius

Open **Map** from the sidebar:
- **Color Modes**: Toggle **Color by power** (groups markers by power source) or **Color by status** (green = online, red = offline, grey = unknown).
- **Topology Lines**: Check **Show topology lines** to draw dashed links from each router to its **Upstream Router**.
- **Inspect & Blast Radius**: Click any router pin to open its popup (photo, IP, BSSID, power source, status, parent). At the same time, all downstream routers that depend on it highlight in **red**, and a **Blast Radius** banner at the bottom-left tells you how many routers would go offline if that unit fails.

---

## 5. Live Monitoring & Telegram Alerts

Open **Monitor** from the sidebar:
- The backend automatically pings every router that has a **Management IP** every **60 seconds** (configurable via `PING_INTERVAL_SECONDS` in `backend/.env`).
- **Offline Routers** appear in a red alert panel at the top with their site code, tag, location, IP, and **Last seen** timestamp.
- Toggle **Auto-refresh (60s)** or click **Refresh** to update immediately.

### Enabling Telegram Outage Alerts
1. Create a bot with `@BotFather` on Telegram and copy the bot token.
2. Copy `backend/.env.example` to `backend/.env` and set:
   ```env
   TELEGRAM_BOT_TOKEN=your-bot-token-here
   TELEGRAM_CHAT_ID=your-chat-id-here
   ```
3. Restart the backend server. Whenever a router switches between `ONLINE` and `OFFLINE`, an instant alert is sent to your Telegram chat.

---

## 6. MikroTik ARP & DHC

P Reconciliation

Open **MikroTik** from the sidebar to extract IP-to-MAC mappings from your gateway:
1. On your MikroTik router, run `/ip arp print` and `/ip dhcp-server lease print`.
2. Paste the raw text outputs into the **ARP Table Export** and **DHCP Leases Export** boxes.
3. Click **Parse & Reconcile** to merge matching MAC addresses with their IP, interface, and hostname.
4. Click **Export CSV** to download `mikrotik_reconciled.csv`.
