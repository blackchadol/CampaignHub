"""Windows-compatible WSGI server for local access and HTTPS tunnel origin."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from waitress import serve

if __name__ == '__main__':
    serve(create_app(),host='127.0.0.1',port=5000,threads=8,
          trusted_proxy='127.0.0.1',trusted_proxy_headers={'x-forwarded-proto','x-forwarded-for'},
          clear_untrusted_proxy_headers=True,max_request_body_size=18*1024*1024)
