"""Quick smoke test: connect to the cluster and list pods."""
import os, sys
os.chdir(r"C:\Users\Sayali\Desktop\Kubernetes-Advanced-rag-")
sys.path.insert(0, r"C:\Users\Sayali\Desktop\Kubernetes-Advanced-rag-\src")

# Load .env manually
from dotenv import load_dotenv
load_dotenv(r"C:\Users\Sayali\Desktop\Kubernetes-Advanced-rag-\.env")

from advanced_rag.k8s.client import list_pods, list_deployments, list_events, get_pod_logs

print("=" * 60)
print("PODS")
print("=" * 60)
pods = list_pods()
for p in pods:
    m = p.get("metadata", {})
    s = p.get("status", {})
    print(f"  {m.get('namespace'):25s} {m.get('name'):50s} {s.get('phase')}")

print()
print("=" * 60)
print("DEPLOYMENTS")
print("=" * 60)
deps = list_deployments()
for d in deps:
    m = d.get("metadata", {})
    sp = d.get("spec", {})
    st = d.get("status", {})
    print(f"  {m.get('namespace'):25s} {m.get('name'):50s} {st.get('readyReplicas', 0)}/{sp.get('replicas', '?')}")

print()
print("=" * 60)
print("RECENT EVENTS (last 5)")
print("=" * 60)
events = list_events()
events_sorted = sorted(events, key=lambda x: x.get("metadata", {}).get("creationTimestamp", ""), reverse=True)
for e in events_sorted[:5]:
    print(f"  [{e.get('type')}] {e.get('reason')}: {e.get('message')}")

print()
print("=" * 60)
print("POD LOGS (demo namespace, first pod, last 5 lines)")
print("=" * 60)
demo_pods = [p for p in pods if p.get("metadata", {}).get("namespace") == "demo"]
if demo_pods:
    pod_name = demo_pods[0]["metadata"]["name"]
    try:
        logs = get_pod_logs(pod_name, "demo", tail_lines=5)
        print(f"  Logs from {pod_name}:")
        print(logs)
    except Exception as exc:
        print(f"  Could not fetch logs: {exc}")
else:
    print("  No pods in 'demo' namespace")

print()
print("SUCCESS - Kubernetes integration is working!")

