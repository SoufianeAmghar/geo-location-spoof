
from flask import Flask, request, send_file
import logging
import requests
import datetime
import os


app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Log file path in project root
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'client_logs.txt')

def get_client_ip():
    if request.headers.get('X-Forwarded-For'):
        ip = request.headers.get('X-Forwarded-For').split(',')[0]
    else:
        ip = request.remote_addr
    # Always use public IP if localhost
    if ip in ('127.0.0.1', '::1', 'localhost'):
        try:
            data = requests.get('https://ipinfo.io/json', timeout=3).json()
            ip = data.get('ip', ip)
            # Attach to request for downstream use
            request._ipinfo_data = data
        except Exception:
            pass
    return ip

def get_client_details(ip):
    # Use ipinfo.io for location, ISP, and GPS
    try:
        # Use cached ipinfo data if available (for localhost)
        data = getattr(request, '_ipinfo_data', None)
        if not data:
            resp = requests.get(f'https://ipinfo.io/{ip}/json', timeout=3)
            data = resp.json()
        location = data.get('city', '') + ', ' + data.get('region', '') + ', ' + data.get('country', '')
        isp = data.get('org', '')
        gps = data.get('loc', '')  # lat,lon
    except Exception:
        location = ''
        isp = ''
        gps = ''
    return location, isp, gps

def log_client_details(lat=None, lon=None):
    ip = get_client_ip()
    location, isp, gps = get_client_details(ip)
    # Accept browser info and geoPerm from client
    browser = request.headers.get('User-Agent', '')
    geoPerm = None
    if hasattr(request, 'browser_info'):
        browser = request.browser_info
    if hasattr(request, 'geoPerm_info'):
        geoPerm = request.geoPerm_info
    now = datetime.datetime.now().isoformat()
    log_lines = []
    # Always log IP-based geolocation
    log_lines.append(f"{now} | {ip} | {location} | {gps} (ipinfo) | {browser} | {isp} | geoPerm=None\n")
    # If browser provided lat/lon, log them as well
    if hasattr(request, 'lat') and hasattr(request, 'lon') and request.lat is not None and request.lon is not None:
        lat = request.lat
        lon = request.lon
        geoPerm = getattr(request, 'geoPerm_info', None)
        browser = getattr(request, 'browser_info', browser)
        vpn_flag = ""
        try:
            if gps and ',' in gps:
                ip_lat, ip_lon = map(float, gps.split(',')[0:2])
                dist = ((ip_lat - float(lat))**2 + (ip_lon - float(lon))**2)**0.5
                if dist > 1.0:
                    vpn_flag = "VPN?"
        except Exception:
            pass
        log_lines.append(f"{now} | {ip} | {location} | {lat},{lon} (browser) | {browser} | {isp} | geoPerm={geoPerm} {vpn_flag}\n")
    with open(LOG_FILE, 'a') as f:
        for line in log_lines:
            f.write(line)
    return ''.join(log_lines)

# Root endpoint: handle both GET (serve 404) and POST (log client details)
@app.route('/', methods=['GET', 'POST'])
def root():
    if request.method == 'POST':
        lat = lon = geoPerm = browser = None
        if request.is_json:
            data = request.get_json(silent=True)
            if data:
                lat = data.get('lat')
                lon = data.get('lon')
                geoPerm = data.get('geoPerm')
                browser = data.get('browser')
        request.lat = lat
        request.lon = lon
        request.geoPerm_info = geoPerm
        request.browser_info = browser
        log_line = log_client_details()
        return {'status': 'logged', 'log': log_line}, 200
    # GET: serve the 404 page
    return send_file('index.html')

@app.route('/log-hello', methods=['POST'])
def log_hello():
    app.logger.info('hello')
    logging.info('hello')  # root logger
    print('hello')         # direct console output for visibility
    return '', 204



if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
