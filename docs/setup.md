# Setup

This guide builds the testbed from the files in this repository. It was written from the working scripts and has not been repeated from start to end on a clean machine, so check each step as you go.

To see only the dashboard you don't need any of this. See [Try the dashboard](../README.md#try-the-dashboard).

## You need

| Item | Used on our testbed |
|---|---|
| Gateway | Ubuntu Server 24.04 virtual machine on a private network |
| Gateway software | Mosquitto (snap), Docker with Compose, Python 3, OpenSSL |
| Laptop | Windows with Mobile hotspot, Python 3 and OpenSSH |
| Board | ESP32-S3, DHT22 on GPIO 4 and DHT11 on GPIO 5 |
| Platform | [Mobius](https://github.com/IoTKETI/Mobius) 3.0.1 |

## 1. Addresses and names

Replace these examples with your own before you start.

| Example | Meaning | Where it appears |
|---|---|---|
| `192.0.2.10` | Gateway | `gateway/harden.sh`, `gateway/setup_mobius.py`, `gateway/mobius/docker-compose.yml`, `monitoring/.env`, laptop and dashboard scripts |
| `192.0.2.1` | Admin laptop | Your own network settings |
| `192.0.2.20` | Laptop on its hotspot | `laptop/demo.py`, dashboard scripts |
| `labadmin` | Gateway user | `gateway/finish.sh`, laptop and dashboard scripts |
| `ens33` | Gateway network card | `gateway/harden.sh` |

`harden.sh` accepts an admin laptop only from `192.0.2.x`. Change that line to your own network too.

Find every place with:

```bash
git grep -nE '192\.0\.2\.|192\\\.0|labadmin|ens33'
```

The certificates use the name `gw.grp9.lab`. Add it to `/etc/hosts` on the gateway:

```
192.0.2.10 gw.grp9.lab
```

Copy the `gateway` folder to `~/shadowhunter` on the gateway and the `monitoring` folder to `~/lab7`. Then install the Python packages:

```bash
sudo apt install python3-paho-mqtt python3-cryptography
```

## 2. Certificates

Run this on the gateway. It makes a small certificate authority for the lab. A real system keeps the authority key on a separate offline machine.

<!-- tested: pki -->
```bash
mkdir -p ~/pki && chmod 700 ~/pki && cd ~/pki && umask 077

# authority
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -subj "/CN=grp9-ca" -days 365

# settings for the revocation list
cat > ca.cnf <<'EOF'
[ ca ]
default_ca = grp_ca
[ grp_ca ]
dir              = .
database         = $dir/index.txt
crlnumber        = $dir/crlnumber
certificate      = $dir/ca.crt
private_key      = $dir/ca.key
default_crl_days = 30
default_md       = sha256
EOF
touch index.txt; echo 1000 > crlnumber

# broker and Mobius front door
printf 'subjectAltName=DNS:gw.grp9.lab\nextendedKeyUsage=serverAuth\n' > server.ext
for n in server mobius; do
  openssl req -new -newkey rsa:2048 -nodes -keyout $n.key -subj "/CN=gw.grp9.lab" |
    openssl x509 -req -CA ca.crt -CAkey ca.key -CAcreateserial -days 90 -sha256 -extfile server.ext -out $n.crt
done

# one certificate for each client
for n in sensor02 sensor02b bridge logshipper dashboard admin; do
  openssl req -new -newkey rsa:2048 -nodes -keyout $n.key -subj "/CN=$n" |
    openssl x509 -req -CA ca.crt -CAkey ca.key -CAcreateserial -days 90 -sha256 -extfile ~/shadowhunter/client.ext -out $n.crt
done

# sensor02 plays the stolen device, so revoke it
openssl ca -config ca.cnf -revoke sensor02.crt
openssl ca -config ca.cnf -gencrl -out crl.pem
```

The revocation list is valid for 30 days. Make a new one with the last command before it runs out, or the broker will refuse every client.

`sensor01` is the real board. It makes its own key in step 6. The tests `test_broker.py` and `setup_mobius.py` also expect a `sensor01` key pair in `~/pki`. To run them, add `sensor01` to the loop above and revoke that certificate when you have finished testing.

## 3. Broker

```bash
sudo snap install mosquitto
D=/var/snap/mosquitto/common
sudo mkdir -p $D/certs
sudo install -m 644 ~/pki/ca.crt ~/pki/server.crt ~/pki/crl.pem $D/certs/
sudo install -m 600 ~/pki/server.key $D/certs/
sudo install -m 644 ~/shadowhunter/mosquitto.conf.example $D/mosquitto.conf
sudo install -m 600 ~/shadowhunter/mosquitto_acl.example $D/acl
sudo systemctl restart snap.mosquitto.mosquitto
```

## 4. Mobius

1. Put the Mobius 3.0.1 source in `~/shadowhunter/mobius/src` and run `npm install` there with Node.js 20.
2. Copy the certificates and create the settings:

```bash
cd ~/shadowhunter/mobius
mkdir -p data pki updates && sudo mkdir -p /var/log/nginx
cp ~/pki/ca.crt ~/pki/crl.pem ~/pki/mobius.crt ~/pki/mobius.key pki/
docker run --rm -u 1000:1000 -v "$PWD/src:/app" -v "$PWD/make_conf.js:/make_conf.js:ro" \
  --entrypoint node nodered/node-red:4.0 /make_conf.js
docker compose up -d
```

3. Create the resources and the access rules:

```bash
cd ~/shadowhunter && python3 setup_mobius.py
```

## 5. Gateway services and monitoring

Start the bridge, the live dashboard and the simulated node:

```bash
~/shadowhunter/start.sh
```

Start Node-RED, InfluxDB and Grafana:

```bash
cd ~/lab7
cp .env.example .env     # then put your own values in .env
mkdir -p pki && cp ~/pki/ca.crt ~/pki/dashboard.crt ~/pki/dashboard.key pki/
docker compose up -d
```

Then:

1. Turn on the Node-RED login (`adminAuth` in its `settings.js`), add the InfluxDB nodes and import [`flows.json`](../monitoring/flows.json) and [`telemetry-addon.json`](../monitoring/telemetry-addon.json).
2. Add InfluxDB (Flux) as a data source in Grafana and import [`grp9-soc-dashboard.json`](../monitoring/grp9-soc-dashboard.json).
3. Install the log shipper with the steps at the top of [`logshipper.service`](../monitoring/logshipper.service).

## 6. Board

1. Wire the board as in [this photo](figures/photo_board_wired.jpg). The pins are listed at the top of the firmware.
2. Make a signing key and put its public half in `firmware/shadowhunter_sensor/update_key.h`:

```bash
mkdir -p ~/.shadowhunter
openssl ecparam -name prime256v1 -genkey -noout -out ~/.shadowhunter/update_signing.key
openssl ec -in ~/.shadowhunter/update_signing.key -pubout
```

3. Open `firmware/shadowhunter_sensor` in the Arduino IDE. Install the ESP32 boards package and the Adafruit DHT sensor library. Upload it to the board.
4. Give the board its identity from the laptop:

```powershell
pip install -r laptop/requirements.txt
python laptop/provision.py csr sensor01.csr
```

5. Copy `sensor01.csr` to `~/pki` on the gateway and sign it:

```bash
cd ~/pki && openssl x509 -req -in sensor01.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 90 -sha256 \
  -extfile ~/shadowhunter/client.ext -out sensor01.crt
```

6. Copy `ca.crt` and `sensor01.crt` back to the laptop and finish the setup:

```powershell
python laptop/provision.py certs ca.crt sensor01.crt
python laptop/provision.py wifi
python laptop/provision.py gateway auto
python laptop/provision.py status
```

The board's private key never leaves the board.

## 7. Laptop

Make an SSH key for the gateway. The scripts expect it at `~/.ssh/shadowhunter_vm`.

```powershell
ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\shadowhunter_vm
```

Add the public key to `~/.ssh/authorized_keys` on the gateway and test the login. Step 8 turns off passwords.

## 8. Retention and hardening

Take a snapshot of the virtual machine first.

```bash
~/shadowhunter/finish.sh     # log rotation and 30 day deletion
~/shadowhunter/harden.sh     # firewall, SSH, bridge user, auditor account
```

Run `harden.sh` over SSH from the admin laptop. That address becomes the only one that can connect. Both scripts accept `undo`.

After hardening, the bridge is a system service that runs from `/opt/bridge`. Read its log with `journalctl -u bridge`. If you change `bridge.py`, `cse.py` or `readings.py`, copy the file there and restart the service.

Next: [run the demo](demo.md) or [run the tests](testing.md).
