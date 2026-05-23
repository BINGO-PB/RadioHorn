from logging import getLogger
from urllib.parse import quote_plus

from dotenv import dotenv_values
from sqlmodel import Session, SQLModel, create_engine, select

logger = getLogger(__name__)
# For DB Access

class Database:
    def __init__(self, model: SQLModel = None, db="db", env: str = '.env'):
        self.credentials = dotenv_values(env)
        self.db = db
        self.uri = self.set_uri()
        self.model = model
        self.engine = None

    def set_uri(self):
        """
        Constructs and returns the URI for connecting to a PostgreSQL database.

        Args:
            credentials (dict): A dictionary containing the PostgreSQL credentials.

        Returns:
            str: The URI for connecting to the PostgreSQL database.
        """
        uri = f'postgresql+psycopg2://{self.credentials["POSTGRES_USER"]}:{quote_plus(self.credentials["POSTGRES_PASSWORD"])}@{self.db}/{self.credentials["POSTGRES_DB"]}'
        return uri

    def create_engine(self):
        """
        Creates an engine for connecting to the database.

        Returns:
            create_engine: The SQLAlchemy engine object.
        """
        engine = create_engine(self.uri)
        self.engine = engine
        return self

    def create_table(self, model: SQLModel = None) -> create_engine:
        """
        Creates a table in the database based on the provided model.

        Args:
            model (SQLModel): The model representing the table structure. Defaults to Uirapuru_Fits.

        Returns:
            create_engine: The SQLAlchemy engine object.

        """
        if model is None:
            model = self.model
        engine = create_engine(self.uri)
        model.metadata.create_all(engine)
        self.engine = engine
        return self

    def insert_records(self, records):
        with Session(self.engine) as session:
            for record in records:
                session.add(record)
            session.commit()
            session.close()

    def get_flow(self, model: SQLModel = None, filename: str = None):
        with Session(self.engine) as session:
            records = session.exec(select(model).where(model.filename == filename)).all()
            session.close()
        return records

    def get_version(self, model:SQLModel = None, filename = None, checksum:str=None):
        with Session(self.engine) as session:
            if filename:
                records_1 = session.exec(select(model).where(model.filename == filename)).all()
            if checksum:
                records_2 = session.exec(select(model).where(model.checksum == checksum)).all()
        records = [record.id for record in [*records_1, *records_2]]
        if len(records) == 0:
            return {"version": 1}
        if len(records) > 0:
            return {"version": len(records)}

    def update_flow(self, model: SQLModel = None, record: SQLModel = None):
        with Session(self.engine) as session:
            records = session.exec(select(model).where(model.filename == record.filename).order_by(model.creation_date)).all()
            if records:
                if records[-1].checksum == record.checksum:
                    logger.info(f"Flow {record.filename} has not changed")
                    return
                session.add(record)
                logger.info(f"Flow {record.filename} updated")
            else:
                session.add(record)
                logger.info(f"Flow {record.filename} inserted.")
            session.commit()
            session.close()
        return records

    def registered(self, model, checksum):
        with Session(self.engine) as session:
            records = session.exec(select(model).where(model.checksum == checksum)).all()
            session.close()
        return records

    def is_duplicate(self, model=None, filename=None, checksum=None) -> bool:
        with Session(self.engine) as session:
            statement = select(model).filter(
                (model.filename == filename) | (model.checksum == checksum)
            )
            duplicates = session.exec(statement).all()
            return duplicates

    def register_flow(self, record):
        with Session(self.engine) as session:
            session.add(record)
            session.commit()
            session.refresh(record)
        return record
