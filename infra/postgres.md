# Local Postgres (dev box)
Cluster: /home/user/pgdata, port 5432, socket /tmp.
Start: `sudo -u postgres /usr/lib/postgresql/16/bin/pg_ctl -D /home/user/pgdata -l /home/user/pgdata/server.log -o "-p 5432 -k /tmp" start`
Roles: postgres/postgres (superuser), odoo/odoo (createdb). Database `paperclip` for the Paperclip spike.
