#!/usr/bin/env bash
set -u

echo "🌐 获取可用 VPNGate 节点..."
python3 - <<'PY'
import urllib.request, base64, csv, io
url = "https://www.vpngate.net/api/iphone/"
try:
    t = urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
        timeout=30,
    ).read().decode("utf-8", "replace")
except Exception as e:
    print("获取 VPNGate 列表失败:", e)
    raise SystemExit(1)
rows = list(csv.reader(io.StringIO("\n".join(t.splitlines()[2:]))))
COUNTRIES = {"JP", "KR", "TW", "SG", "US", "CA", "GB", "DE", "FR", "NL"}
cands = []
for r in rows:
    if len(r) > 14 and r[6] in COUNTRIES and r[2]:
        try:
            score = int(r[2])
        except ValueError:
            continue
        pri = 0 if r[6] == "JP" else 1
        cands.append((pri, -score, r))
cands.sort(key=lambda x: (x[0], x[1]))
if not cands:
    print("没有可用节点")
    raise SystemExit(1)
for i, (_, _, r) in enumerate(cands[:10]):
    try:
        cfg = base64.b64decode(r[14])
    except Exception:
        continue
    with open(f"/tmp/vpngate_{i}.ovpn", "wb") as f:
        f.write(cfg)
    print(f"NODE {i} {r[0]} {r[1]} {r[5]} score={r[2]}")
PY

BASE_IP=$(curl -s --max-time 15 https://api.ip.sb/ip | tr -d '\r\n ')
echo "基线 IP: ${BASE_IP:-unknown}"

for f in /tmp/vpngate_*.ovpn; do
  [ -e "$f" ] || continue
  idx=$(basename "$f" .ovpn)
  echo "--- 尝试节点 $idx ---"
  sudo pkill -x openvpn 2>/dev/null || true
  sleep 1
  sudo openvpn --config "$f" --daemon --log /tmp/openvpn.log --cd /tmp || true
  ip=""
  for i in $(seq 1 20); do
    sleep 1
    ip=$(curl -s --max-time 10 https://api.ip.sb/ip | tr -d '\r\n ')
    if [ -n "$ip" ] && [ "$ip" != "$BASE_IP" ] && echo "$ip" | grep -Eq '^[0-9a-fA-F:.]+$'; then
      break
    fi
  done
  if [ -n "$ip" ] && [ "$ip" != "$BASE_IP" ]; then
    echo "✅ VPNGate 已连接，出口 IP: $ip"
    sudo tail -5 /tmp/openvpn.log 2>/dev/null || true
    echo "IS_PROXY=false" >> "$GITHUB_ENV"
    echo "USE_VPN=true" >> "$GITHUB_ENV"
    exit 0
  fi
  echo "⚠️ 节点 $idx 连接失败，尝试下一个..."
  sudo tail -10 /tmp/openvpn.log 2>/dev/null || true
done

echo "⚠️ VPNGate 全部失败，回退 NODE_LINK 代理..."
sudo pkill -x openvpn 2>/dev/null || true
NODE_LINK="${NODE_LINK:-}" bash <(wget -qO- https://main.ssss.nyc.mn/setup_proxy.sh) || true
