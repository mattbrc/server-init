# PostgreSQL for a local app

**Already installed PostgreSQL through [Server Init](installer.md)?** The `appsvc` role and `myapp` database are ready. Skip creation and go to [connecting your app](#3-connect-a-nodejs-app) and [testing backups](#4-back-up-and-rehearse-recovery).

For a **fresh Ubuntu Server 24.04 LTS** VPS or Pi running the app and database together. This uses the Ubuntu PostgreSQL 16 package and a Unix socket. The app can restart without a password file. Keep port 5432 closed in UFW, the provider firewall and your router.

This example gives one Linux account, `appsvc`, ownership of one database, `myapp`. Every process running as `appsvc` can read and modify it. Use separate Linux users, Postgres roles and databases for unrelated apps. If you're managing an existing cluster, inspect it and back it up first. **Changing the listening settings below disconnects TCP clients across that cluster.**

## 1. Install and check the cluster

Connect with `ssh vps-admin` or `ssh pi-admin`. Run all admin blocks as `deploy`. If `id appsvc` fails, create the service account from [step 1 of the PM2 guide](services.md#1-create-a-service-account). You can skip Node and PM2 for a non-Node app. Return to `deploy` before continuing.

```bash
id appsvc
sudo apt update && sudo apt install postgresql
sudo systemctl enable --now postgresql
pg_lsclusters
```

Expect one online cluster, version `16`, name `main`, port `5432`. If yours differs, stop and identify the right cluster first. On a new host dedicated to local apps, disable [TCP listeners](https://www.postgresql.org/docs/16/runtime-config-connection.html) and restart that cluster.

```bash
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -c "ALTER SYSTEM SET listen_addresses = ''"
sudo systemctl restart postgresql@16-main
pg_isready -h /var/run/postgresql -p 5432
sudo ss -lnt 'sport = :5432'
```

Expect `accepting connections` on the socket and no TCP listener. [Ubuntu's local default](https://ubuntu.com/server/docs/how-to/databases/install-postgresql/) is [peer authentication](https://www.postgresql.org/docs/16/auth-peer.html). The kernel supplies the Linux username. Keep peer authentication enabled.

## 2. Create the app database once

These commands create an unprivileged login role, give it ownership of `myapp` and revoke default public access. The owner can run migrations and delete its own data. Reserve the `postgres` superuser for admin tasks.

```bash
sudo -u postgres createuser --no-superuser --no-createdb --no-createrole appsvc
sudo -u postgres createdb --owner=appsvc myapp
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -c 'REVOKE ALL ON DATABASE myapp FROM PUBLIC'
sudo -u appsvc psql -X -d myapp -c 'SELECT current_user, current_database(), inet_server_addr();'
```

Expect `appsvc`, `myapp` and an empty server address. For an interactive SQL shell, use `sudo -u appsvc psql -X -d myapp`. Exit with `\q`. To check isolation, run the next command as `deploy`. It **should fail** with a peer authentication error.

```bash
sudo -u dev psql -X -w -U appsvc -d myapp -c 'SELECT current_user;'
```

## 3. Connect a Node.js app

As `appsvc`, in the project directory, add `pg` with `npm install pg` if needed. Keep the dependency in the project's manifest and lockfile. Test with [node-postgres](https://node-postgres.com/features/connecting) from that directory.

```bash
node <<'JS'
const { Pool } = require('pg')
const pool = new Pool({
  host: '/var/run/postgresql',
  database: 'myapp',
  user: 'appsvc',
  port: 5432,
  max: 5
})
pool.query('SELECT current_database() AS db, current_user AS role')
  .then(({ rows }) => console.log(rows[0]))
  .catch(error => { console.error(error.message); process.exitCode = 1 })
  .finally(() => pool.end())
JS
```

Reuse the pool configuration in your app. Keep one pool per process and close it on shutdown. If your app uses standard Postgres environment variables, set `PGHOST=/var/run/postgresql`, `PGDATABASE=myapp`, `PGUSER=appsvc` and `PGPORT=5432`. Remove conflicting TCP URLs. Ensure the app retries initial connections during boot. After a reboot, check `pg_lsclusters` and the app's logs.

## 4. Back up and rehearse recovery

Return to `deploy`. Create a private [custom-format dump](https://www.postgresql.org/docs/16/app-pgdump.html). The admin shell writes the file so the running app cannot overwrite it. Check the command succeeds before using the archive.

```bash
umask 077
mkdir -p ~/backups
dump="$HOME/backups/myapp-$(date -u +%Y%m%dT%H%M%SZ).dump"
sudo -u appsvc pg_dump -Fc -d myapp > "$dump" &&
pg_restore --list "$dump" | head
```

Encrypt and copy successful backups off the machine regularly. The dump covers one database. Keep the account creation instructions and system configuration separately.

For a [restore test](https://www.postgresql.org/docs/16/app-pgrestore.html), use the same admin shell and a new database name. Only restore trusted archives. The following leaves `myapp` untouched and skips the restore if creation fails.

```bash
test_db="restore_$(date -u +%Y%m%d%H%M%S)"
sudo -u postgres createdb --owner=appsvc "$test_db" &&
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -c "REVOKE ALL ON DATABASE $test_db FROM PUBLIC" &&
sudo -u appsvc pg_restore --exit-on-error --no-owner -d "$test_db" < "$dump" &&
sudo -u appsvc psql -X -d "$test_db" -c '\dt'
```

Check a known row count or application query against the restored database. Confirm the generated name with `echo "$test_db"` and remove only that disposable copy with `sudo -u postgres dropdb --interactive "$test_db"`. Schedule backups and test restores before relying on this setup for important data.
