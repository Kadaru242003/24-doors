"""Box, through the Fly.io gateway: read one CSV, write one result page. There is no key here,
only ids from the environment. No error says anything about what a file holds."""
import json, os, re, urllib.error, urllib.parse, urllib.request

LIMIT = 5 << 20

class BoxError(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None

WEB = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

def ident(name):
    v = os.environ.get(name, "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", v): raise BoxError(f"{name} is not set, so Box is not connected yet")
    return v

def base():
    gate = os.environ.get("GATEWAY", "http://sprite.internal/v1/gateway").rstrip("/")
    return f"{gate}/box/{ident('BOX_CONN')}"     # /2.0 reads, /upload writes

def call(url, what, data=None, headers=None):
    """Returns (status, headers, body). HTTP errors come back as a status; a dead line raises."""
    try:
        try: r = WEB.open(urllib.request.Request(url, data, headers or {}), timeout=30)
        except urllib.error.HTTPError as e: r = e
        with r: body = r.read(LIMIT + 1)
        size = r.headers.get("Content-Length")
    except Exception as e:                     # some of these quote the data or the link, so say the type only
        raise BoxError(f"{what}: no answer ({type(e).__name__})") from None
    if len(body) > LIMIT: raise BoxError(f"{what}: Box sent more than 5 MB")
    if size and size.isdigit() and int(size) != len(body): raise BoxError(f"{what}: the answer was cut short")
    return r.status, r.headers, body

HINT = {401: "sign in to Box again in the Fly.io dashboard", 403: "the connector's policy does not allow this Sprite or this path",
        404: "no such file or folder for this Box account", 429: "Box asks us to slow down", 202: "Box is still preparing the file"}
def fail(what, status): raise BoxError(f"{what}: Box answered {status}" + (f", {HINT[status]}" if status in HINT else "")) from None

def download(file_id):
    """The gateway may follow Box's redirect itself, or hand it to us. Both work."""
    what = "reading the CSV"
    status, head, body = call(f"{base()}/2.0/files/{file_id}/content", what)
    if status in (301, 302, 303, 307, 308):
        to = urllib.parse.urlsplit(head.get("Location", ""))
        # The link is a short-lived secret: follow it only to Box's download host, and never print it.
        if to.scheme != "https" or to.hostname != "dl.boxcloud.com" or to.port not in (None, 443) or to.username:
            raise BoxError(f"{what}: Box redirected somewhere unexpected, not followed")
        status, head, body = call(to.geturl(), f"{what} from dl.boxcloud.com")
    if status != 200: fail(what, status)
    return body

def send(path, attributes, page, what):
    mark = "24doors" + os.urandom(12).hex()    # Box insists that attributes come before the file
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="attributes"\r\n\r\n{json.dumps(attributes)}\r\n'
            f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="{attributes["name"]}"\r\n'
            f'Content-Type: text/html\r\n\r\n').encode() + page + f"\r\n--{mark}--\r\n".encode()
    return call(base() + path, what, body, {"Content-Type": f"multipart/form-data; boundary={mark}"})

def upload(page, name="24-doors-result.html"):
    """Replace the page BOX_RESULT if its id is set. Otherwise put it in BOX_FOLDER, or replace it there."""
    what = "saving the result page"
    if os.environ.get("BOX_RESULT"): file_id = ident("BOX_RESULT")
    else:
        status, _, body = send("/upload/files/content", dict(name=name, parent=dict(id=ident("BOX_FOLDER"))), page, what)
        if status in (200, 201): return
        if status != 409: fail(what, status)
        try: file_id = json.loads(body)["context_info"]["conflicts"]["id"]
        except (ValueError, KeyError, TypeError): file_id = ""
        if not re.fullmatch(r"\d{1,30}", str(file_id)): fail(what, status)
    status, _, _ = send(f"/upload/files/{file_id}/content", dict(name=name), page, what)
    if status not in (200, 201): fail(what, status)
