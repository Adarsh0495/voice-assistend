import psutil
from typing import Dict, Any

def get_system_status() -> Dict[str, Any]:
    """Retrieves current CPU, RAM, Disk, Network, and top processes stats."""
    # CPU
    cpu_percent = psutil.cpu_percent(interval=0.5)
    cpu_count = psutil.cpu_count(logical=True)
    
    # RAM
    ram = psutil.virtual_memory()
    ram_stats = {
        "total_gb": round(ram.total / (1024 ** 3), 2),
        "available_gb": round(ram.available / (1024 ** 3), 2),
        "used_gb": round(ram.used / (1024 ** 3), 2),
        "percent": ram.percent
    }
    
    # Disk
    disk = psutil.disk_usage('/')
    disk_stats = {
        "total_gb": round(disk.total / (1024 ** 3), 2),
        "used_gb": round(disk.used / (1024 ** 3), 2),
        "free_gb": round(disk.free / (1024 ** 3), 2),
        "percent": disk.percent
    }
    
    # Network
    try:
        net_io = psutil.net_io_counters()
        net_stats = {
            "bytes_sent": net_io.bytes_sent,
            "bytes_recv": net_io.bytes_recv,
            "mb_sent": round(net_io.bytes_sent / (1024 * 1024), 2),
            "mb_recv": round(net_io.bytes_recv / (1024 * 1024), 2)
        }
    except Exception:
        net_stats = {
            "bytes_sent": 0,
            "bytes_recv": 0,
            "mb_sent": 0,
            "mb_recv": 0
        }
    
    # Top processes by CPU/Memory
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
        try:
            pinfo = proc.info
            # Filter system tasks to keep output concise
            cpu_val = pinfo['cpu_percent'] or 0.0
            mem_val = pinfo['memory_percent'] or 0.0
            if cpu_val > 1.0 or mem_val > 1.0:
                processes.append({
                    "pid": pinfo['pid'],
                    "name": pinfo['name'],
                    "cpu_percent": round(cpu_val, 1),
                    "memory_percent": round(mem_val, 1)
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
            
    # Sort processes by CPU usage descending
    processes.sort(key=lambda x: x['cpu_percent'], reverse=True)
    top_cpu = processes[:5]
    
    # Sort by memory usage
    processes.sort(key=lambda x: x['memory_percent'], reverse=True)
    top_mem = processes[:5]
    
    return {
        "cpu": {
            "percent": cpu_percent,
            "cores": cpu_count
        },
        "ram": ram_stats,
        "disk": disk_stats,
        "network": net_stats,
        "top_cpu_processes": top_cpu,
        "top_mem_processes": top_mem
    }

def analyze_slowness() -> str:
    """Analyzes system status to determine why the computer might be sluggish."""
    status = get_system_status()
    cpu_usage = status["cpu"]["percent"]
    ram_usage = status["ram"]["percent"]
    disk_usage = status["disk"]["percent"]
    
    reasons = []
    
    if cpu_usage > 80.0:
        reasons.append(f"CPU usage is extremely high ({cpu_usage}%).")
        top_proc = status["top_cpu_processes"]
        if top_proc:
            proc_list = ", ".join([f"{p['name']} (PID {p['pid']}: {p['cpu_percent']}% CPU)" for p in top_proc[:3]])
            reasons.append(f"Top CPU consumers: {proc_list}.")
            
    if ram_usage > 85.0:
        reasons.append(f"RAM/Memory is almost full ({ram_usage}% used of {status['ram']['total_gb']} GB).")
        top_proc = status["top_mem_processes"]
        if top_proc:
            proc_list = ", ".join([f"{p['name']} (PID {p['pid']}: {p['memory_percent']}% RAM)" for p in top_proc[:3]])
            reasons.append(f"Top memory consumers: {proc_list}.")
            
    if disk_usage > 95.0:
        reasons.append(f"System disk is running out of space ({disk_usage}% full). This can cause swap sluggishness.")
        
    if not reasons:
        return f"System resource usage is healthy: CPU is at {cpu_usage}%, RAM is at {ram_usage}%, and Disk is at {disk_usage}%. Slowness might be due to individual application hangs, browser tab overloading, or network latencies."
        
    return "Slowness Diagnostics:\n" + "\n".join(reasons)
