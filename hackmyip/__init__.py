"""HackMyIP — free IP geolocation API client for Python.

No API key, no signup. Every method returns the ``data`` payload directly and
raises :class:`HackMyIPError` when the API reports a failure, so callers never
have to unwrap ``{"success": ..., "data": ...}`` themselves.

    >>> import hackmyip
    >>> me = hackmyip.my_ip()
    >>> me["ip"]
    '203.0.113.7'
    >>> hackmyip.lookup("8.8.8.8")["location"]["country"]
    'US'
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Iterable, List, Optional

__version__ = "1.0.0"
__all__ = [
    "Client",
    "HackMyIPError",
    "my_ip",
    "lookup",
    "score",
    "breach",
    "dns",
    "whois",
    "rdns",
    "blacklist",
    "down",
    "bulk",
]

DEFAULT_BASE_URL = "https://hackmyip.com"
DEFAULT_TIMEOUT = 10.0


class HackMyIPError(RuntimeError):
    """Raised when the API returns an error or an unusable response.

    ``status`` is the HTTP status code when one was received, otherwise ``None``
    (for example on a network failure or malformed JSON).
    """

    def __init__(self, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class Client:
    """A thin, dependency-free client for the HackMyIP REST API.

    The module-level helpers (:func:`my_ip`, :func:`lookup`, ...) delegate to a
    shared default instance, which is enough for most scripts. Construct a
    ``Client`` directly when you need a custom timeout or base URL.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = f"hackmyip-python/{__version__}",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent

    # -- internals --------------------------------------------------------

    def _request(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        body: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            # Drop None values so callers can pass optional args unconditionally.
            clean = {k: v for k, v in params.items() if v is not None}
            if clean:
                url = f"{url}?{urllib.parse.urlencode(clean)}"

        data = None
        headers = {"Accept": "application/json", "User-Agent": self.user_agent}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                status = resp.status
        except urllib.error.HTTPError as exc:
            # The API sends a JSON error body on 4xx/5xx; surface its message.
            raw = exc.read().decode("utf-8", "replace")
            try:
                payload = json.loads(raw)
                message = payload.get("error") or payload.get("message") or raw[:200]
            except ValueError:
                message = raw[:200] or exc.reason
            raise HackMyIPError(f"HTTP {exc.code}: {message}", status=exc.code) from exc
        except urllib.error.URLError as exc:
            raise HackMyIPError(f"request failed: {exc.reason}") from exc

        try:
            payload = json.loads(raw)
        except ValueError as exc:
            raise HackMyIPError("response was not valid JSON", status=status) from exc

        if not isinstance(payload, dict):
            raise HackMyIPError("unexpected response shape", status=status)
        if payload.get("success") is False:
            raise HackMyIPError(payload.get("error") or "API reported failure", status=status)
        # Endpoints wrap results in `data`; fall back to the whole payload if a
        # future endpoint returns a bare object.
        return payload.get("data", payload)

    # -- endpoints --------------------------------------------------------

    def my_ip(self) -> Dict[str, Any]:
        """Your own IP with location, network (ASN/ISP) and privacy scoring."""
        return self._request("/api/ip")

    def lookup(self, ip: str) -> Dict[str, Any]:
        """Geolocation, ASN and ISP for any IPv4 or IPv6 address."""
        return self._request("/api/lookup", {"ip": ip})

    def score(self, ip: Optional[str] = None) -> Dict[str, Any]:
        """Privacy grade and VPN / proxy / datacenter classification.

        Omit ``ip`` to score the caller's own address.
        """
        return self._request("/api/score", {"ip": ip})

    def breach(self, email: str) -> Dict[str, Any]:
        """Check an email address against known breach data."""
        return self._request("/api/breach", {"email": email})

    def dns(self, domain: str, type: Optional[str] = None) -> Dict[str, Any]:
        """DNS records for a domain. ``type`` defaults to the API's own default."""
        return self._request("/api/dns", {"domain": domain, "type": type})

    def whois(self, domain: str) -> Dict[str, Any]:
        """WHOIS registration data for a domain."""
        return self._request("/api/whois", {"domain": domain})

    def rdns(self, ip: str) -> Dict[str, Any]:
        """Reverse DNS (PTR) for an IP address."""
        return self._request("/api/rdns", {"ip": ip})

    def blacklist(self, ip: str) -> Dict[str, Any]:
        """Check an IP against DNSBL blacklists."""
        return self._request("/api/blacklist", {"ip": ip})

    def down(self, url: str) -> Dict[str, Any]:
        """Check whether a site is up, with status code and response time."""
        return self._request("/api/down", {"url": url})

    def bulk(self, ips: Iterable[str]) -> Dict[str, Any]:
        """Look up many IPs in one request.

        The API caps a single request at 50 addresses; split larger lists
        yourself so you stay in control of pacing.
        """
        addresses: List[str] = list(ips)
        if not addresses:
            raise ValueError("bulk() requires at least one IP address")
        return self._request("/api/bulk", body={"ips": addresses})


_default = Client()


def my_ip() -> Dict[str, Any]:
    """Your own IP with location, network and privacy scoring."""
    return _default.my_ip()


def lookup(ip: str) -> Dict[str, Any]:
    """Geolocation, ASN and ISP for any IP address."""
    return _default.lookup(ip)


def score(ip: Optional[str] = None) -> Dict[str, Any]:
    """Privacy grade and VPN / proxy / datacenter classification."""
    return _default.score(ip)


def breach(email: str) -> Dict[str, Any]:
    """Check an email address against known breach data."""
    return _default.breach(email)


def dns(domain: str, type: Optional[str] = None) -> Dict[str, Any]:
    """DNS records for a domain."""
    return _default.dns(domain, type)


def whois(domain: str) -> Dict[str, Any]:
    """WHOIS registration data for a domain."""
    return _default.whois(domain)


def rdns(ip: str) -> Dict[str, Any]:
    """Reverse DNS (PTR) for an IP address."""
    return _default.rdns(ip)


def blacklist(ip: str) -> Dict[str, Any]:
    """Check an IP against DNSBL blacklists."""
    return _default.blacklist(ip)


def down(url: str) -> Dict[str, Any]:
    """Check whether a site is up."""
    return _default.down(url)


def bulk(ips: Iterable[str]) -> Dict[str, Any]:
    """Look up many IPs in one request (max 50)."""
    return _default.bulk(ips)
