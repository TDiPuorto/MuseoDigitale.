"""MuseoDigitale demo: standard-library Python HTTP API + SQLite."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import json, sqlite3, os, re
from datetime import datetime, date

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('MUSEO_DB', ROOT / 'museo.db'))


def connect():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('PRAGMA busy_timeout=10000')
    return c


def initialize():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL, event_date TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity > 0));
        CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), visitor TEXT NOT NULL, email TEXT NOT NULL, seats INTEGER NOT NULL CHECK(seats BETWEEN 1 AND 10), created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), comment TEXT NOT NULL, created_at TEXT NOT NULL);
        ''')
        if not c.execute('SELECT COUNT(*) FROM events').fetchone()[0]:
            c.executemany('INSERT INTO events(title,description,event_date,capacity) VALUES(?,?,?,?)', [
                ('Percorsi del Rinascimento', 'Visita guidata alle opere e agli artisti del Rinascimento.', '2027-04-10', 25),
                ('Arte e territorio', 'Laboratorio didattico sul patrimonio culturale locale.', '2027-04-18', 20),
                ('Notte al museo', 'Percorso serale tra le collezioni permanenti.', '2027-05-08', 30),
                ('Restauro dal vivo', 'Dimostrazione introduttiva alle tecniche conservative.', '2027-05-22', 15),
            ])


def event_rows():
    with connect() as c:
        return [dict(r) for r in c.execute('''SELECT e.*, e.capacity - COALESCE(SUM(b.seats),0) AS available
          FROM events e LEFT JOIN bookings b ON e.id=b.event_id GROUP BY e.id ORDER BY e.event_date''')]


def reserve(data):
    try:
        event_id = int(data.get('event_id', 0)); seats = int(data.get('seats', 0))
    except (TypeError, ValueError):
        return 400, {'error': 'Evento o numero posti non valido'}
    visitor = str(data.get('visitor','')).strip(); email=str(data.get('email','')).strip()
    if not (2 <= len(visitor) <= 100) or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not (1 <= seats <= 10):
        return 400, {'error': 'Inserire nome, email valida e 1-10 posti'}
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('''SELECT e.capacity-COALESCE(SUM(b.seats),0) available
          FROM events e LEFT JOIN bookings b ON b.event_id=e.id WHERE e.id=? GROUP BY e.id''',(event_id,)).fetchone()
        if row is None: return 404, {'error':'Evento non trovato'}
        if row['available'] < seats: return 409, {'error':'Posti insufficienti'}
        cur=c.execute('INSERT INTO bookings(event_id,visitor,email,seats,created_at) VALUES(?,?,?,?,?)',
           (event_id,visitor,email,seats,datetime.now().isoformat(timespec='seconds')))
        return 201, {'id':cur.lastrowid,'message':'Prenotazione registrata','seats':seats}


def add_feedback(data):
    try: event_id=int(data.get('event_id',0)); rating=int(data.get('rating',0))
    except (ValueError,TypeError): return 400,{'error':'Valori numerici non validi'}
    comment=str(data.get('comment','')).strip()
    if rating not in range(1,6) or not (3 <= len(comment) <= 500): return 400,{'error':'Voto da 1 a 5 e commento da 3 a 500 caratteri'}
    with connect() as c:
        if not c.execute('SELECT 1 FROM events WHERE id=?',(event_id,)).fetchone(): return 404,{'error':'Evento non trovato'}
        cur=c.execute('INSERT INTO feedback(event_id,rating,comment,created_at) VALUES(?,?,?,?)',(event_id,rating,comment,datetime.now().isoformat(timespec='seconds')))
        return 201,{'id':cur.lastrowid,'message':'Feedback inserito'}


def dashboard():
    with connect() as c:
        e=c.execute('SELECT COUNT(*) FROM events').fetchone()[0]
        b=c.execute('SELECT COUNT(*), COALESCE(SUM(seats),0) FROM bookings').fetchone()
        f=c.execute('SELECT COUNT(*), ROUND(AVG(rating),2) FROM feedback').fetchone()
    return {'events':e,'bookings':b[0],'reserved_seats':b[1],'feedback_count':f[0],'average_rating':f[1]}

class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        raw=json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/events': return self.send_json(200,event_rows())
        if path=='/api/dashboard': return self.send_json(200,dashboard())
        if path=='/api/feedback':
            with connect() as c:
                rows=[dict(r) for r in c.execute('SELECT f.id,e.title,f.rating,f.comment,f.created_at FROM feedback f JOIN events e ON e.id=f.event_id ORDER BY f.id DESC LIMIT 20')]
            return self.send_json(200,rows)
        if path=='/': path='/index.html'
        if path not in ('/index.html','/style.css','/app.js'): return self.send_json(404,{'error':'Risorsa non trovata'})
        target=ROOT/'static'/path.lstrip('/')
        raw=target.read_bytes()
        mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'application/javascript; charset=utf-8'}[target.suffix]
        self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)

    def do_POST(self):
        path=urlparse(self.path).path
        if path not in ('/api/bookings','/api/feedback'): return self.send_json(404,{'error':'Endpoint non trovato'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size>20000 or size<=0: return self.send_json(413,{'error':'Dimensione richiesta non valida'})
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError()
        except (ValueError,json.JSONDecodeError): return self.send_json(400,{'error':'JSON non valido'})
        status, result=reserve(data) if path=='/api/bookings' else add_feedback(data)
        return self.send_json(status,result)

if __name__=='__main__':
    initialize()
    port=int(os.environ.get('PORT','8000'))
    print(f'MuseoDigitale: http://localhost:{port}')
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
