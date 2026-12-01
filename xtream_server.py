#!/usr/bin/python3
"""
Mock Xtream Codes IPTV Server for pyxtream testing and development.
"""

import os
import re
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple

from flask import Flask, jsonify, request, Response, send_from_directory

app = Flask(__name__)

# --- Mock Data ---
MOCK_USER = "test_user"
MOCK_PASS = "test_pass"
VOD_DIR = os.getenv("XTREAM_VOD_DIR", "./vod")
SERIES_DIR = os.getenv("XTREAM_SERIES_DIR", "./series")

SERIES_INFO_MAP: Dict[int, Dict[str, Any]] = {}
EPISODE_FILE_MAP: Dict[int, Tuple[str, str]] = {}


def discover_vod_streams(folder: str) -> List[Dict[str, Any]]:
    """Scan a directory for video files and generate Xtream-compatible metadata.

    Args:
        folder (str): The local path to scan for video files.

    Returns:
        List[Dict[str, Any]]: A list of dictionaries representing discovered movies.
    """
    streams = []
    if not os.path.isdir(folder):
        return streams

    video_extensions = ('.mp4', '.mkv', '.avi', '.ts')
    # Sort files to ensure stable IDs across restarts
    files = sorted([f for f in os.listdir(folder) if f.lower().endswith(video_extensions)])

    for idx, filename in enumerate(files, start=1):
        name, ext = os.path.splitext(filename)
        file_full_path = os.path.join(folder, filename)
        stream_id = 200 + idx
        container_ext = ext.lstrip('.')
        streams.append({
            "url": f"http://localhost:5050/movie/{MOCK_USER}/{MOCK_PASS}/{stream_id}.{container_ext}",
            "num": idx,
            "name": name,
            "stream_type": "movie",
            "stream_id": stream_id,
            "stream_icon": "https://via.placeholder.com/150",
            "rating": 0.0,
            "rating_5based": 0.0,
            "added": str(int(os.path.getmtime(file_full_path))),
            "category_id": "2",
            "container_extension": container_ext,
            "custom_sid": "",
            "direct_source": "",
            "logo_path": f"/home/superolmo/.xtream-cache/mockserver-{name.lower().replace(' ', '')}.jpg"
        })
    return streams

def discover_series_streams(folder: str) -> List[Dict[str, Any]]:
    """Scan subdirectories for series and episodes.

    Assumes a structure like: folder/Series Name/Season 1/Episode.mp4
    or: folder/Series Name/Episode.mp4

    Args:
        folder (str): The local path to scan for series.

    Returns:
        List[Dict[str, Any]]: A list of dictionaries representing discovered series.
    """
    series_list = []
    if not os.path.isdir(folder):
        return series_list

    video_extensions = ('.mp4', '.mkv', '.avi', '.ts')
    dirs = sorted([d for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d))])

    for idx, series_name in enumerate(dirs, start=1):
        series_id = 300 + idx
        series_path = os.path.join(folder, series_name)

        series_entry = {
            "num": idx,
            "name": series_name,
            "series_id": series_id,
            "cover": "https://via.placeholder.com/150",
            "plot": f"Auto-discovered series: {series_name}",
            "cast": "Unknown",
            "director": "Unknown",
            "genre": "Unknown",
            "releaseDate": "2024-01-01",
            "last_modified": str(int(os.path.getmtime(series_path))),
            "rating": "0.0",
            "rating_5based": 0,
            "category_id": "3"
        }
        series_list.append(series_entry)

        seasons_dict = {}
        episodes_dict = {}

        ep_idx_global = 1
        for root, _, files in os.walk(series_path):
            rel_path = os.path.relpath(root, series_path)
            season_num = 1
            if rel_path != ".":
                match = re.search(r"Season\s*(\d+)", rel_path, re.I)
                if match:
                    season_num = int(match.group(1))

            if season_num not in seasons_dict:
                seasons_dict[season_num] = {
                    "season_number": season_num,
                    "name": f"Season {season_num}",
                    "id": season_num
                }

            season_key = str(season_num)
            if season_key not in episodes_dict:
                episodes_dict[season_key] = []

            for filename in sorted(files):
                if filename.lower().endswith(video_extensions):
                    name, ext = os.path.splitext(filename)
                    episode_id = series_id * 1000 + ep_idx_global

                    ep_entry = {
                        "id": str(episode_id),
                        "title": name,
                        "container_extension": ext.lstrip('.'),
                        "episode_num": len(episodes_dict[season_key]) + 1,
                        "season": season_num,
                        "info": {"plot": f"Episode: {name}"},
                        "direct_source": ""
                    }
                    episodes_dict[season_key].append(ep_entry)
                    EPISODE_FILE_MAP[episode_id] = (series_path, os.path.join(rel_path, filename) if rel_path != "." else filename)
                    ep_idx_global += 1

        SERIES_INFO_MAP[series_id] = {
            "seasons": sorted(seasons_dict.values(), key=lambda x: x["season_number"]),
            "info": series_entry,
            "episodes": episodes_dict
        }

    return series_list

USER_INFO = {
    "user_info": {
        "username": MOCK_USER,
        "password": MOCK_PASS,
        "message": "Hello from Mock Server",
        "auth": 1,
        "status": "Active",
        "exp_date": str(int((datetime.now() + timedelta(days=365)).timestamp())),
        "is_trial": "0",
        "active_cons": "0",
        "max_connections": "5",
        "revoked": "0",
        "created_at": "1609459200",
        "allowed_output_formats": ["mks", "ts", "m3u8"]
    },
    "server_info": {
        "url": "localhost",
        "port": "5050",
        "https_port": "5051",
        "server_protocol": "http",
        "rtmp_port": "8000",
        "timezone": "UTC",
        "timestamp": int(time.time())
    }
}

LIVE_CATEGORIES = [{"category_id": "1", "category_name": "Mock Live TV", "parent_id": 0}]
VOD_CATEGORIES = [{"category_id": "2", "category_name": "Mock Movies", "parent_id": 0}]
SERIES_CATEGORIES = [{"category_id": "3", "category_name": "Mock Series", "parent_id": 0}]

LIVE_STREAMS = [
    {
        "num": 1,
        "name": "Mock News 24/7",
        "stream_type": "live",
        "stream_id": 101,
        "stream_icon": "https://via.placeholder.com/150",
        "epg_channel_id": "news.mock",
        "added": "1638316800",
        "category_id": "1",
        "custom_sid": "",
        "tv_archive": 0,
        "direct_source": "",
        "tv_archive_duration": 0
    }
]

VOD_STREAMS = discover_vod_streams(VOD_DIR)

SERIES_STREAMS = discover_series_streams(SERIES_DIR)


@app.route('/player_api.php')
def player_api() -> Any:
    """Xtream Codes Player API Endpoint.

    Handles authentication and various actions like getting categories or streams.
    """
    username = request.args.get('username')
    password = request.args.get('password')
    action = request.args.get('action')
    series_id_arg = request.args.get('series_id')

    if username != MOCK_USER or password != MOCK_PASS:
        return jsonify({"message": "Invalid credentials"}), 401

    if not action:
        return jsonify(USER_INFO)

    handlers: Dict[str, Any] = {
        "get_live_categories": LIVE_CATEGORIES,
        "get_live_streams": LIVE_STREAMS,
        "get_vod_categories": VOD_CATEGORIES,
        "get_vod_streams": VOD_STREAMS,
        "get_series_categories": SERIES_CATEGORIES,
        "get_series": SERIES_STREAMS,
        "get_series_info": lambda: SERIES_INFO_MAP.get(int(series_id_arg or 0), {}),
        "get_vod_info": lambda: {"info": VOD_STREAMS[0], "movie_data": {"container_extension": "mp4"}},
        "get_short_epg": {"epg_listings": []}
    }

    result = handlers.get(action, [])
    if callable(result):
        return jsonify(result())
    return jsonify(result)


@app.route('/<stream_type>/<username>/<password>/<stream_id>.<ext>')
def serve_stream(stream_type: str, username: str, password: str, stream_id: str, ext: str) -> Response:
    """Mock video stream server.

    Simulates serving a video file with support for HTTP Range headers to test
    pyxtream's download resumption logic.
    """
    if username != MOCK_USER or password != MOCK_PASS:
        return Response("Unauthorized", status=401)

    # If the stream is a movie and exists in VOD_DIR, serve the actual file
    if stream_type == "movie":
        target = next((s for s in VOD_STREAMS if str(s["stream_id"]) == stream_id), None)
        if target:
            filename = f"{target['name']}.{ext}"
            file_path = os.path.join(VOD_DIR, filename)
            if os.path.isfile(file_path):
                return send_from_directory(VOD_DIR, filename)

    # If the stream is a series episode and exists, serve it
    if stream_type == "series":
        file_info = EPISODE_FILE_MAP.get(int(stream_id))
        if file_info:
            series_path, rel_filename = file_info
            return send_from_directory(series_path, rel_filename)

    # Create 10MB of dummy data
    content_size = 10 * 1024 * 1024

    range_header = request.headers.get('Range', None)
    if range_header:
        # Very basic range handling for testing resumption
        start_byte = int(range_header.replace('bytes=', '').split('-')[0])
        remaining = content_size - start_byte
        data = b'0' * remaining
        res = Response(data, status=206, mimetype='video/mp4')
        res.headers['Content-Range'] = f'bytes {start_byte}-{content_size-1}/{content_size}'
        res.headers['Content-Length'] = remaining
    else:
        data = b'0' * content_size
        res = Response(data, status=200, mimetype='video/mp4')
        res.headers['Content-Length'] = content_size

    return res


if __name__ == '__main__':
    print("Starting Mock Xtream Server on http://localhost:5050")
    print(f"Credentials: {MOCK_USER} / {MOCK_PASS}")
    print("-" * 40)
    print(f"Movies Discovered: {len(VOD_STREAMS)}")
    print(f"Series Discovered: {len(SERIES_STREAMS)}")
    print(f"Total Episodes:    {len(EPISODE_FILE_MAP)}")
    print("-" * 40)
    print(VOD_STREAMS)
    app.run(port=5050)
