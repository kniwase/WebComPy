from __future__ import annotations

import email.message
import urllib.error
from unittest.mock import call, patch

import pytest

from webcompy_cli._pyodide_downloader import PyodideDownloadError, download_pyodide_wheel
from webcompy_cli._pyodide_lock import PyodideLockFetchError, fetch_pyodide_lock
from webcompy_cli._runtime_downloader import (
    RuntimeDownloadError,
    _download_file,
    _urlopen_with_retry,
)


class _FakeResponse:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def read(self) -> bytes:
        return self._data


def _http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://example.com/asset", code, "error", email.message.Message(), None)


class TestUrlopenWithRetry:
    @pytest.mark.parametrize(
        "transient_error",
        [
            urllib.error.URLError("temporary failure"),
            _http_error(429),
            _http_error(503),
        ],
    )
    def test_retries_transient_errors_then_succeeds(self, transient_error):
        with (
            patch("webcompy_cli._runtime_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = [transient_error, _FakeResponse(b"payload")]

            data = _urlopen_with_retry("https://example.com/asset", timeout=30)

        assert data == b"payload"
        assert mock_urlopen.call_count == 2
        mock_sleep.assert_called_once_with(1.0)

    def test_closes_retryable_http_error_before_sleeping(self):
        err = _http_error(503)
        with (
            patch.object(err, "close") as mock_close,
            patch("webcompy_cli._runtime_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = [err, _FakeResponse(b"payload")]

            data = _urlopen_with_retry("https://example.com/asset", timeout=30)

        assert data == b"payload"
        mock_close.assert_called_once_with()
        mock_sleep.assert_called_once_with(1.0)

    def test_does_not_retry_http_404(self):
        with (
            patch("webcompy_cli._runtime_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = _http_error(404)

            with pytest.raises(urllib.error.HTTPError) as exc_info:
                _urlopen_with_retry("https://example.com/asset", timeout=30)

        assert exc_info.value.code == 404
        assert mock_urlopen.call_count == 1
        mock_sleep.assert_not_called()

    def test_raises_after_max_attempts_exhausted(self):
        with (
            patch("webcompy_cli._runtime_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = urllib.error.URLError("persistent failure")

            with pytest.raises(urllib.error.URLError, match="persistent failure"):
                _urlopen_with_retry("https://example.com/asset", timeout=30)

        assert mock_urlopen.call_count == 3
        assert mock_sleep.call_args_list == [call(1.0), call(2.0)]


class TestDownloadWrappersRetryExhaustion:
    def test_download_file_wraps_exhausted_retries(self, tmp_path):
        with (
            patch("webcompy_cli._runtime_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = urllib.error.URLError("persistent failure")

            with pytest.raises(RuntimeDownloadError, match="Failed to download"):
                _download_file("https://example.com/asset", tmp_path / "asset")

        assert mock_urlopen.call_count == 3
        assert mock_sleep.call_args_list == [call(1.0), call(2.0)]

    def test_download_pyodide_wheel_wraps_exhausted_retries(self, tmp_path):
        with (
            patch("webcompy_cli._pyodide_downloader.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = urllib.error.URLError("persistent failure")

            with pytest.raises(PyodideDownloadError, match="Failed to download"):
                download_pyodide_wheel(
                    "sample-1.0-py3-none-any.whl", "0.29.3", "abc123", tmp_path / ".webcompy_modules"
                )

        assert mock_urlopen.call_count == 3
        assert mock_sleep.call_args_list == [call(1.0), call(2.0)]

    def test_fetch_pyodide_lock_wraps_exhausted_retries(self, tmp_path):
        with (
            patch("webcompy_cli._pyodide_lock.urllib.request.urlopen") as mock_urlopen,
            patch("webcompy_cli._runtime_downloader.time.sleep") as mock_sleep,
        ):
            mock_urlopen.side_effect = urllib.error.URLError("persistent failure")

            with pytest.raises(PyodideLockFetchError, match="Failed to fetch Pyodide lock"):
                fetch_pyodide_lock("0.29.3", tmp_path / ".webcompy_modules")

        assert mock_urlopen.call_count == 3
        assert mock_sleep.call_args_list == [call(1.0), call(2.0)]
