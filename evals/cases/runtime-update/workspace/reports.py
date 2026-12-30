"""Build the query behind a customer's saved report."""
from sqlalchemy import Column, Date, Integer, MetaData, Numeric, String, Table, select

orders = Table(
    "orders",
    MetaData(),
    Column("id", Integer, primary_key=True),
    Column("placed_on", Date),
    Column("region", String),
    Column("total", Numeric(12, 2)),
    schema="customer",
)


def report_query(columns, since):
    """columns: list of (column name, heading typed by the customer)."""
    picked = [orders.c[name].label(heading) for name, heading in columns]
    return select(*picked).where(orders.c.placed_on >= since).order_by(orders.c.id)


def run_report(engine, customer_schema, columns, since):
    options = {"schema_translate_map": {"customer": customer_schema}}
    with engine.connect().execution_options(**options) as connection:
        return connection.execute(report_query(columns, since)).mappings().all()
