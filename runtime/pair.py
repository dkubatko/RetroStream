import base64
import http.client
import json
from pathlib import Path
import ssl
import sys

client = 'Mac' if sys.argv[1:] == ['Mac'] else 'Apple TV'
pin = sys.stdin.read().strip()
if len(pin) != 4 or not pin.isdigit():
    sys.exit('Expected four digits')
password = (Path.home()/'.config/sunshine/admin').read_text().strip()
auth = base64.b64encode(f'retro:{password}'.encode()).decode()
# Sunshine has a self-signed certificate. Only connect inside the container.
connection = http.client.HTTPSConnection('127.0.0.1', 47990, timeout=10,
                                         context=ssl._create_unverified_context())
connection.request('GET', '/api/pin', headers={'Authorization': 'Basic '+auth})
pending = json.load(connection.getresponse())['pairings']
if not pending:
    sys.exit('Open RetroStream in Moonlight, then run this again with the new PIN.')
if len(pending) != 1:
    sys.exit('More than one device is pairing. Keep only the desired request open and retry.')
payload = {'pairing_id': pending[0]['id'], 'pin': pin, 'name': client}
connection.request('POST', '/api/pin', json.dumps(payload),
                   {'Authorization':'Basic '+auth,'Content-Type':'application/json'})
response = connection.getresponse()
if response.status != 200 or not json.load(response).get('status'):
    sys.exit('Pairing failed. Select Tower again in Moonlight to get a new PIN.')
print(f'PIN accepted. Check Moonlight on {client}.')
