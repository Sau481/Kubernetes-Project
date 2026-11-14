"""Setup local PostgreSQL users, permissions, and initial configuration."""
import psycopg

DSN_ADMIN = "postgresql://sreadmin:ChangeMe_2026_Strong!@127.0.0.1:5432/sre_copilot"

def setup_users():
    conn = psycopg.connect(DSN_ADMIN, autocommit=True)
    cur = conn.cursor()
    
    # Check if sre_readonly exists
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'sre_readonly'")
    if not cur.fetchone():
        cur.execute("CREATE ROLE sre_readonly WITH LOGIN PASSWORD 'ChangeMe_2026_Readonly!'")
        print("Created role sre_readonly")
    else:
        cur.execute("ALTER ROLE sre_readonly WITH PASSWORD 'ChangeMe_2026_Readonly!'")
        print("Updated role sre_readonly password")
        
    cur.execute("GRANT CONNECT ON DATABASE sre_copilot TO sre_readonly")
    cur.execute("GRANT USAGE ON SCHEMA public TO sre_readonly")
    cur.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO sre_readonly")
    cur.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO sre_readonly")
    print("Permissions granted to sre_readonly")
    conn.close()

if __name__ == "__main__":
    setup_users()

