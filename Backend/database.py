from sqlalchemy import create_engine, text

engine = create_engine("postgresql+psycopg://ledger:ledger@localhost:5432/ledger")

if __name__ == "__main__":
    # Reading a connection
    with engine.connect() as connection:
        print(connection.execute(text("select 1")).scalar())