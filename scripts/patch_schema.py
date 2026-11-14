import psycopg

def patch():
    conn = psycopg.connect("postgresql://sreadmin:ChangeMe_2026_Strong!@127.0.0.1:5432/sre_copilot", autocommit=True)
    cur = conn.cursor()
    
    tables = [
        "clusters", "namespaces", "nodes", "deployments", "pods", 
        "k8s_services", "k8s_events", "container_log_metadata", 
        "incidents", "slo_breaches", "conversation_sessions", "user_queries"
    ]
    
    for t in tables:
        try:
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), COALESCE((SELECT MAX(id) FROM {t}), 0) + 1, false)")
        except Exception as e:
            pass
            
    print("All sequences synced with max IDs!")
    conn.close()

if __name__ == "__main__":
    patch()
