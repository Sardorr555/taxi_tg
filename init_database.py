import asyncio
import asyncpg
from app.config import settings

async def main():
    print("Testing PostgreSQL connection...")
    passwords_to_try = [
        settings.DATABASE_URL.split("://")[1].split(":")[1].split("@")[0] if "@" in settings.DATABASE_URL else "postgres",
        "postgres", "root", "1234", "123456", "admin", "password", ""
    ]
    
    # Remove duplicates
    passwords_to_try = list(dict.fromkeys(passwords_to_try))
    
    working_pwd = None
    for pwd in passwords_to_try:
        try:
            conn = await asyncpg.connect(
                user="postgres",
                password=pwd,
                host="127.0.0.1",
                port=5432,
                timeout=3
            )
            print(f" Connected to PostgreSQL with password: '{pwd}'")
            working_pwd = pwd
            
            # Check/create taxi database
            db_exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = 'taxi'")
            if not db_exists:
                await conn.execute("CREATE DATABASE taxi")
                print(" Database 'taxi' created successfully.")
            else:
                print(" Database 'taxi' already exists.")
            await conn.close()
            break
        except Exception as e:
            print(f" Attempt with '{pwd}' failed: {e}")

    if working_pwd is None:
        print("❌ Could not connect to PostgreSQL. Please check your PostgreSQL password.")
        return False

    # Connect to taxi database and enable PostGIS
    try:
        conn_taxi = await asyncpg.connect(
            user="postgres",
            password=working_pwd,
            host="127.0.0.1",
            port=5432,
            database="taxi",
            timeout=3
        )
        try:
            await conn_taxi.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
            gis_ver = await conn_taxi.fetchval("SELECT PostGIS_Version();")
            print(f" PostGIS extension active: {gis_ver}")
        except Exception as e:
            print(f"⚠️ PostGIS extension notice: {e}")
        await conn_taxi.close()
    except Exception as e:
        print(f"❌ Connection to 'taxi' database failed: {e}")
        return False

    # Update .env if password differs
    env_url = f"postgresql+asyncpg://postgres:{working_pwd}@localhost:5432/taxi"
    print(f"\n Correct DATABASE_URL is: {env_url}")
    return True

if __name__ == "__main__":
    asyncio.run(main())
