from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .registry.service import wire


def response(archive,gate,raw):
    route = urlsplit(raw)
    operations = {'/healthz':((),lambda:{'ribbonline':'ready'}),'/cards':((),archive.summaries),
                  '/through':(('shift',),gate.lanes),'/shift':(('shift',),gate.inspect),
                  '/receipt':(('shift','strip'),gate.entry)}
    if route.path=='/':
        return 200,{'ribbonline':'reference station','routes':sorted(operations)}
    selected = operations.get(route.path)
    if selected is None:
        return 404,{'error':'unknown workbench route'}
    keys,call = selected
    supplied = parse_qs(route.query,keep_blank_values=True)
    if supplied.keys()!=set(keys) or any(len(items)!=1 or not items[0] for items in supplied.values()):
        return 400,{'error':'provide each query argument exactly once'}
    try:
        return 200,call(*(supplied[key][0] for key in keys))
    except ValueError as failure:
        return 400,{'error':str(failure)}


def serve(archive,gate,host,port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status,result = response(archive,gate,self.path)
            body = wire(result)+b'\n'
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer((host,port),Handler) as server:
        server.serve_forever()
