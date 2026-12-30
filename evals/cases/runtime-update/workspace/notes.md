# Notes for the update round

Services
- portal: Django 6.0.10 on Python 3.14, public. The per-site cache middleware keeps pages in Redis
  for 24 hours. Surveyors upload elevation rasters through a ModelForm on the Survey model; its
  raster column is a RasterField (PostGIS) declared without further options.
- reports: SQLAlchemy 2.0.58 with psycopg2, for signed-in customers. Every customer has its own
  schema. reports.py builds the queries; customers name the columns of their reports themselves.
- Both services encrypt stored access tokens with Fernet (cryptography 50.0.2). The key is read from
  a file and passed on as it is, including the line break at the end.

Database
- One production cluster, PostgreSQL 18.7. All connections go through PgBouncer 1.26.1
  (pgbouncer.ini), which the office network and the hosted services can reach.
- About 40 login roles, some of them for contractors. Role changes are made by hand in psql.
- Database windows in 2027: 16 February, 18 May, 17 August, 16 November. Restarting PgBouncer
  outside a window takes a notice to customers one day ahead.

Where things are
- psql on production needs the VPN and an account on the jump host.
- The restore drill took place on 17 November. The log with the times is in the operations wiki
  (needs the company network). The target is two hours.
