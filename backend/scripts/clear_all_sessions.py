#!/usr/bin/env python3
"""
Manual script to clear all chat sessions from the database
Use this to manually clean up old sessions if needed
"""

import sys
from pathlib import Path

# Add backend to path
BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from models.database import SessionLocal, init_db
from services.session_service import session_service
import asyncio
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """Clear all sessions from the database"""
    logger.info("=" * 60)
    logger.info("MANUAL CLEANUP: Clearing all chat sessions")
    logger.info("=" * 60)
    
    # Initialize database
    init_result = init_db()
    if init_result is None:
        logger.error("Failed to initialize database connection")
        return False
    
    if SessionLocal is None:
        logger.error("Database session not available")
        return False
    
    db = SessionLocal()
    try:
        # Clear all sessions
        success = await session_service.clear_all_sessions(db)
        
        if success:
            logger.info("=" * 60)
            logger.info("✓ SUCCESS: All chat sessions cleared")
            logger.info("=" * 60)
            return True
        else:
            logger.error("=" * 60)
            logger.error("✗ FAILED: Some data may remain")
            logger.error("=" * 60)
            return False
    except Exception as e:
        logger.error(f"Error during cleanup: {e}", exc_info=True)
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)

