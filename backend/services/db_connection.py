"""
Database Connection Utilities
Provides async PostgreSQL connection support
"""
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from config.settings import settings

logger = logging.getLogger(__name__)

# Async engine and session (optional - for future async operations)
async_engine = None
AsyncSessionLocal = None


def init_async_db():
    """
    Initialize async PostgreSQL connection using asyncpg
    
    Useful for high-concurrency scenarios
    Converts sync database_url to async format
    """
    global async_engine, AsyncSessionLocal
    
    try:
        # Convert postgresql:// to postgresql+asyncpg://
        async_url = settings.database_url.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1
        )
        
        async_engine = create_async_engine(
            async_url,
            echo=False,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10
        )
        
        AsyncSessionLocal = async_sessionmaker(
            async_engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
        
        logger.info("Async PostgreSQL connection initialized")
        return async_engine
    
    except Exception as e:
        logger.warning(f"Failed to initialize async database (optional): {e}")
        return None


async def get_async_db():
    """Dependency for getting async database session"""
    if AsyncSessionLocal is None:
        init_async_db()
    
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

