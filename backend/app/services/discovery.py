"""Free public business discovery using OpenStreetMap Nominatim + Overpass."""

from typing import Any
import httpx

from app.services.dedup import extract_domain, normalize_company_name, normalize_website


NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "SaaSquatchSmartVerify/1.0 (+https://saasquatchleads.com)"


async def _query_overpass_bbox(
    client: httpx.AsyncClient,
    bbox: list[str],
    industry: str,
    limit: int,
) -> list[dict[str, Any]]:
    """Query Overpass for businesses with websites inside a city bounding box."""
    south, north, west, east = bbox[0], bbox[1], bbox[2], bbox[3]
    keyword = industry.strip().replace('"', "")
    ql = f"""
    [out:json][timeout:12];
    (
      nwr["name"]["website"]({south},{west},{north},{east})["name"~"{keyword}",i];
      nwr["name"]["website"]({south},{west},{north},{east})["amenity"~"{keyword}",i];
      nwr["name"]["website"]({south},{west},{north},{east})["office"~"{keyword}",i];
      nwr["name"]["website"]({south},{west},{north},{east})["shop"~"{keyword}",i];
      nwr["name"]["contact:website"]({south},{west},{north},{east})["amenity"~"{keyword}",i];
    );
    out center {limit};
    """
    resp = await client.post(OVERPASS_URL, data={"data": ql}, timeout=12.0)
    resp.raise_for_status()
    data = resp.json()
    results: list[dict[str, Any]] = []
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        raw_site = tags.get("website") or tags.get("contact:website") or tags.get("url")
        if not name:
            continue
        results.append(
            {
                "company_name": name,
                "website": normalize_website(raw_site),
                "domain": extract_domain(raw_site),
                "phone": tags.get("phone") or tags.get("contact:phone"),
                "city": tags.get("addr:city"),
                "state": tags.get("addr:state"),
            }
        )
    return results


async def discover_businesses(industry: str, location: str, limit: int = 10) -> list[dict[str, Any]]:
    """Discover real businesses by industry & location via OpenStreetMap (zero paid API keys)."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    collected: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    async with httpx.AsyncClient(headers=headers, timeout=10.0) as client:
        # 1. Try resolving the location bounding box for Overpass website-tagged businesses
        try:
            loc_resp = await client.get(
                NOMINATIM_URL,
                params={"q": location, "format": "json", "limit": 1, "addressdetails": 1},
            )
            if loc_resp.status_code == 200 and loc_resp.json():
                place = loc_resp.json()[0]
                bbox = place.get("boundingbox")
                if bbox and len(bbox) == 4:
                    overpass_hits = await _query_overpass_bbox(client, bbox, industry, limit)
                    for item in overpass_hits:
                        key = item.get("domain") or normalize_company_name(item["company_name"])
                        if key and key not in seen_keys:
                            seen_keys.add(key)
                            if not item.get("city"):
                                item["city"] = location.split(",")[0].strip()
                            collected.append(item)
        except Exception:
            pass

        # 2. Supplement with direct Nominatim search if more results are needed
        if len(collected) < limit:
            try:
                nom_resp = await client.get(
                    NOMINATIM_URL,
                    params={
                        "q": f"{industry} {location}",
                        "format": "json",
                        "addressdetails": 1,
                        "extratags": 1,
                        "limit": min(20, limit * 2),
                    },
                )
                if nom_resp.status_code == 200:
                    for item in nom_resp.json():
                        extratags = item.get("extratags") or {}
                        addr = item.get("address") or {}
                        name = (
                            item.get("name")
                            or addr.get("amenity")
                            or addr.get("office")
                            or addr.get("shop")
                            or (item.get("display_name") or "").split(",")[0]
                        )
                        if not name:
                            continue
                        raw_site = extratags.get("website") or extratags.get("contact:website") or extratags.get("url")
                        domain = extract_domain(raw_site)
                        key = domain or normalize_company_name(name)
                        if not key or key in seen_keys:
                            continue
                        seen_keys.add(key)
                        collected.append(
                            {
                                "company_name": name.strip(),
                                "website": normalize_website(raw_site),
                                "domain": domain,
                                "phone": extratags.get("phone") or extratags.get("contact:phone"),
                                "city": addr.get("city") or addr.get("town") or location.split(",")[0].strip(),
                                "state": addr.get("state"),
                            }
                        )
                        if len(collected) >= limit:
                            break
            except Exception:
                pass

    return collected[:limit]
