#!/usr/bin/env python3
"""
Configuration Verification Script
Verifies Pinecone and PostgreSQL connections
"""
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

def verify_env_file():
    """Check if .env file exists and has required keys"""
    env_file = Path(".env")
    
    if not env_file.exists():
        print("❌ .env file not found!")
        print("   Run ./start.sh to create it")
        return False
    
    print("✓ .env file exists")
    
    # Read .env file
    env_vars = {}
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env_vars[key.strip()] = value.strip()
    
    # Check required variables
    required = {
        "GROQ_API_KEY": "Groq API key",
        "OPENAI_API_KEY": "OpenAI API key",
        "DATABASE_URL": "PostgreSQL connection string",
        "PINECONE_API_KEY": "Pinecone API key",
        "PINECONE_INDEX_NAME": "Pinecone index name"
    }
    
    missing = []
    for key, desc in required.items():
        if key not in env_vars or not env_vars[key] or env_vars[key].startswith("your_") or env_vars[key].startswith("YOUR_"):
            missing.append(f"  - {key}: {desc}")
        else:
            print(f"✓ {key} is set")
    
    if missing:
        print("\n❌ Missing or incomplete configuration:")
        for item in missing:
            print(item)
        return False
    
    return True

def verify_postgresql():
    """Verify PostgreSQL connection"""
    try:
        from backend.config.settings import settings
        from sqlalchemy import create_engine, text
        
        print("\n🔍 Testing PostgreSQL connection...")
        
        engine = create_engine(settings.database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.fetchone()[0]
            print(f"✓ PostgreSQL connected: {version[:50]}...")
        
        # Check if tables exist
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
            """))
            tables = [row[0] for row in result]
            
            expected_tables = ["conversations", "emotion_history", "session_metadata", "audit_logs", "redaction_logs"]
            missing_tables = [t for t in expected_tables if t not in tables]
            
            if missing_tables:
                print(f"⚠ Tables not yet created: {missing_tables}")
                print("   Tables will be created automatically on first run")
            else:
                print(f"✓ All required tables exist: {len(tables)} tables")
        
        return True
    except Exception as e:
        print(f"❌ PostgreSQL connection failed: {e}")
        print("   Check DATABASE_URL in .env file")
        return False

def verify_pinecone():
    """Verify Pinecone connection"""
    try:
        from backend.config.settings import settings
        from pinecone import Pinecone
        
        print("\n🔍 Testing Pinecone connection...")
        
        if not settings.pinecone_api_key:
            print("❌ PINECONE_API_KEY not set")
            return False
        
        pc = Pinecone(api_key=settings.pinecone_api_key)
        
        # List indexes
        indexes = pc.list_indexes()
        index_names = indexes.names()
        
        print(f"✓ Pinecone connected. Found {len(index_names)} index(es)")
        
        # Check if configured index exists
        index_name = settings.pinecone_index_name
        if index_name in index_names:
            index = pc.Index(index_name)
            stats = index.describe_index_stats()
            print(f"✓ Index '{index_name}' exists")
            print(f"  Dimension: {stats.dimension}")
            print(f"  Total vectors: {stats.total_vector_count}")
            
            # Verify dimension matches
            if stats.dimension != settings.embedding_dimensions:
                print(f"⚠ WARNING: Index dimension ({stats.dimension}) doesn't match EMBEDDING_DIMENSIONS ({settings.embedding_dimensions})")
                print("   This will cause errors. Recreate index with correct dimension.")
                return False
        else:
            print(f"❌ Index '{index_name}' not found!")
            print(f"   Available indexes: {index_names}")
            print(f"   Create index in Pinecone console: https://app.pinecone.io/")
            print(f"   Settings: name='{index_name}', dimension={settings.embedding_dimensions}, metric='cosine'")
            return False
        
        return True
    except Exception as e:
        print(f"❌ Pinecone connection failed: {e}")
        print("   Check PINECONE_API_KEY in .env file")
        return False

def main():
    print("=" * 60)
    print("Configuration Verification")
    print("=" * 60)
    print()
    
    # Load environment
    from dotenv import load_dotenv
    load_dotenv()
    
    # Verify .env file
    if not verify_env_file():
        print("\n❌ Configuration incomplete. Please update .env file.")
        sys.exit(1)
    
    # Verify PostgreSQL
    pg_ok = verify_postgresql()
    
    # Verify Pinecone
    pc_ok = verify_pinecone()
    
    print("\n" + "=" * 60)
    if pg_ok and pc_ok:
        print("✅ All configurations verified successfully!")
        print("   You can now run: ./start.sh")
    else:
        print("❌ Some configurations need attention")
        if not pg_ok:
            print("   - Fix PostgreSQL connection")
        if not pc_ok:
            print("   - Fix Pinecone connection")
    print("=" * 60)

if __name__ == "__main__":
    main()
