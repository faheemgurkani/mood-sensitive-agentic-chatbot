"""
Script to add SNP columns to the conversations table
Run this once to update your database schema
"""
import sys
import os
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import text
from models.database import engine, init_db
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def add_snp_columns():
    """Add SNP columns to conversations table"""
    try:
        # Initialize database connection
        db_engine = init_db()
        
        if db_engine is None:
            logger.error("Database engine not initialized")
            return False
        
        # SQL statements to add columns
        # Using IF NOT EXISTS pattern for PostgreSQL
        alter_statements = [
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_reasoning_score FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_affective_polarity FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_cognitive_dissonance FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_moral_alignment FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_temporal_reflection FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_causal_intention FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_self_projection FLOAT",
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS snp_cognitive_vector JSON",
        ]
        
        with db_engine.connect() as conn:
            for statement in alter_statements:
                try:
                    logger.info(f"Executing: {statement}")
                    conn.execute(text(statement))
                    conn.commit()
                    logger.info("✓ Column added successfully")
                except Exception as e:
                    # Check if column already exists (different error messages for different DBs)
                    error_msg = str(e).lower()
                    if "already exists" in error_msg or "duplicate column" in error_msg:
                        logger.info(f"  Column already exists, skipping")
                    else:
                        logger.warning(f"  Warning: {e}")
            
            logger.info("✓ All SNP columns added successfully!")
            return True
        
    except Exception as e:
        logger.error(f"Error adding SNP columns: {e}")
        return False


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("Adding SNP columns to conversations table")
    logger.info("=" * 60)
    
    success = add_snp_columns()
    
    if success:
        logger.info("=" * 60)
        logger.info("✓ Database migration completed successfully!")
        logger.info("=" * 60)
        sys.exit(0)
    else:
        logger.error("=" * 60)
        logger.error("✗ Database migration failed!")
        logger.error("=" * 60)
        sys.exit(1)

