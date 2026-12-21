"""Beim Bau: Anbieterfehler in der Werkzeug-Schleife bis zu zweimal wiederholen.

Bricht ein Modellaufruf zwischen zwei Werkzeugschritten ab (Fehler im Stream, HTTP 429/5xx oder
Verbindungsfehler), beendet Open WebUI sonst die ganze Antwort mit „Provider returned an error“.
Dieser Patch wiederholt genau diesen Aufruf nach 5 und 20 Sekunden (ANBIETER_VERSUCHE, Standard 3
Versuche, 1 = aus). Was der gescheiterte Versuch schon ausgegeben hat, wird verworfen; die
erledigten Werkzeugschritte davor bleiben. Erst wenn der letzte Versuch scheitert, erscheint der
Fehler wie bisher. Der erste Aufruf einer Antwort (vor jedem Werkzeugschritt) ist nicht betroffen.
Passt eine Stelle nach einem Update nicht mehr, bricht der Bau ab.
"""
import sys

DATEI = sys.argv[1] if len(sys.argv) > 1 else "/app/backend/open_webui/utils/middleware.py"
MARKE = "# [ha-addons] Anbieter-Wiederholung"

# 1. Zustand im Gültigkeitsbereich von stream_body_handler und Werkzeug-Schleife
A_ZUSTAND = "            tool_calls = []\n\n            last_assistant_message = None\n"
E_ZUSTAND = (
    "            tool_calls = []\n"
    f"            {MARKE}: still = Fehler im Stream nicht melden, sondern merken (Versuch wird wiederholt)\n"
    "            _anbieter_versuch = {'still': False, 'fehler': None}\n"
    "\n"
    "            last_assistant_message = None\n"
)

# 2. Die drei Stellen, an denen der Stream-Handler einen Anbieterfehler meldet
def _still(einrueckung: str, fehler: str) -> str:
    e = " " * einrueckung
    return (
        f"{e}if _anbieter_versuch['still']:  {MARKE}\n"
        f"{e}    _anbieter_versuch['fehler'] = str({fehler})[:300] or 'Provider returned an error'\n"
        f"{e}    break\n"
    )

A_ROH = "                                if raw_error:\n                                    finish_reason = 'failed'\n"
E_ROH = A_ROH + _still(36, "raw_error")
A_RESP = (
    "                                        if response_metadata.get('error'):\n"
    "                                            finish_reason = 'failed'\n"
)
E_RESP = A_RESP + _still(44, "response_metadata['error']")
A_CHAT = (
    "                                    if error:\n"
    "                                        await flush_pending_delta_data()\n"
    "                                        finish_reason = 'failed'\n"
)
E_CHAT = A_CHAT + _still(40, "error")

# 3. Modellaufruf in der Werkzeug-Schleife: Versuche statt einmal
A_AUFRUF = """                        res = await generate_chat_completion(
                            request,
                            new_form_data,
                            user,
                            bypass_system_prompt=True,
                        )

                        if isinstance(res, StreamingResponse):
                            # Reset response-relative output indices; keep prior output as the UI history prefix.
                            prior_output = list(full_output())
                            # Trim the trailing empty placeholder message
                            # so it doesn't persist as a ghost item once
                            # the new stream produces real content.
                            if (
                                prior_output
                                and prior_output[-1].get('type') == 'message'
                                and prior_output[-1].get('status') == 'in_progress'
                            ):
                                msg_parts = prior_output[-1].get('content', [])
                                if not msg_parts or (len(msg_parts) == 1 and not msg_parts[0].get('text', '').strip()):
                                    prior_output.pop()
                                    stream_size = 0
                            output = []
                            output_start = len(prior_output)
                            if not stream_size:
                                await save_current_response_stream()
                            try:
                                current_usage = await stream_body_handler(res, new_form_data)
                            finally:
                                log_model_usage(request, user, form_data['model'], current_usage)
                        elif getattr(res, 'status_code', 200) >= 400:
                            await emit_message_error(get_message_error_content(get_response_error_detail(res)))
                            break
                        else:
                            break
"""
E_AUFRUF = f"""                        {MARKE}: bei Anbieterfehler denselben Aufruf wiederholen
                        import os as _os
                        try:
                            _anbieter_max = max(1, int(_os.environ.get('ANBIETER_VERSUCHE') or 3))
                        except ValueError:
                            _anbieter_max = 3
                        _anbieter_ende = False
                        for _anbieter_nr in range(1, _anbieter_max + 1):
                            _anbieter_versuch['still'] = _anbieter_nr < _anbieter_max
                            _anbieter_versuch['fehler'] = None
                            _anbieter_vorher = (list(prior_output), list(output), len(tool_calls))
                            try:
                                res = await generate_chat_completion(
                                    request,
                                    new_form_data,
                                    user,
                                    bypass_system_prompt=True,
                                )
                            except Exception as _anbieter_e:
                                _art = type(_anbieter_e)
                                if not (_anbieter_versuch['still'] and (
                                    _art.__module__.split('.')[0] == 'aiohttp' or isinstance(_anbieter_e, asyncio.TimeoutError)
                                )):
                                    raise
                                _anbieter_versuch['fehler'] = f'{{_art.__name__}}: {{_anbieter_e}}'[:300]
                                res = None

                            if res is None:
                                pass
                            elif isinstance(res, StreamingResponse):
                                # Reset response-relative output indices; keep prior output as the UI history prefix.
                                prior_output = list(full_output())
                                # Trim the trailing empty placeholder message
                                # so it doesn't persist as a ghost item once
                                # the new stream produces real content.
                                if (
                                    prior_output
                                    and prior_output[-1].get('type') == 'message'
                                    and prior_output[-1].get('status') == 'in_progress'
                                ):
                                    msg_parts = prior_output[-1].get('content', [])
                                    if not msg_parts or (len(msg_parts) == 1 and not msg_parts[0].get('text', '').strip()):
                                        prior_output.pop()
                                        stream_size = 0
                                output = []
                                output_start = len(prior_output)
                                if not stream_size:
                                    await save_current_response_stream()
                                try:
                                    current_usage = await stream_body_handler(res, new_form_data)
                                finally:
                                    log_model_usage(request, user, form_data['model'], current_usage)
                            elif getattr(res, 'status_code', 200) >= 400:
                                if _anbieter_versuch['still'] and res.status_code in (408, 429, 500, 502, 503, 504):
                                    _anbieter_versuch['fehler'] = f'HTTP {{res.status_code}}'
                                else:
                                    await emit_message_error(get_message_error_content(get_response_error_detail(res)))
                                    _anbieter_ende = True
                            else:
                                _anbieter_ende = True

                            if not _anbieter_versuch['fehler']:
                                if _anbieter_nr > 1:
                                    await event_emitter({{
                                        'type': 'status',
                                        'data': {{'description': f'Anbieterfehler überbrückt (Versuch {{_anbieter_nr}}/{{_anbieter_max}})', 'done': True}},
                                    }})
                                break
                            # Gescheiterten Versuch verwerfen: Ausgabe und angefangene Werkzeugaufrufe
                            prior_output, output = list(_anbieter_vorher[0]), list(_anbieter_vorher[1])
                            output_start = len(prior_output)
                            del tool_calls[_anbieter_vorher[2]:]
                            _anbieter_pause = (5, 20, 60)[min(_anbieter_nr, 3) - 1]
                            log.warning(
                                'Anbieterfehler in der Werkzeug-Schleife, Versuch %s/%s, neuer Versuch in %s s: %s',
                                _anbieter_nr, _anbieter_max, _anbieter_pause, _anbieter_versuch['fehler'],
                            )
                            await event_emitter({{
                                'type': 'status',
                                'data': {{'description': f'Anbieterfehler, neuer Versuch {{_anbieter_nr + 1}}/{{_anbieter_max}} in {{_anbieter_pause}} s', 'done': False}},
                            }})
                            await asyncio.sleep(_anbieter_pause)
                        _anbieter_versuch['still'] = False
                        if _anbieter_ende:
                            break
"""

STELLEN = [
    ("Zustand", A_ZUSTAND, E_ZUSTAND),
    ("Stream-Fehler (roh)", A_ROH, E_ROH),
    ("Stream-Fehler (Responses)", A_RESP, E_RESP),
    ("Stream-Fehler (Chat)", A_CHAT, E_CHAT),
    ("Modellaufruf Werkzeug-Schleife", A_AUFRUF, E_AUFRUF),
]

text = open(DATEI, encoding="utf-8").read()
if MARKE in text:
    print("anbieter_wiederholen: schon gepatcht")
    sys.exit(0)
for name, anker, einsatz in STELLEN:
    n = text.count(anker)
    if n != 1:
        sys.exit(f"anbieter_wiederholen: Stelle {name} {n}x gefunden statt 1x – Patch an neue Open-WebUI-Version anpassen")
    text = text.replace(anker, einsatz)
compile(text, DATEI, "exec")
open(DATEI, "w", encoding="utf-8").write(text)
print("anbieter_wiederholen: eingesetzt")
