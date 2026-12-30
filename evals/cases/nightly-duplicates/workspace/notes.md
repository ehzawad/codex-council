- Finance reported that some days show too much revenue.
- The shop writes placed_at in UTC as ISO text. Many orders share the same second.
- The finance database is a managed PostgreSQL in another region. Its operator changed the
  connection pooler on 27 December.
- The job runs once a night from cron on one machine.
