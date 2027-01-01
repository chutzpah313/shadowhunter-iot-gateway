#!/bin/bash
# Read-only security scan of this gateway. Changes nothing.   ./scan.sh > before.txt
GW=gw.grp9.lab
h() { echo; echo "== $*"; }
echo "Gateway scan $(date -u +%FT%TZ) (gateway clock)"
h "System"; . /etc/os-release; echo "$PRETTY_NAME, kernel $(uname -r)"; echo "Packages with updates: $(apt list --upgradable 2>/dev/null | grep -c /)"
h "Services"; for s in fail2ban unattended-upgrades apparmor; do echo "$s: $(systemctl is-active $s)"; done
echo "Firewall (ufw.conf): $(grep ^ENABLED /etc/ufw/ufw.conf)"
h "Listening TCP ports"; ss -tlnH | awk '{print $4}' | sort -u
h "TLS versions accepted"
for p in 8883 8443; do for v in tls1 tls1_1 tls1_2 tls1_3; do
  out=$(timeout 5 openssl s_client -connect $GW:$p -$v -cipher 'ALL:@SECLEVEL=0' </dev/null 2>/dev/null | grep -oE 'TLSv1\.[0-9], Cipher is [A-Z0-9_-]+' | head -1)
  echo "$p $v: ${out:-refused}"; done; done
h "SSH settings set in the main file (defaults apply to the rest)"
grep -hEi '^\s*(PermitRootLogin|PasswordAuthentication|MaxAuthTries|X11Forwarding|AllowUsers|KbdInteractive)' /etc/ssh/sshd_config /etc/ssh/sshd_config.d/*.conf 2>/dev/null
h "Private files (only the owner should have access)"
stat -c '%a %n' ~/pki ~/pki/*.key ~/shadowhunter/mobius/pki/*.key ~/shadowhunter/mobius/src/conf.json ~/lab7/.env 2>/dev/null
h "Containers"
for c in $(docker ps --format '{{.Names}}'); do docker inspect -f '{{.Name}} user={{or .Config.User "root"}} privileged={{.HostConfig.Privileged}} dropped={{.HostConfig.CapDrop}} options={{.HostConfig.SecurityOpt}}' $c; done
h "Kernel network settings"; sysctl net.ipv4.conf.all.accept_redirects net.ipv4.tcp_syncookies net.ipv4.conf.all.rp_filter kernel.randomize_va_space 2>/dev/null
