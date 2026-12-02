# wifi_optimizer_ac6.py
# Scans Wi-Fi, picks the cleanest channel, changes it on Tenda AC6.
# pip install -r requirements.txt

import subprocess
import re
import sys
import requests
from collections import defaultdict

# ============ CONFIG ============
ROUTER_IP = "192.168.0.1"
# ================================

BANNER = r"""
#############################################
#                                           #
#          jailbreak studio                 #
#          WiFi Optimizer AC6               #
#                                           #
#############################################
"""


def scan_wifi():
    """Scan nearby Wi-Fi via netsh. Returns list of BSSID entries."""
    try:
        out = subprocess.check_output(
            ["netsh", "wlan", "show", "networks", "mode=bssid"],
            encoding="cp866", errors="ignore"
        )
    except Exception as e:
        print(f"[!] netsh error: {e}")
        return []

    networks = []
    current_ssid = None
    current_bssid = None
    current_signal = None
    current_channel = None

    def flush():
        nonlocal current_bssid, current_signal, current_channel
        if current_ssid is not None and current_channel is not None:
            networks.append({
                "ssid": current_ssid,
                "bssid": current_bssid,
                "signal": current_signal or 0,
                "channel": current_channel,
            })
        current_bssid = None
        current_signal = None
        current_channel = None

    for line in out.splitlines():
        line = line.strip()

        m = re.match(r"SSID \d+\s*:\s*(.*)", line)
        if m:
            flush()
            current_ssid = m.group(1).strip()
            continue

        m = re.match(r"BSSID \d+\s*:\s*([0-9a-f:]+)", line, re.I)
        if m:
            flush()
            current_bssid = m.group(1)
            continue

        m = re.match(r"Signal\s*:\s*(\d+)%", line)
        if m:
            current_signal = int(m.group(1))
            continue

        m = re.match(r"Channel\s*:\s*(\d+)", line)
        if m:
            current_channel = int(m.group(1))
            continue

    flush()
    return networks


def channel_load(networks):
    load = defaultdict(int)
    count = defaultdict(int)
    for n in networks:
        ch = n["channel"]
        load[ch] += n.get("signal", 0)
        count[ch] += 1
    return load, count


def best_channel_24(load, count):
    return min([1, 6, 11], key=lambda c: (load.get(c, 0), count.get(c, 0)))


def best_channel_5(load, count):
    cand = [36, 40, 44, 48, 149, 153, 157, 161, 165]
    return min(cand, key=lambda c: (load.get(c, 0), count.get(c, 0)))


class TendaAC6:
    def __init__(self, ip, password):
        self.ip = ip
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Referer": f"http://{ip}/",
        })

    def login(self):
        """AC6 sets cookie 'password' on success."""
        url = f"http://{self.ip}/login/Auth"
        try:
            self.session.get(f"http://{self.ip}/", timeout=10)
            r = self.session.post(url, data={"password": self.password}, timeout=10)
            if r.status_code != 200:
                return False
            return any(c.name == "password" for c in self.session.cookies)
        except Exception as e:
            print(f"[!] login error: {e}")
            return False

    def get_wifi_settings(self):
        url = f"http://{self.ip}/goform/getWifi"
        try:
            r = self.session.get(url, timeout=10)
            if "login" in r.url or "login" in r.text[:200].lower():
                return {}
            return r.json()
        except Exception:
            return {}

    def set_channel(self, band, channel):
        """Change channel while preserving the rest of config."""
        cfg = self.get_wifi_settings()
        if not cfg:
            return False

        key = "wl2g" if band == "2.4" else "wl5g"
        if key not in cfg:
            return False
        cfg[key]["channel"] = str(channel)

        url = f"http://{self.ip}/goform/setWifi"
        try:
            r = self.session.post(url, json=cfg, timeout=10)
            return r.status_code == 200 and "login" not in r.url
        except Exception as e:
            print(f"[!] setWifi error: {e}")
            return False


def main():
    print(BANNER)

    print("[*] Scanning Wi-Fi...")
    nets = scan_wifi()
    if not nets:
        print("[!] No networks found.")
        return

    load, count = channel_load(nets)
    print(f"[+] Found BSSIDs: {len(nets)}\n")
    print("[+] Channel load:")
    for ch in sorted(load):
        print(f"    channel {ch:>3}: signal {load[ch]:>4}  networks {count[ch]}")

    ch24 = best_channel_24(load, count)
    ch5 = best_channel_5(load, count)
    print(f"\n[+] Recommendation: 2.4 -> {ch24} | 5 -> {ch5}\n")

    password = input("[?] AC6 admin password (Enter to skip): ").strip()
    if not password:
        print("[!] No password. Recommendation only.")
        print("    Manually: http://192.168.0.1 -> Wi-Fi Settings")
        return

    print(f"[*] Logging in to {ROUTER_IP}...")
    router = TendaAC6(ROUTER_IP, password)
    if not router.login():
        print("[!] Login failed. Check password or admin panel.")
        return
    print("[+] Login OK.\n")

    print(f"[*] 2.4 GHz -> channel {ch24}...")
    print(f"    {'[+] changed' if router.set_channel('2.4', ch24) else '[!] failed'}")

    print(f"[*] 5 GHz -> channel {ch5}...")
    print(f"    {'[+] changed' if router.set_channel('5', ch5) else '[!] failed'}")

    print("\n[+] Done. Reconnect to Wi-Fi.")
    print("    If not changed, AC6 may require web confirmation.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[!] Interrupted.")
        sys.exit(0)
