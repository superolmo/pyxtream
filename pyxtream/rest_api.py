"""
Rest API
"""

# Import Flask to control IPTV via REST API
import logging
import re
import shutil
import subprocess
from os import path
from threading import Thread

from flask import Flask
from flask import Response as FlaskResponse
from flask import stream_with_context
from pyxtream.constants import DEFAULT_FLASK_PORT


class EndpointAction(object):

    response: FlaskResponse

    def __init__(self, action, function_name):
        self.function_name = function_name
        self.action = action

    def __call__(self, **args):
        content_types = {
            'html': "text/html; charset=utf-8",
            'json': "text/json; charset=utf-8"
        }

        handlers = {
            # Add handlers here
            "stream_search_generic": lambda: self._handle_search(args.get('term', '')),
            "stream_search_with_type": lambda: self._handle_search(args.get('term', ''), args.get('type')),
            "download_stream": lambda: self.action(int(args['stream_id'])),
            "get_download_progress": lambda: self.action(int(args['stream_id'])),
            "get_last_7days": lambda: self.action(),
            "get_last_30days": lambda: self.action(),
            "home": lambda: self.action,
            "get_state": lambda: self.action(),
            "get_series": lambda: self.action(int(args['series_id']), "JSON"),
            "get_vod_info": lambda: self.action(int(args['vod_id']), "JSON")
        }

        answer = handlers[self.function_name]()
        content_type = content_types['json'] if self.function_name not in ('home') else content_types['html']

        self.response = FlaskResponse(answer, status=200, headers={"Content-Type": content_type})
        return self.response

    def _handle_search(self, term, stream_type=None):
        regex_term = r"^.*{}.*$".format(re.escape(term))
        if stream_type:
            stream_type = [stream_type] if stream_type else ("series", "movies", "channels")
            return self.action(regex_term, return_type='JSON', stream_type=stream_type)
        return self.action(regex_term, return_type='JSON')


class FlaskWrap(Thread):

    home_template = """
<!DOCTYPE html><html lang="en"><head></head><body>pyxtream API</body></html>
    """

    host: str = ""
    port: int = 0

    def __init__(self, name, xtream: object, html_template_folder: str = "",
                 host: str = "0.0.0.0", port: int = DEFAULT_FLASK_PORT, debug: bool = True
                 ):

        log = logging.getLogger('werkzeug')
        log.setLevel(logging.ERROR)

        self.host = host
        self.port = port
        self.debug = debug

        self.app = Flask(name)
        self.xt = xtream
        Thread.__init__(self)

        # Configure Thread
        self.name = "pyxtream REST API"
        self.daemon = True

        # Load HTML Home Template if any
        if html_template_folder != "":
            self.home_template_file_name = path.join(html_template_folder, "index.html")
            if path.isfile(self.home_template_file_name):
                with open(self.home_template_file_name, 'r', encoding="utf-8") as home_html:
                    self.home_template = home_html.read()

        # Add all endpoints
        self.add_endpoint(endpoint='/', endpoint_name='home', handler=[self.home_template, "home"])
        self.add_endpoint(endpoint='/stream_search',
                          endpoint_name='stream_search_all',
                          handler=[self.xt.search_stream, 'stream_search_generic']
                          )
        self.add_endpoint(endpoint='/stream_search_type/<type>',
                          endpoint_name='stream_search_all_with_type',
                          handler=[self.xt.search_stream, 'stream_search_with_type']
                          )
        self.add_endpoint(endpoint='/stream_search/<term>',
                          endpoint_name='stream_search_generic',
                          handler=[self.xt.search_stream, 'stream_search_generic']
                          )
        self.add_endpoint(endpoint='/stream_search/<term>/<type>',
                          endpoint_name='stream_search_with_type',
                          handler=[self.xt.search_stream, 'stream_search_with_type']
                          )
        self.add_endpoint(endpoint='/download_stream/<stream_type>/<stream_id>/',
                          endpoint_name='download_stream',
                          handler=[self.xt.download_video, "download_stream"]
                          )
        self.add_endpoint(endpoint='/get_download_progress/<stream_id>/',
                          endpoint_name='get_download_progress',
                          handler=[self.xt.get_download_progress, "get_download_progress"]
                          )
        self.add_endpoint(endpoint='/get_last_7days',
                          endpoint_name='get_last_7days',
                          handler=[self.xt.get_last_7days, "get_last_7days"]
                          )
        self.add_endpoint(endpoint='/get_last_30days',
                          endpoint_name='get_last_30days',
                          handler=[self.xt.get_last_30days, "get_last_30days"]
                          )
        self.add_endpoint(endpoint='/get_series/<series_id>',
                          endpoint_name='get_series',
                          handler=[self.xt._load_series_info_by_id_from_provider, "get_series"]
                          )
        self.add_endpoint(endpoint='/get_vod_info/<vod_id>',
                          endpoint_name='get_vod_info',
                          handler=[self.xt.vodInfoByID, "get_vod_info"]
                          )
        self.add_endpoint(endpoint='/get_state',
                          endpoint_name='get_state',
                          handler=[self.xt.get_state, "get_state"]
                          )
        self.app.add_url_rule('/play/<stream_type>/<int:stream_id>',
                              endpoint='play_stream',
                              view_func=self._play_stream)

    def _play_stream(self, stream_type: str, stream_id: int) -> FlaskResponse:
        """Stream a Live TV or VOD `.ts` stream remuxed to fragmented MP4 via ffmpeg.

        Args:
            stream_type (str): Either 'live' or 'movie'.
            stream_id (int): The unique ID of the stream.

        Returns:
            FlaskResponse: A streaming 'video/mp4' response or an HTTP error status.
        """
        if self.xt.state.get("offline"):
            return FlaskResponse("Offline mode active", status=503)

        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            return FlaskResponse("ffmpeg not found", status=501)

        collection = self.xt.channels if stream_type == "live" else self.xt.movies if stream_type == "movie" else []
        target = next((item for item in collection if getattr(item, "id", None) == stream_id), None)
        if target is None or not getattr(target, "url", None):
            return FlaskResponse("Stream not found", status=404)

        cmd = [ffmpeg_path, "-hide_banner", "-loglevel", "error"]
        user_agent = (getattr(self.xt, "connection_headers", None) or {}).get("User-Agent")
        if user_agent:
            cmd.extend(["-user_agent", user_agent])
        cmd.extend([
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-i", target.url,
            "-c:v", "copy",
            "-c:a", "aac",
            "-ac", "2",
            "-f", "mp4",
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            "pipe:1",
        ])

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def generate():
            try:
                while True:
                    chunk = proc.stdout.read(65536)
                    if not chunk:
                        break
                    yield chunk
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()

        return FlaskResponse(stream_with_context(generate()), status=200, mimetype="video/mp4")

    def run(self):
        self.app.run(debug=self.debug, use_reloader=False, host=self.host, port=self.port)

    def add_endpoint(self, endpoint=None, endpoint_name=None, handler=None):
        self.app.add_url_rule(endpoint, endpoint_name, EndpointAction(*handler))
