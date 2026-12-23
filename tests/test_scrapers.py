from datetime import date, datetime
from unittest.mock import MagicMock, patch

from festa.scrapers import antara_kaltim, berau_terkini, detik, kaltim_post, prokal
from festa.scrapers.base import normalize_to_wita


def test_normalize_to_wita_wib_and_relative():
    dt_wib = normalize_to_wita("Selasa, 24 Nov 2026 | 19:52 WIB")
    assert dt_wib == datetime(2026, 11, 24, 20, 52)

    ref = datetime(2026, 12, 19, 10, 0)
    dt_rel = normalize_to_wita("2 jam lalu", now=ref)
    assert dt_rel == datetime(2026, 12, 19, 8, 0)

    assert normalize_to_wita("bukan tanggal") is None


def test_berau_terkini_parser():
    html = b"""
    <article class="bt-news-card-row">
      <h2 class="bt-news-card-title"><a href="https://berauterkini.co.id/a1">Ekonomi Berau Tumbuh</a></h2>
      <time class="bt-news-card-time" datetime="2026-12-18T10:00:00+08:00"></time>
      <a class="bt-cat-pill">Ekonomi</a>
      <p class="bt-news-card-excerpt">Pertumbuhan ekonomi Berau meningkat.</p>
    </article>
    <article class="bt-news-card-row">
      <h2 class="bt-news-card-title"><a href="https://berauterkini.co.id/bad">Bad Date</a></h2>
      <time class="bt-news-card-time" datetime="invalid-date"></time>
    </article>
    """
    resp = MagicMock(content=html)
    with patch("festa.scrapers.berau_terkini.fetch_page_status", return_value=(resp, "")):
        out = berau_terkini.scrape(date(2026, 12, 1), date(2026, 12, 19), max_pages=1)
    assert len(out) == 1
    assert out[0]["title"] == "Ekonomi Berau Tumbuh"


def test_detik_handles_missing_elements():
    html = b"""
    <article class="list-content__item">
      <a href="https://detik.com/1"><h3 class="media__title">Wisata Derawan Ramai</h3></a>
      <div class="media__date">18 Des 2026 10:00 WIB</div>
    </article>
    """
    resp = MagicMock(content=html)
    with patch("festa.scrapers.detik.fetch_page_status", return_value=(resp, "")):
        out = detik.scrape(date(2026, 12, 1), date(2026, 12, 19), max_pages=1)
    assert len(out) == 1
    assert out[0]["portal_category"] == ""


def test_prokal_inertia_parser():
    payload = (
        '<script data-page="app" type="application/json">'
        '{"props":{"news":{"data":[{"article_id":10,"slug":"sawit","title":"Panen Sawit Berau",'
        '"description":"Produksi sawit naik","timestamp":"2026-12-18T09:00:00+08:00",'
        '"category":{"name":"Ekonomi","slug":"ekonomi"}}],"paginatorInfo":{"hasMorePages":false}}}}'
        '</script>'
    ).encode("utf-8")
    resp = MagicMock(content=payload)
    with patch("festa.scrapers.prokal.fetch_page_status", return_value=(resp, "")):
        out = prokal.scrape(date(2026, 12, 1), date(2026, 12, 19), max_pages=1)
    assert len(out) == 1
    assert out[0]["url"] == "https://www.prokal.co/ekonomi/10/sawit"


def test_kaltim_post_and_antara_parsers():
    kp_html = b"""
    <div>
      <a href="/berau/261218001/blt-berau-cair">BLT Warga Berau Segera Cair Bulan Ini</a>
      <span>Kamis, 18 Des 2026 | 10:00 WIB</span>
    </div>
    """
    with patch("festa.scrapers.kaltim_post.fetch_page_status", return_value=(MagicMock(content=kp_html), "")):
        out_kp = kaltim_post.scrape(date(2026, 12, 1), date(2026, 12, 19), max_pages=1)
    assert len(out_kp) == 1
    assert out_kp[0]["source"] == "Kaltim Post"

    ant_html = b"""
    <div class="card__post__content">
      <h2 class="h5"><a href="https://kaltim.antaranews.com/berita/1/berau">Ekonomi Berau Menguat</a></h2>
      <span class="text-dark">2 jam lalu</span>
      <p>Sektor pariwisata dan perikanan tumbuh.</p>
    </div>
    """
    with patch("festa.scrapers.antara_kaltim.fetch_page_status", return_value=(MagicMock(content=ant_html), "")):
        out_ant = antara_kaltim.scrape(date(2026, 12, 1), date(2026, 12, 30), max_pages=1)
    assert len(out_ant) == 1
    assert out_ant[0]["source"] == "Antara Kaltim"


def test_berau_terkini_rss_fallback():
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Ledeng PDAM Berau Macet</title>
        <link>https://berauterkini.co.id/pdam/</link>
        <pubDate>Tue, 22 Dec 2026 13:42:41 +0000</pubDate>
        <category>BERAU</category>
        <description><![CDATA[<p>Penyaluran air bersih terhenti sementara.</p>]]></description>
      </item>
    </channel></rss>"""

    def fake_fetch(url, **kwargs):
        if "/indeks/" in url:
            return None, "HTTP 403 (blocked/rate-limited)"
        if "paged=1" in url:
            return MagicMock(content=rss_xml), ""
        return MagicMock(content=b"<rss><channel></channel></rss>"), ""

    with patch("festa.scrapers.berau_terkini.fetch_page_status", side_effect=fake_fetch):
        out = berau_terkini.scrape(date(2026, 12, 1), date(2026, 12, 23), max_pages=2)
    assert len(out) == 1
    assert out[0]["title"] == "Ledeng PDAM Berau Macet"
    assert out[0]["portal_category"] == "BERAU"


def test_antara_rss_fallback():
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Pemkab Berau Perluas Layanan Digital</title>
        <link>https://kaltim.antaranews.com/berita/999/berau-digital</link>
        <pubDate>Wed, 23 Dec 2026 06:43:14 +0700</pubDate>
        <description>Layanan publik di Berau semakin digital.</description>
      </item>
      <item>
        <title>Berita Olahraga Umum</title>
        <link>https://kaltim.antaranews.com/berita/1000/bola</link>
        <pubDate>Wed, 23 Dec 2026 06:43:14 +0700</pubDate>
        <description>Pertandingan sepak bola nasional.</description>
      </item>
    </channel></rss>"""

    def fake_fetch(url, **kwargs):
        if "/search?" in url:
            return None, "timeout"
        return MagicMock(content=rss_xml), ""

    with patch("festa.scrapers.antara_kaltim.fetch_page_status", side_effect=fake_fetch):
        out = antara_kaltim.scrape(date(2026, 12, 1), date(2026, 12, 23), max_pages=1)
    assert len(out) == 1
    assert "Berau" in out[0]["title"]


def test_benuanta_stops_early_on_old_page():
    old_html = b"""
    <article>
      <h2><a href="https://benuanta.co.id/old">Old Article</a></h2>
      <time datetime="2026-11-20T10:00:00+08:00">20 November 2026</time>
      <span class="gmr-meta-topic">Berau</span>
    </article>
    <a class="next page-numbers" href="?page=2">Next</a>
    """
    from festa.scrapers import benuanta
    calls = []

    def fake_fetch(url, **kwargs):
        calls.append(url)
        return MagicMock(content=old_html), ""

    with patch("festa.scrapers.benuanta.fetch_page_status", side_effect=fake_fetch):
        out = benuanta.scrape(date(2026, 12, 1), date(2026, 12, 23), max_pages=5)
    assert out == []
    assert len(calls) == 1
