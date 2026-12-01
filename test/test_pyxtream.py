# test_pyxtream.py

import json
import os
import sys
import requests
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, mock_open, patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from pyxtream import Channel, Episode, Group, Season, Serie, XTream, constants
from pyxtream.schemaValidator import SchemaType, schemaValidator

# Mock data for provider connection
mock_provider_name = "Test Provider"
mock_provider_username = "test_user"            # Must be the same as in the MOCK_AUTH_DATA
mock_provider_password = "test_pass"            # Must be the same as in the MOCK_AUTH_DATA
mock_provider_url = "http://test.server.com"    # Must be the same as in the MOCK_AUTH_DATA


# Mock data for testing
MOCK_AUTH_DATA = {
    "user_info": {
        "username": mock_provider_username,
        "password": mock_provider_password,
        "exp_date": str(int((datetime.now() + timedelta(days=30)).timestamp()))
    },
    "server_info": {
        "url": "test.server.com",
        "https_port": "443"
    }
}

MOCK_CATEGORIES = [
    {"category_id": 1, "category_name": "Live TV"},
    {"category_id": 2, "category_name": "Movies"}
]

MOCK_STREAMS = [
    {"num": 1, "stream_id": 1, "name": "Channel 1", "stream_type": "live", "category_id": "1",
     "stream_icon": f"{mock_provider_url}/icon1.png", "added": "1638316800"},
    {"num": 2, "stream_id": 2, "name": "Movie 1", "stream_type": "movie", "category_id": "2",
     "stream_icon": f"{mock_provider_url}/icon2.png", "added": "1638316800", "container_extension": "mp4"}
]

MOCK_SERIES = [
    {
        "num": 1, "name": "Test Series", "series_id": 1, "last_modified": "1638316800",
        "cover": f"{mock_provider_url}/cover.jpg", "plot": "Test plot", "cast": "Test cast",
        "director": "Test director", "genre": "Action", "releaseDate": "2021-01-01",
        "rating": "5", "category_id": "1"
    }
]

MOCK_SERIES_INFO = {
    "seasons": [
        {"season_number": 1, "name": "Season 1",
         "cover": f"{mock_provider_url}/cover1.jpg"}
    ],
    "episodes": {
        "1": [
            {"id": 1, "title": "Episode 1", "container_extension": "mp4",
             "info": {}, "episode_num": 1}
        ]
    }
}


# Fixture for environment setup
@pytest.fixture(scope="module")
def mock_xtream(tmp_path_factory):
    cache_dir = tmp_path_factory.mktemp("xtream_cache")
    # Patching dirname and expanduser to avoid touching real home dirs
    with patch('requests.get') as mock_get, \
         patch('os.path.expanduser', return_value=str(cache_dir)):
        mock_get.return_value.ok = True
        mock_get.return_value.json.return_value = MOCK_AUTH_DATA
        USE_FLASK = False
        xtream = XTream(
            provider_name=mock_provider_name,
            provider_username=mock_provider_username,
            provider_password=mock_provider_password,
            provider_url=mock_provider_url,
            cache_path=str(cache_dir)
        )
        return xtream


def test_authentication(mock_xtream):
    assert mock_xtream.state["authenticated"] is True
    assert mock_xtream.state["offline"] is False
    assert mock_xtream.authorization["username"] == mock_provider_username
    assert mock_xtream.authorization["password"] == mock_provider_password


def test_channel_initialization(mock_xtream):
    stream_info = {
        "stream_id": "123",
        "name": "Test Channel",
        "stream_icon": f"{mock_provider_url}/icon.png",
        "stream_type": "live",
        "category_id": "1",
        "added": "1638316800",
        "container_extension": "ts"
    }
    channel = Channel(mock_xtream, "Test Group", stream_info)
    assert channel.id == "123"
    assert channel.name == "Test Channel"
    assert channel.logo == f"{mock_provider_url}/icon.png"
    assert channel.group_title == "Test Group"
    assert channel.url.startswith(
        f"{mock_provider_url}/live/{mock_provider_username}/{mock_provider_password}/123.ts"
        )


def test_channel_export_json(mock_xtream):
    stream_info = {"stream_id": "1", "name": "C1", "stream_icon": "icon", "stream_type": "live", "category_id": "1", "added": "1638316800"}
    channel = Channel(mock_xtream, "Group", stream_info)
    exported = channel.export_json()
    assert exported["url"] == channel.url
    assert exported["logo_path"] == channel.logo_path


def test_defensive_parsing_quirks(mock_xtream: XTream) -> None:
    # Channel with missing/empty/null added, is_adult, category_id
    ch = Channel(mock_xtream, "Live TV", {
        "stream_id": 99,
        "name": "Quirky Channel",
        "stream_type": "live",
        "stream_icon": None,
        "added": "",
        "is_adult": None,
        "category_id": ""
    })
    assert ch.added == 0
    assert ch.is_adult == 0

    # Channel with unknown stream_type does not crash on missing attributes
    unknown_ch = Channel(mock_xtream, "Live TV", {
        "stream_id": 100,
        "name": "Unknown",
        "stream_type": "weird_type"
    })
    assert unknown_ch.raw == {}

    # Serie without last_modified or series_id
    s = Serie(mock_xtream, {"name": "Quirky Series", "cover": ""})
    assert s.added == 0
    assert s.series_id == 0
    assert s.raw["added"] == "0"


def test_group_initialization():
    group_info = {"category_id": 1, "category_name": "Live TV"}
    group = Group(group_info, "Live")
    assert group.group_id == 1
    assert group.name == "Live TV"
    assert group.group_type == 0  # TV_GROUP


def test_group_region_names():
    group_info = {"category_name": "AR | Arab TV"}
    group = Group(group_info, "Live")
    assert group.region_shortname == "AR"
    assert group.region_longname == "Arab"


def test_serie_initialization(mock_xtream):
    series_info = {
        "series_id": 1,
        "name": "Test Series",
        "cover": f"{mock_provider_url}/cover.jpg",
        "last_modified": "1638316800",
        "plot": "Test plot",
        "youtube_trailer": "http://youtube.com/trailer",
        "genre": "Action"
    }
    serie = Serie(mock_xtream, series_info)
    assert serie.series_id == 1
    assert serie.name == "Test Series"
    assert serie.logo == f"{mock_provider_url}/cover.jpg"
    assert serie.url.startswith(
        f"{mock_provider_url}/series/{mock_provider_username}/{mock_provider_password}/1/"
        )
    assert serie.plot == "Test plot"
    assert serie.youtube_trailer == "http://youtube.com/trailer"
    assert serie.genre == "Action"
    assert isinstance(serie.seasons, dict)
    assert isinstance(serie.episodes, dict)


def test_serie_export_json(mock_xtream):
    serie = Serie(mock_xtream, {"series_id": 1, "name": "S1", "cover": "c", "last_modified": "1", "category_id": "1"})
    assert "logo_path" in serie.export_json()


def test_episode_initialization(mock_xtream):
    series_info = {"cover": f"{mock_provider_url}/cover.jpg"}
    episode_info = {
        "id": 1,
        "title": "Episode 1",
        "container_extension": "mp4",
        "info": {},
        "episode_num": 1
    }
    episode = Episode(mock_xtream, series_info, "Test Group", episode_info)
    assert episode.id == 1
    assert episode.title == "Episode 1"


def test_load_categories(mock_xtream):
    with patch.object(mock_xtream, '_get_request', return_value=MOCK_CATEGORIES) as mock_get:
        # Test live categories
        categories = mock_xtream._load_categories_from_provider(mock_xtream.live_type)
        assert len(categories) == 2
        assert categories[0]["category_name"] == "Live TV"


def test_load_streams(mock_xtream):
    with patch.object(mock_xtream, '_get_request', return_value=MOCK_STREAMS) as mock_get:
        # Test live streams
        streams = mock_xtream._load_streams_from_provider(mock_xtream.live_type)
        assert len(streams) == 2
        assert streams[0]["name"] == "Channel 1"


def test_validate_url(mock_xtream):
    assert mock_xtream._validate_url("http://valid.url") is True
    assert mock_xtream._validate_url("invalid.url") is False


def test_slugify(mock_xtream):
    assert mock_xtream._slugify("Test String!") == "test string!"
    assert mock_xtream._slugify("movie_1.mp4") == "movie_1.mp4"
    assert mock_xtream._slugify("123ABC") == "123abc"


def test_get_logo_local_path(mock_xtream):
    logo_url = f"{mock_provider_url}/logo.png"
    expected_path = os.path.join(
        mock_xtream.cache_path,
        "test provider-logo.png"
    )
    assert mock_xtream._get_logo_local_path(logo_url) == expected_path


def test_load_iptv_full_flow(mock_xtream):
    """Tests the complex load_iptv method which covers significant logic."""
    mock_xtream.state["loaded"] = False  # Force reload

    with patch.object(mock_xtream, '_load_from_file', return_value=None), \
         patch.object(mock_xtream, '_get_request') as mock_req, \
         patch.object(mock_xtream, '_save_to_file', return_value=True):

        # Return sequence for: 
        # 1. Live Categories, 2. Live Streams, 
        # 3. VOD Categories, 4. VOD Streams, 
        # 5. Series Categories, 6. Series Streams
        mock_req.side_effect = [
            MOCK_CATEGORIES, MOCK_STREAMS,
            MOCK_CATEGORIES, MOCK_STREAMS,
            MOCK_CATEGORIES, MOCK_SERIES
        ]

        success = mock_xtream.load_iptv()
        assert success is True
        assert len(mock_xtream.channels) > 0
        assert len(mock_xtream.movies) > 0
        assert len(mock_xtream.series) > 0


def test_search_stream(mock_xtream):
    # Assuming test_load_iptv_full_flow populated lists
    results = mock_xtream.search_stream("Channel", return_type="LIST")
    assert any(res["name"] == "Channel 1" for res in results)

    json_results = mock_xtream.search_stream("Movie", return_type="JSON", stream_type=["movies"])
    assert "Movie 1" in json_results

    # Invalid regex does not crash search_stream
    assert mock_xtream.search_stream("*", return_type="LIST") == []
    assert mock_xtream.search_stream("*", return_type="JSON") == "[]"


def test_rest_api_search_special_characters(mock_xtream: XTream) -> None:
    pytest.importorskip("flask")
    from pyxtream.rest_api import FlaskWrap

    ch = Channel(mock_xtream, "Live TV", {
        "stream_id": 50, "name": "Star*Channel", "stream_type": "live",
        "stream_icon": "", "added": "1638316800"
    })
    orig_channels = mock_xtream.channels
    mock_xtream.channels = [ch]
    try:
        wrap = FlaskWrap("test", mock_xtream, debug=False)
        client = wrap.app.test_client()
        resp = client.get('/stream_search/*')
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert len(data) == 1
        assert data[0]["name"] == "Star*Channel"

        # Empty search returns all streams or all streams of a specific type
        resp_all = client.get('/stream_search')
        assert resp_all.status_code == 200
        assert len(json.loads(resp_all.data)) >= 1

        resp_type = client.get('/stream_search_type/channels')
        assert resp_type.status_code == 200
        assert any(item["name"] == "Star*Channel" for item in json.loads(resp_type.data))
    finally:
        mock_xtream.channels = orig_channels


def test_search_stream_added_after(mock_xtream: XTream) -> None:
    old_ts = 1638316800  # 2021-12-01 00:00:00 UTC
    new_ts = 1704067200  # 2024-01-01 00:00:00 UTC

    old_movie = Channel(mock_xtream, "VOD", {
        "stream_id": 10, "name": "Old Movie", "stream_type": "movie",
        "stream_icon": "", "added": str(old_ts), "container_extension": "mp4"
    })
    new_movie = Channel(mock_xtream, "VOD", {
        "stream_id": 11, "name": "New Movie", "stream_type": "movie",
        "stream_icon": "", "added": str(new_ts), "container_extension": "mp4"
    })
    new_series = Serie(mock_xtream, {
        "name": "New Series", "series_id": 20, "last_modified": str(new_ts),
        "cover": ""
    })

    orig_movies = mock_xtream.movies
    orig_series = mock_xtream.series
    mock_xtream.movies = [old_movie, new_movie]
    mock_xtream.series = [new_series]

    try:
        # Cutoff at 2023-01-01 UTC (aware)
        cutoff_aware = datetime(2023, 1, 1, tzinfo=timezone.utc)
        res = mock_xtream.search_stream("New|Old", stream_type=("movies", "series"), added_after=cutoff_aware)
        names = [item["name"] for item in res]
        assert names == ["New Movie", "New Series"]

        # Exact timestamp boundary should be excluded (strictly greater than)
        cutoff_exact = datetime.fromtimestamp(new_ts, timezone.utc)
        res_exact = mock_xtream.search_stream("New", stream_type=("movies",), added_after=cutoff_exact)
        assert res_exact == []

        # Naive datetime is treated as UTC
        cutoff_naive = datetime(2023, 1, 1)
        res_naive = mock_xtream.search_stream(".*Movie", stream_type=("movies",), added_after=cutoff_naive)
        assert [item["name"] for item in res_naive] == ["New Movie"]
    finally:
        mock_xtream.movies = orig_movies
        mock_xtream.series = orig_series


def test_get_series_info_by_id(mock_xtream):
    series_obj = Serie(mock_xtream, {"series_id": 1, "name": "Test", "cover": "c", "last_modified": "1"})
    with patch.object(mock_xtream, '_get_request', return_value=MOCK_SERIES_INFO):
        mock_xtream.get_series_info_by_id(series_obj)
        assert "Season 1" in series_obj.seasons
        assert len(series_obj.seasons["Season 1"].episodes) > 0


def test_download_video(mock_xtream):
    # Mock a movie in the collection
    movie = Channel(mock_xtream, "VOD", MOCK_STREAMS[1])
    mock_xtream.movies = [movie]

    with patch.object(mock_xtream, '_download_video_impl', return_value=True):
        # Updated to use the new single-argument signature
        path = mock_xtream.download_video(2)
        assert "movie 1.mp4" in path


def test_offline_fallback_authentication(tmp_path):
    """Test that if connection fails, it falls back to offline mode if cache exists."""
    cache_dir = tmp_path / "fallback_cache"
    cache_dir.mkdir()
    
    provider_name = "FallbackProvider"
    # Create a dummy cache file so _fallback_to_offline finds valid data
    dummy_cache_file = cache_dir / "fallbackprovider-all_groups_Live.json"
    dummy_cache_file.write_text(json.dumps([]))

    # Mock connection failure and reduce max attempts to speed up the test
    with patch('requests.get', side_effect=requests.exceptions.ConnectionError), \
         patch('pyxtream.pyxtream.AUTH_MAX_ATTEMPTS', 1):
        
        xt = XTream(
            provider_name=provider_name,
            provider_username="offline_user",
            provider_password="offline_password",
            provider_url="http://offline.server",
            cache_path=str(cache_dir)
        )
    
    assert xt.state["authenticated"] is True
    assert xt.state["offline"] is True
    assert xt.authorization["username"] == "offline_user"
    assert "player_api.php" in xt.base_url


def test_authentication_total_failure(tmp_path):
    """Test that if connection fails and NO cache exists, authentication is False."""
    cache_dir = tmp_path / "empty_cache"
    cache_dir.mkdir()

    with patch('requests.get', side_effect=requests.exceptions.ConnectionError), \
         patch('pyxtream.pyxtream.AUTH_MAX_ATTEMPTS', 1):
        
        xt = XTream(
            provider_name="FailingProvider",
            provider_username="user",
            provider_password="pass",
            provider_url="http://fail.server",
            cache_path=str(cache_dir)
        )
    
    assert xt.state["authenticated"] is False
    assert xt.state["offline"] is False


def test_offline_mode_ignores_age(tmp_path):
    """Test that offline mode forces loading files even if they are technically 'stale'."""
    cache_dir = tmp_path / "stale_cache"
    cache_dir.mkdir()
    
    filename = "stale-all_groups_Live.json"
    full_path = cache_dir / filename
    dummy_data = [{"category_id": "1", "category_name": "Stale Group"}]
    full_path.write_text(json.dumps(dummy_data))

    # Create an offline instance
    with patch('requests.get', side_effect=requests.exceptions.ConnectionError), \
         patch('pyxtream.pyxtream.AUTH_MAX_ATTEMPTS', 1):
        xt = XTream("stale", "u", "p", "http://s", cache_path=str(cache_dir), reload_time_sec=10)
        xt.state["offline"] = True # Ensure offline is true

    # Even if threshold is 10s and file is theoretically stale (default behavior), 
    # it should load because state['offline'] is True.
    loaded_data = xt._load_from_file("all_groups_Live.json")
    assert loaded_data == dummy_data


def test_offline_mode_skips_network_requests(mock_xtream: XTream) -> None:
    original_offline = mock_xtream.state["offline"]
    mock_xtream.state["offline"] = True
    try:
        series_obj = Serie(mock_xtream, {"series_id": 1, "name": "Test", "cover": "c", "last_modified": "1"})
        with patch("requests.get") as mock_get:
            assert mock_xtream._get_request("http://api.url") is None
            assert mock_xtream.vodInfoByID(1) is None
            assert mock_xtream.liveEpgByStream(1) is None
            assert mock_xtream.liveEpgByStreamAndLimit(1, 5) is None
            assert mock_xtream.allLiveEpgByStream(1) is None
            assert mock_xtream.allEpg() is None
            assert mock_xtream.get_series_info_by_id(series_obj) is None
            assert mock_xtream.download_video(2) == ""
            assert mock_xtream._download_video_impl("http://test.com/v.mp4", "/tmp/v.mp4") is False
            mock_get.assert_not_called()
    finally:
        mock_xtream.state["offline"] = original_offline


def test_download_video_impl_resume(mock_xtream):
    url = "http://test.com/video.ts"
    filename = os.path.join(mock_xtream.cache_path, "test.ts")

    # Mock existing file for resume
    with patch('os.path.exists', return_value=True), \
         patch('os.path.getsize', return_value=100), \
         patch('requests.get') as mock_get, \
         patch('builtins.open', mock_open()) as mocked_file:

        mock_response = Mock()
        mock_response.status_code = 206
        mock_response.headers = {'content-type': 'video/mp2t', 'content-length': '500'}
        mock_response.iter_content.return_value = [b'data']
        mock_get.return_value = mock_response

        res = mock_xtream._download_video_impl(url, filename)
        assert res is True
        # Verify that Range was passed to requests.get correctly
        assert mock_get.call_args[1]['headers']['Range'] == 'bytes=100-'


def test_download_video_impl_missing_and_text_content_type(mock_xtream):
    url = "http://test.com/video.ts"
    filename = os.path.join(mock_xtream.cache_path, "test_ct.ts")

    # Missing content-type header should still allow downloading
    with patch('os.path.exists', return_value=False), \
         patch('requests.get') as mock_get, \
         patch('builtins.open', mock_open()):

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {'content-length': '4'}
        mock_response.iter_content.return_value = [b'data']
        mock_get.return_value = mock_response

        assert mock_xtream._download_video_impl(url, filename) is True

    # Text content-type should be rejected
    with patch('os.path.exists', return_value=False), \
         patch('requests.get') as mock_get:

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {'content-type': 'text/html', 'content-length': '15'}
        mock_get.return_value = mock_response

        assert mock_xtream._download_video_impl(url, filename) is False


def test_get_request_progress(mock_xtream):
    with patch('requests.get') as mock_get, \
         patch('sys.stdout', new_callable=Mock):
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.iter_content.return_value = [b'{"key": "val"}']
        mock_get.return_value = mock_resp

        data = mock_xtream._get_request("http://api.url")
        assert data == {"key": "val"}


def test_epg_and_info_helpers(mock_xtream):
    with patch.object(mock_xtream, '_get_request', return_value={"data": "test"}):
        assert mock_xtream.vodInfoByID(1) == {"data": "test"}
        assert json.loads(mock_xtream.vodInfoByID(1, "JSON")) == {"data": "test"}
        assert mock_xtream.liveEpgByStream(1) == {"data": "test"}
        assert mock_xtream.allEpg() == {"data": "test"}

    with patch.object(mock_xtream, '_get_request', return_value=None):
        assert mock_xtream.vodInfoByID(1, "JSON") == "{}"


def test_rest_api_get_vod_info(mock_xtream: XTream) -> None:
    pytest.importorskip("flask")
    from pyxtream.rest_api import FlaskWrap

    wrap = FlaskWrap("test", mock_xtream, debug=False)
    client = wrap.app.test_client()

    sample_vod = {"info": {"plot": "A great movie", "genre": "Action"}, "movie_data": {}}
    with patch.object(mock_xtream, '_get_request', return_value=sample_vod):
        resp = client.get('/get_vod_info/42')
        assert resp.status_code == 200
        assert json.loads(resp.data) == sample_vod


def test_rest_api_play_stream(mock_xtream: XTream) -> None:
    pytest.importorskip("flask")
    from pyxtream.rest_api import FlaskWrap

    live_ch = Channel(mock_xtream, "Live TV", MOCK_STREAMS[0])
    orig_channels = mock_xtream.channels
    mock_xtream.channels = [live_ch]

    wrap = FlaskWrap("test", mock_xtream, debug=False)
    client = wrap.app.test_client()

    try:
        # Offline mode returns 503
        mock_xtream.state["offline"] = True
        assert client.get(f'/play/live/{live_ch.id}').status_code == 503
        mock_xtream.state["offline"] = False

        # Missing ffmpeg returns 501
        with patch('shutil.which', return_value=None):
            assert client.get(f'/play/live/{live_ch.id}').status_code == 501

        # Unknown stream_id returns 404
        with patch('shutil.which', return_value='/usr/bin/ffmpeg'):
            assert client.get('/play/live/999999').status_code == 404

        # Valid stream remuxes and cleans up subprocess
        mock_proc = Mock()
        mock_proc.stdout.read.side_effect = [b'ftypmp42', b'']
        mock_proc.poll.return_value = None
        with patch('shutil.which', return_value='/usr/bin/ffmpeg'), \
             patch('subprocess.Popen', return_value=mock_proc) as mock_popen:
            resp = client.get(f'/play/live/{live_ch.id}')
            assert resp.status_code == 200
            assert resp.mimetype == 'video/mp4'
            assert resp.data == b'ftypmp42'
            mock_popen.assert_called_once()
            mock_proc.terminate.assert_called_once()
    finally:
        mock_xtream.channels = orig_channels
        mock_xtream.state["offline"] = False


def test_get_state(mock_xtream):
    state = json.loads(mock_xtream.get_state())
    assert "offline" in state
    assert state["authenticated"] is True
    assert state["exp_date"] == MOCK_AUTH_DATA["user_info"]["exp_date"]


def test_get_last_7days(mock_xtream):
    mock_xtream.movies_7days = [Channel(mock_xtream, "VOD", MOCK_STREAMS[1])]
    res = json.loads(mock_xtream.get_last_7days())
    assert len(res) == 1


def test_get_download_progress_validation(mock_xtream: XTream) -> None:
    """Verify that download progress returns zeroed data for mismatched stream IDs.

    This test ensures that when a client polls for a specific stream_id that is not
    currently being downloaded, the API returns a safe, zeroed-out state rather
    than stale progress from a different stream.

    Args:
        mock_xtream (XTream): The mocked XTream client instance.
    """
    # Setup active progress for a specific stream
    mock_xtream.download_progress = {'StreamId': 123, 'Total': 1000, 'Progress': 500}

    # Requesting progress for a mismatched ID should return reset values
    mismatched_res = json.loads(mock_xtream.get_download_progress(999))
    assert mismatched_res['StreamId'] == 999
    assert mismatched_res['Total'] == 0
    assert mismatched_res['Progress'] == 0

    # Requesting progress for the matching ID should return actual values
    matching_res = json.loads(mock_xtream.get_download_progress(123))
    assert matching_res['Progress'] == 500
    assert matching_res['Total'] == 1000


def test_search_stream_performance_large_dataset(mock_xtream: XTream) -> None:
    """Benchmark search_stream performance with a dataset of 400,000 items.

    This test populates the XTream instance with a massive number of mock channels
    and movies to verify that the linear search remains within an acceptable
    latency threshold.

    Args:
        mock_xtream (XTream): The mocked XTream client instance.
    """
    # Create lightweight mock data
    base_info = {
        "stream_id": 1, "stream_icon": "", "stream_type": "movie",
        "category_id": "1", "added": "1638316800", "container_extension": "mp4"
    }

    # Efficiently populate 400k items
    large_movies = []
    for i in range(200000):
        info = base_info.copy()
        info["name"] = f"Movie Number {i}"
        large_movies.append(Channel(mock_xtream, "VOD", info))

    large_channels = []
    for i in range(200000):
        info = base_info.copy()
        info["name"] = f"Live Channel {i}"
        info["stream_type"] = "live"
        large_channels.append(Channel(mock_xtream, "Live", info))

    # Swap current collections with the large ones
    original_movies = mock_xtream.movies
    original_channels = mock_xtream.channels
    mock_xtream.movies = large_movies
    mock_xtream.channels = large_channels

    try:
        start_time = time.perf_counter()
        results = mock_xtream.search_stream("Movie Number 199999", return_type="LIST")
        duration = time.perf_counter() - start_time

        assert len(results) == 1
        # Threshold of 2.0 seconds is generous for 400k items in Python
        assert duration < 2.0, f"Search took too long: {duration:.4f}s"
    finally:
        # Restore original state
        mock_xtream.movies = original_movies
        mock_xtream.channels = original_channels


def test_schema_validation():
    """Ensure the schema validator correctly identifies valid and invalid data."""
    # 1. Valid Group (Sanity Check)
    valid_group = {"category_id": "1", "category_name": "Test Group", "parent_id": 0}
    assert schemaValidator(valid_group, SchemaType.GROUP) is True

    # 2. Invalid Series Info (Missing required field 'name')
    # According to series_info_schema, 'name' and 'category_id' are required.
    invalid_series = {"category_id": "10"} 
    assert schemaValidator(invalid_series, SchemaType.SERIES_INFO) is False

    # 3. Invalid Live Stream (Type mismatch)
    # live_schema expects 'num' to be an integer, not a string
    invalid_live = {
        "num": "not_an_int", 
        "name": "Invalid Channel",
        "stream_type": "live",
        "stream_id": 100
    }
    assert schemaValidator(invalid_live, SchemaType.LIVE) is False

    # 4. Unknown Schema Type (Edge case)
    assert schemaValidator({}, "NON_EXISTENT_TYPE") is False


def test_multiple_instances_isolation(tmp_path):
    """Test that 4 instances of the XTream class are fully isolated when used at the same time."""
    configs = []
    # 1. Define 4 distinct configurations
    for i in range(4):
        configs.append({
            "name": f"Provider {i}",
            "url": f"http://server{i}.com",
            "user": f"user{i}",
            "pass": f"pass{i}",
            "cache": str(tmp_path / f"cache{i}"),
            "auth_data": {
                "user_info": {
                    "username": f"user{i}",
                    "password": f"pass{i}",
                    "exp_date": str(int((datetime.now() + timedelta(days=30)).timestamp()))
                },
                "server_info": {"url": f"server{i}.com", "https_port": "443"}
            }
        })

    instances = []
    # 2. Mock requests.get to handle different URLs based on the user/pass credentials
    with patch('requests.get') as mock_get:
        def side_effect(url, **kwargs):
            for c in configs:
                if c["user"] in url and c["pass"] in url:
                    resp = Mock()
                    resp.ok = True
                    resp.json.return_value = c["auth_data"]
                    return resp
            return Mock(ok=False, status_code=401)

        mock_get.side_effect = side_effect

        # 3. Create 4 instances
        for c in configs:
            # Ensure the directory exists so XTream doesn't reject the custom path
            os.makedirs(c["cache"], exist_ok=True)
            instances.append(XTream(
                provider_name=c["name"],
                provider_username=c["user"],
                provider_password=c["pass"],
                provider_url=c["url"],
                cache_path=c["cache"]
            ))

    # 4. Verify isolation
    for i in range(4):
        inst = instances[i]
        config = configs[i]
        assert inst.name == config["name"]
        assert inst.username == config["user"]
        assert inst.cache_path == config["cache"]
        assert inst.authorization["username"] == config["user"]
        assert inst.state["authenticated"] is True

        # Verify that modifying mutable collections in one instance doesn't affect others
        inst.groups.append(f"unique_to_{i}")
        inst.state[f"flag_{i}"] = True

        # Test catch-all group isolation
        # Create a dummy channel and add it to the catch-all group of this instance
        dummy_channel = Channel(inst, "dummy", {
            "stream_id": "99", "name": "N", "stream_icon": "http://i.com",
            "stream_type": "live", "added": "1638316800"
        })
        inst.live_catch_all_group.channels.append(dummy_channel)

        for j in range(4):
            if i != j:
                assert f"unique_to_{i}" not in instances[j].groups
                assert f"flag_{i}" not in instances[j].state
                # Check that the dummy channel is NOT found in other instances' groups
                assert dummy_channel not in instances[j].live_catch_all_group.channels
