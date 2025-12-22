Hello Meet Dhamecha

# SQL Server Connection Fix for Docker Environment

**Date:** December 19, 2025  
**Issue:** Login timeout expired when connecting to Microsoft SQL Server from Docker container

---

## 🚨 Original Error

```
Connection failed: Failed to connect to mssql:
('HYT00', '[HYT00] [Microsoft][ODBC Driver 17 for SQL Server] Login timeout expired (0) (SQLDriverConnect)')
```

---

## 🔍 Investigation & Root Cause Analysis

### Original Connection String
```
Server=TA\MSSQL2022;Database=MarugaamDev;User Id=sa;Password=saadmin;TrustServerCertificate=True;
```

### Issues Identified

| Issue | Description |
|-------|-------------|
| **Named Instance** | `TA\MSSQL2022` is a named instance that uses a dynamic port (not the default 1433) |
| **Port 1433 Not Listening** | TCP connection test to port 1433 failed |
| **SQL Server Browser** | Named instances require SQL Server Browser service for port resolution |
| **Docker Network Isolation** | Docker containers can't resolve named instances via UDP |
| **Wrong Host Gateway** | `host.docker.internal` resolved to `192.168.65.254` instead of SQL Server IP |

### Network Diagnostics

```powershell
# Test 1: Check if SQL Server host is reachable
Test-NetConnection -ComputerName TA -Port 1433
# Result: PingSucceeded: True, TcpTestSucceeded: False ❌

# Test 2: Query SQL Server Browser for dynamic port
# UDP request to port 1434 returned:
# ServerName;TA;InstanceName;MSSQL2022;IsClustered;No;Version;16.0.1000.6;tcp;62690;;
# 📌 Discovered: SQL Server running on port 62690

# Test 3: Verify port 62690 is accessible
Test-NetConnection -ComputerName TA -Port 62690
# Result: TcpTestSucceeded: True ✅

# Test 4: Check from Docker container
docker run --rm alpine nc -zv 192.168.1.33 62690
# Result: Connection to 192.168.1.33 62690 port [tcp/*] succeeded! ✅
```

---

## 🛠️ Solution Implementation

### 1. Updated `db_connection.py` - Connection String Parsing

**File:** `localdbai/ingest/services/db_connection.py`

**Changes to `parse_connection_string()` function:**

```python
# Handle SQL Server connection string format
if 'Server=' in connection_string or 'Data Source=' in connection_string:
    params = {}
    for part in connection_string.split(';'):
        if '=' in part:
            key, value = part.split('=', 1)
            params[key.strip().lower()] = value.strip()
    
    server = params.get('server') or params.get('data source', 'localhost')
    
    # Check if this is a named instance (contains backslash like SERVER\INSTANCE)
    # Named instances use dynamic ports, so we shouldn't append a port
    is_named_instance = '\\' in server
    
    # Check if port is explicitly specified in the server string (e.g., SERVER,1433)
    explicit_port = None
    if ',' in server:
        server_parts = server.rsplit(',', 1)
        server = server_parts[0]
        try:
            explicit_port = int(server_parts[1])
        except ValueError:
            pass
    
    return {
        'db_type': 'mssql',
        'host': server,
        'port': explicit_port or int(params.get('port', 1433)),
        'database': params.get('database') or params.get('initial catalog', ''),
        'username': params.get('user id') or params.get('uid', ''),
        'password': params.get('password') or params.get('pwd', ''),
        'ssl': params.get('encrypt', '').lower() == 'true',
        'trust_server_certificate': params.get('trustservercertificate', '').lower() == 'true',
        'is_named_instance': is_named_instance,
    }
```

### 2. Updated `db_connection.py` - Connection Handling

**Changes to `get_connection()` and `get_connection_writable()` functions:**

```python
elif db_type == 'mssql':
    if not PYODBC_AVAILABLE:
        raise UnsupportedDatabaseError("SQL Server driver (pyodbc) not installed")
    
    # Handle named instances (SERVER\INSTANCE) vs regular connections
    is_named_instance = config.get('is_named_instance', False)
    if is_named_instance:
        # Named instances use SQL Server Browser to resolve port
        server_part = config['host']
    else:
        # Regular connection with explicit port
        server_part = f"{config['host']},{config['port']}"
    
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={server_part};"
        f"DATABASE={config['database']};"
        f"UID={config['username']};"
        f"PWD={config['password']};"
        f"Connection Timeout=30;"
        f"TrustServerCertificate=yes;"
    )
    conn = pyodbc.connect(conn_str, timeout=30)
```

**Key fixes:**
- Changed `Timeout=10` → `Connection Timeout=30` (correct ODBC parameter)
- Added `TrustServerCertificate=yes` for SSL/TLS compatibility
- Increased timeout from 10 to 30 seconds
- Added named instance detection and handling

### 3. Updated `docker-compose.yml` - Host Mapping

**File:** `docker-compose.yml`

```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
  - "TA:192.168.1.33"  # Changed from host-gateway to actual IP
```

**Why:** Docker's `host-gateway` resolved to `192.168.65.254` (Docker's internal network) instead of the actual SQL Server IP `192.168.1.33`.

---

## ✅ Working Connection String

### For Docker Environment (Recommended)
```
Server=TA,62690;Database=MarugaamDev;User Id=sa;Password=saadmin;TrustServerCertificate=True;
```

### Alternative (Direct IP)
```
Server=192.168.1.33,62690;Database=MarugaamDev;User Id=sa;Password=saadmin;TrustServerCertificate=True;
```

### Named Instance (Only works outside Docker with SQL Server Browser)
```
Server=TA\MSSQL2022;Database=MarugaamDev;User Id=sa;Password=saadmin;TrustServerCertificate=True;
```

---

## 📋 SQL Server Configuration Checklist

Ensure these are configured on your SQL Server:

| Setting | Required Value | How to Check |
|---------|---------------|--------------|
| TCP/IP Protocol | Enabled | SQL Server Configuration Manager → Protocols |
| SQL Server Browser | Running | Windows Services |
| Firewall - TCP Port | Allow 62690 | Windows Firewall |
| Firewall - UDP 1434 | Allow (for Browser) | Windows Firewall |
| Authentication Mode | Mixed Mode | SQL Server Properties |

---

## 🧪 Testing the Connection

### From Host Machine (PowerShell)
```powershell
# Test network connectivity
Test-NetConnection -ComputerName TA -Port 62690

# Query SQL Server Browser for instance info
$udpClient = New-Object System.Net.Sockets.UdpClient
$udpClient.Connect("TA", 1434)
$bytes = [byte[]]@(0x02)
[void]$udpClient.Send($bytes, $bytes.Length)
$udpClient.Client.ReceiveTimeout = 3000
$ep = New-Object System.Net.IPEndPoint([System.Net.IPAddress]::Any, 0)
$response = [System.Text.Encoding]::ASCII.GetString($udpClient.Receive([ref]$ep))
Write-Host "Response: $response"
$udpClient.Close()
```

### From Docker Container
```bash
# Test network connectivity
docker exec localdbai-web python -c "
from localdbai.ingest.services.db_connection import test_connection
conn_str = 'Server=TA,62690;Database=MarugaamDev;User Id=sa;Password=saadmin;TrustServerCertificate=True;'
success, msg = test_connection(conn_str)
print(f'Success: {success}')
print(f'Message: {msg}')
"
```

---

## ⚠️ Important Notes

1. **Dynamic Port:** SQL Server named instances use dynamic ports. If SQL Server restarts, the port may change. Check SQL Server Configuration Manager → TCP/IP Properties → IPAll → TCP Dynamic Ports.

2. **Static Port (Recommended for Production):** Configure a static port for your named instance:
   - SQL Server Configuration Manager → Protocols for MSSQL2022 → TCP/IP → Properties
   - IP Addresses → IPAll → Set "TCP Port" to a fixed value (e.g., 62690)
   - Clear "TCP Dynamic Ports"
   - Restart SQL Server

3. **Docker IP Changes:** If the SQL Server's IP (`192.168.1.33`) changes, update `docker-compose.yml` accordingly.

---

## 📁 Files Modified

| File | Changes |
|------|---------|
| `localdbai/ingest/services/db_connection.py` | Added named instance support, fixed timeout parameters |
| `docker-compose.yml` | Fixed TA host mapping to use correct IP |

---

## 🎉 Result

```
Parsing connection string...
Config: {'db_type': 'mssql', 'host': 'TA', 'port': 62690, 'database': 'MarugaamDev', 
         'username': 'sa', 'password': 'saadmin', 'ssl': False, 
         'trust_server_certificate': True, 'is_named_instance': False}
Testing connection...
Success: True
Message: Connection successful
```

---

*Documentation generated by Antigravity AI Assistant*
