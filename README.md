# 📺 PyXtream

[![PyPI version](https://img.shields.io/pypi/v/pyxtream.svg)](https://pypi.org/project/pyxtream/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

**PyXtream** is a high-performance, asynchronous-friendly Python library designed to interface with Xtream Codes IPTV panels. It handles authentication, data ingestion, caching, and stream management with a focus on precision and reliability.

Originally engineered to power [Hypnotix](https://github.com/linuxmint/hypnotix), PyXtream is optimized for applications requiring structured access to Live TV, VOD, and Series content.

---

## ✨ Key Features

-   **🚀 Industrial Grade Ingestion**: Efficiently loads thousands of channels and groups into structured Python objects.
-   **🔒 Full Instance Isolation**: Built for multi-provider environments. Every instance maintains its own groups, channels, and state without global side effects.
-   **📁 Smart Caching & Offline Fallback**: Integrated file-based caching with configurable TTL (`reload_time_sec=-1` for persistence mode) and automatic fallback to local cache when the provider is unreachable.
-   **🛡️ Schema Validation**: Uses `jsonschema` to validate provider responses, ensuring data integrity against non-standard API implementations.
-   **🔍 Advanced Search**: Regex-powered searching across Live, VOD, and Series collections, with optional `added_after` date filtering.
-   **📥 Stream Downloader**: Robust video downloading with built-in **resume support** (HTTP Range headers) and automatic stream type resolution.
-   **🌐 REST API & Web UI**: Optional Flask-based microservice and Bootstrap 5 / Video.js viewer with lazy-loaded movie details, `.ts` Live TV/VOD playback (via `ffmpeg`), language filtering, and account expiration countdown.
-   **📅 EPG Support**: Full access to XMLTV data and short-term EPG for live channels.

---

## 📦 Installation

Install the core library:

```shell
pip install pyxtream
```

Optionally, to use the REST API service and Web UI, install the `flask` extra (and have `ffmpeg` installed on `PATH` for `.ts` stream playback in the browser):

```shell
pip install pyxtream[flask]
```


# Quick Start

## Your own application

Integrating in your application is simple. Initialization and loading of IPTV channels and groups is done with the following code.

```python
from pyxtream import XTream
xt = XTream(servername, username, password, url)
if xt.auth_data != {}:
    xt.load_iptv()
else:
    print("Could not connect")
```

Once completed, all the data can be found in `xTream.groups`, `xTream.channels`, `xTream.movies`, `xTream.series`. Series do not contains the information for all the Seasons and Episodes. Those are loaded separately when needed by calling the following function using a Series object from `xTream.series` array of dictionaries.

```python
xt.get_series_info_by_id(series_obj)
```

At this point, the `series_obj` will have both Seasons and Episodes populated.

## Functional Test

To run the functional test, you can create a `.env` file in the project root with your provider credentials:

```env
PROVIDER_NAME="My Provider"
PROVIDER_URL="http://example.com:8080"
PROVIDER_USERNAME="your_username"
PROVIDER_PASSWORD="your_password"
```
Alternatively, you can modify the variables directly in `functional_test.py`. Start the application with:

```shell
python3 functional_test.py
```

The functional test will allow you to authenticate on startup, load and search streams. If Flask is installed, a simple website will be available at http://localhost:5000 to allow you to search and play streams.

## 🧪 Testing

To run unit tests and generate an interactive HTML coverage report:

```shell
python3 -m pytest --cov=pyxtream --cov-report=html test/test_pyxtream.py
```

The report will be generated in the `htmlcov/` directory. Open `htmlcov/index.html` in your web browser to view the detailed results.

## Applications using PyXtream

Applications using PyXtream PYPI package

- xtreamPOC - https://github.com/sght500/xtreamPOC - Project is a Proof of Concept (POC) that leverages pyxtream, MPV, and NiceGUI to demonstrate the use of Xtream Portal Codes.

Applications using PyXtream files

- Hypnotix - https://github.com/linuxmint/hypnotix - Hypnotix is an IPTV streaming application with support for live TV, movies and series.

# API

## Classes:

Below are the domain classes exported by `pyxtream`. They are heavily influenced by the application Hypnotix.

- `Channel`
- `Group`
- `Episode`
- `Serie`
- `Season`

## Instance Collections:

`xt.groups` (`list[Group]`)

`xt.channels` (`list[Channel]`)

`xt.series` (`list[Serie]`)

`xt.movies` (`list[Channel]`)

## Functions:

- `xt.authenticate()`
- `xt.load_iptv()`
- `xt.get_series_info_by_id(get_series: Serie)`
- `xt.search_stream(keyword: str, ignore_case: bool = True, return_type: str = "LIST", stream_type: list = ("series", "movies", "channels"), added_after: datetime = None)`
- `xt.download_video(stream_id: int)`
- `xt.get_download_progress(stream_id: int = None)`
- `xt.get_last_7days()` / `xt.get_last_30days()`
- `xt.get_state()`
- `xt.vodInfoByID(vod_id, return_type: str = "DICT")`
- `xt.liveEpgByStream(stream_id)`
- `xt.liveEpgByStreamAndLimit(stream_id, limit)`
- `xt.allLiveEpgByStream(stream_id)`
- `xt.allEpg()`

# Versioning
Follows the Semantic Versioning from https://semver.org/
- Increment the MAJOR version when you make incompatible API changes.
- Increment the MINOR version when you add functionality in a backwards-compatible manner.
- Increment the PATCH version when you make backwards-compatible bug fixes.

Detailed history of changes can be found in the [CHANGELOG.md](CHANGELOG.md) file.
