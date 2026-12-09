# MuseoDigitale — Museo Aurora (simulato)

Prototipo sviluppato per il Project Work 22, L-31 Informatica per le Aziende Digitali. **Solo finalità dimostrative.**

## Avvio (Python 3.10+, senza pacchetti esterni)

```bash
python app.py
```

Aprire http://localhost:8000 in un browser. Al primo avvio si crea `museo.db` con quattro eventi dimostrativi. Si può reimpostare la demo eliminando il file `museo.db` **a server fermo**. Impostare `PORT=8080` per cambiare porta (su Windows: `set PORT=8080`).

## Test

```bash
python -m unittest discover -s tests -v
```

## Architettura

Browser HTML/CSS/JS → HTTP/JSON REST → Python `ThreadingHTTPServer` → SQLite. Tabelle `events`, `bookings`, `feedback`; le query hanno parametri e le prenotazioni usano transazioni `BEGIN IMMEDIATE` per evitare overbooking concorrente.

## Endpoint

| Metodo | Rotta | Uso |
| --- | --- | --- |
| GET | `/api/events` | Elenca eventi e disponibilità |
| POST | `/api/bookings` | Prenota: `{"event_id":1,"visitor":"Mario Rossi","email":"mario@example.it","seats":2}` |
| POST | `/api/feedback` | Invia: `{"event_id":1,"rating":5,"comment":"Bella visita"}` |
| GET | `/api/feedback` | Ultimi 20 commenti |
| GET | `/api/dashboard` | Dati aggregati |

Per gli errori vengono restituiti JSON con campo `error` e status HTTP appropriato (400, 404, 409, 413). Per il caso di overbooking la risposta è 409.

## Limiti e sicurezza

Prototipo locale: non include autenticazione amministratore, informativa privacy, consensi, gestione completa GDPR, TLS, gestione pagamenti, invio email, anti-spam e protezione CSRF. I nomi/email inseriti sono memorizzati localmente: **usare dati fittizi durante la valutazione**. La dashboard è volutamente pubblica e mostra solo statistiche anonime. Non pubblicare il server su Internet così com'è. Prima di uso reale: autenticazione e ruoli, HTTPS, politiche di conservazione e cancellazione dati, logging sicuro, audit, rate limiting, backup, gestione cookie e controlli di accesso.
