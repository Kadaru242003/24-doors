"""What the vault really runs: the frozen vault.py, with the holes the review found closed around it.
The rule, the doors and the ledger are untouched."""
import os, random, sys
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vault import Vault, handler

class SafeVault(Vault):
    def open_slices(self):
        """A new secret order every time, and only the named columns, so weeks cannot be put back in time."""
        o = super().open_slices(); keep = [*o["habits"], *o["outcomes"]]
        o["slices"] = [[{k: d[k] for k in keep} for d in s] for s in o["slices"]]
        random.SystemRandom().shuffle(o["slices"]); return o
    def bet(self, b):
        """Name the set once. Otherwise a bet sent while new weeks are sealed could meet old doors and an empty ledger."""
        return Vault.bet(SafeVault(os.path.realpath(self.dir)), b)
    def _write(self, name, data):
        """Also flush the folder, so a power cut cannot bring back a ledger with fewer bets."""
        super()._write(name, data); fd = os.open(self.dir, os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)

class Server(ThreadingHTTPServer): request_queue_size = 64
# Outside a Sprite, only this computer may ask.
if __name__ == "__main__": Server((("0.0.0.0" if os.path.isdir("/home/sprite") else "127.0.0.1"), int(sys.argv[2])), handler(SafeVault(sys.argv[1]))).serve_forever()
