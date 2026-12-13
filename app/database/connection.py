import ssl
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings

BASE_DIR = Path(__file__).resolve().parents[2]
CA_CERT_PATH = BASE_DIR / "certs" / "isrgrootx1.pem"
ssl_context = ssl.create_default_context(cafile=str(CA_CERT_PATH))
DB_URL = settings.DB_URL.replace("mysql+asyncmy://", "mysql+aiomysql://", 1)
engine = create_async_engine(DB_URL, connect_args={"ssl": ssl_context}, pool_pre_ping=True,)
SessionFactory = async_sessionmaker(bind=engine, expire_on_commit=False)