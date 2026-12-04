"""Landing on a different site than the one requested."""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from ..verdict import Finding
from . import Response

# Second-level labels that sit under a country code (example.co.uk, example.com.au).
_SLD = {"co", "com", "net", "org", "ac", "gov", "edu", "ne", "or", "go", "gr", "lg"}


def site(url: Optional[str]) -> Optional[str]:
    """Rough registrable domain: shop.example.co.uk -> example.co.uk."""
    host = (urlparse(url).hostname or "").lower() if url else ""
    if not host:
        return None
    parts = host.split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in _SLD:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def detect(r: Response) -> Optional[Finding]:
    asked, landed = site(r.url), site(r.final_url)
    if not asked or not landed or asked == landed:
        return None
    # Brands move domains (twitter.com -> x.com) and that is fine, so this only
    # warns. Combined with another finding it explains why a page looks wrong.
    return Finding("redirected", f"asked for {asked} but landed on {landed}", 0.6, "redirect/off-site")
