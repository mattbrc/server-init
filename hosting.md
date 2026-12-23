# Give an app a domain

Start with a working web app on `127.0.0.1:3000`, such as the [PM2 demo](services.md). Choose **one** public route per example. A domain with Cloudflare DNS can use any of the three. Caddy is the shortest direct route. A tunnel is useful when you want to keep inbound web ports closed.

Run server commands as `deploy` via `ssh vps-admin` or `ssh pi-admin`. For a home Pi, use the private preview or [Cloudflare Tunnel](#cloudflare-tunnel). The direct hosting examples assume a VPS with a public IP. Replace `app.example.com` everywhere. Check the app before changing DNS.

```bash
curl -fsS http://127.0.0.1:3000/
sudo ss -lntp
```

Expect only `127.0.0.1:3000` for this app. Fix any `0.0.0.0:3000` or `[::]:3000` listener in the app itself. Leave port 3000 closed in both firewalls. Other users on the server can reach loopback, so sensitive routes still need authentication. Never publish an agent session, development server, debug console or PM2 control interface.

## Private preview

For a preview, skip DNS and all public routes. On **your computer**, use `pi` in place of `vps` for a Raspberry Pi. Keep this SSH connection open and visit [localhost on port 8080](http://127.0.0.1:8080/). Stop the tunnel with Ctrl-C.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8080:127.0.0.1:3000 vps
```

## Direct hosting prerequisites

**Skip this section for Cloudflare Tunnel.** For Caddy or Nginx, use a fresh host with no proxy already on ports 80 or 443. Back up any existing config before editing.

1. Create an `A` record for `app` pointing to the VPS public IPv4 address. Add `AAAA` only for working public IPv6. With Cloudflare DNS use **DNS only** for this setup. It exposes the origin IP.
2. Check `getent ahosts app.example.com` against the intended addresses and remove stale records. Allow TCP 80 and 443 in the Hetzner firewall for the address families you publish. Preserve the SSH rule.
3. Keep UFW closed to web traffic until you've configured your chosen proxy. Run the following **when instructed below**.

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw status verbose
```

## Caddy

[Caddy handles certificate issuance, renewal and HTTPS redirects](https://caddyserver.com/docs/automatic-https). Install the Ubuntu package and replace the stock `/etc/caddy/Caddyfile`. The global option disables the [local admin API](https://caddyserver.com/docs/caddyfile/options#admin) so other accounts on this machine cannot reconfigure Caddy over loopback. This example uses a brief restart for config changes.

```bash
sudo apt install caddy
sudo cp --update=none /etc/caddy/Caddyfile /etc/caddy/Caddyfile.original
sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
{
    admin off
}

app.example.com {
    reverse_proxy 127.0.0.1:3000
}
EOF
sudo caddy fmt --overwrite /etc/caddy/Caddyfile
sudo -u caddy caddy validate --config /etc/caddy/Caddyfile
```

After validation succeeds, stop the stock site with `sudo systemctl stop caddy`, open UFW as above, then start Caddy.

```bash
sudo systemctl enable --now caddy
sudo journalctl -u caddy -n 40 --no-pager
```

For a second app, point another hostname at the same server and append a second site block with a different loopback port. Keep a single global block at the top. Validate and run `sudo systemctl restart caddy`. Continue to [verification](#verify-and-troubleshoot).

## Nginx and Certbot

Use this alternative when you prefer managing Nginx sites. The following assumes a fresh Ubuntu install. Disable only the stock default symlink. The [WebSocket forwarding](https://nginx.org/en/docs/http/websocket.html) map belongs at HTTP scope and is needed only once across sites.

```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo unlink /etc/nginx/sites-enabled/default
sudo tee /etc/nginx/sites-available/app >/dev/null <<'EOF'
map $http_upgrade $app_connection {
    default upgrade;
    '' close;
}

server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    listen [::]:80;
    server_name app.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $app_connection;
    }
}
EOF
sudo ln -s /etc/nginx/sites-available/app /etc/nginx/sites-enabled/app
sudo nginx -t && sudo systemctl enable --now nginx && sudo systemctl reload nginx
```

Once the site passes validation, open UFW as above. Immediately request the certificate and redirect HTTP. Wait for HTTPS before sending credentials. [Certbot](https://certbot.eff.org/instructions?ws=nginx&os=snap) edits the site configuration.

```bash
sudo certbot --nginx --redirect -d app.example.com
sudo nginx -t
sudo systemctl enable --now certbot.timer
sudo certbot renew --dry-run
```

## Cloudflare Tunnel

This route connects `cloudflared` directly to the app. Keep inbound 80, 443 and 3000 closed for a tunnel-only host. If Caddy also serves public sites, keep the private app off those public routes and use a separate loopback port for it. If egress is restricted, allow [Cloudflare Tunnel traffic](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/) on outbound TCP and UDP 7844, plus DNS and HTTPS.

1. Add your domain to Cloudflare. For a private dashboard, **first** configure a [Cloudflare Access self-hosted application](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) covering the exact hostname with an explicit allow policy. A published route alone is public.
2. In [Networking → Tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/), create a remotely managed tunnel. Use only the token from the connector command. The steps below replace the dashboard's service installation command.
3. Install from [Cloudflare's APT repository](https://pkg.cloudflare.com/). Verify the installed binary path is `/usr/bin/cloudflared` and the [token-file flag](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/run-parameters/#token-file) is supported.

```bash
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o ~/cloudflare-main.gpg &&
sudo install -m 644 ~/cloudflare-main.gpg /usr/share/keyrings/cloudflare-main.gpg
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' |
  sudo tee /etc/apt/sources.list.d/cloudflared.list
sudo apt update && sudo apt install cloudflared
readlink -f "$(command -v cloudflared)"
cloudflared tunnel run --help | grep token-file
```

Keep the [connector token](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/remote-tunnel-permissions/) out of shell history, process arguments and Git. Paste only the token at the hidden prompt. This command replaces the stored token if repeated.

```bash
sudo install -d -m 700 /etc/cloudflared
sudo bash -c 'umask 077; read -rsp "Tunnel token: " token && echo && test -n "$token" && printf "%s" "$token" > /etc/cloudflared/token'
```

Use [systemd credentials](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#LoadCredential=ID:PATH) to provide the token to an unprivileged service. Check there is no existing connector service before creating this one.

```bash
sudo tee /etc/systemd/system/cloudflared.service >/dev/null <<'EOF'
[Unit]
Description=Cloudflare Tunnel
After=network-online.target
Wants=network-online.target

[Service]
DynamicUser=yes
LoadCredential=token:/etc/cloudflared/token
ExecStart=/usr/bin/cloudflared tunnel --no-autoupdate run --token-file %d/token
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
ProtectHome=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
sudo chmod 644 /etc/systemd/system/cloudflared.service
sudo systemd-analyze verify /etc/systemd/system/cloudflared.service
sudo systemctl daemon-reload
sudo systemctl enable --now cloudflared
sudo journalctl -u cloudflared -n 40 --no-pager
```

Wait for a healthy connector. Under **Routes → Add route → Published application**, select `app.example.com` with service type **HTTP** and URL `127.0.0.1:3000`. Let Cloudflare create the DNS record. Resolve any conflicting A, AAAA or CNAME records first. For a private app, test both a denied visitor and an allowed user. Rotate exposed tokens, disconnect stale connectors, update the local file and restart the service.

## Verify and troubleshoot

From your computer, test the exact hostname. Expect your app over HTTPS or an Access challenge for a restricted site. Direct sites should redirect HTTP to HTTPS.

```bash
curl -I http://app.example.com/
curl -i https://app.example.com/
```

- **502** — Check `curl http://127.0.0.1:3000/` on the server, then the app process, port and proxy logs.
- **Certificate failure** — Check DNS including IPv6, both firewalls and the proxy logs. Leave port 80 open for direct HTTP validation.
- **Taking a site down** — Remove the proxy site or tunnel route and its DNS record. Close 80 and 443 in both firewalls if no direct sites need them. Confirm SSH still works.
