from festa.clustering import cluster_articles
from festa.intelligence import enrich_intelligence, extract_geo, generate_weekly_briefing
from festa.storage import load_articles_df, save_analyst_review, save_articles
from festa.validation import compute_classification_metrics


def test_clustering_groups_duplicate_events():
    arts = [
        {"title": "Harga Beras di Tanjung Redeb Naik Jelang Akhir Tahun", "date": "2026-12-18"},
        {"title": "Jelang Akhir Tahun Harga Beras Tanjung Redeb Naik", "date": "2026-12-18"},
        {"title": "Kunjungan Wisatawan ke Pulau Derawan Melonjak", "date": "2026-12-18"},
    ]
    cluster_articles(arts)
    assert arts[0]["cluster_id"] == arts[1]["cluster_id"]
    assert arts[0]["cluster_size"] == 2
    assert arts[2]["cluster_id"] != arts[0]["cluster_id"]


def test_storage_validation_and_intelligence(tmp_path):
    db = str(tmp_path / "test.db")
    arts = [
        {
            "url": "https://example.com/1",
            "title": "Kunjungan wisatawan ke Pulau Derawan meningkat pesat",
            "date": "2026-12-18",
            "source": "Berau Terkini",
            "body": "Wisatawan lokal dan mancanegara ramai ke Derawan.",
            "kbli_code": "I",
            "kbli_name": "Penyediaan Akomodasi dan Makan Minum",
            "kbli_confidence": 0.85,
            "sentiment": "Positif",
            "sentiment_score": 0.7,
        },
        {
            "url": "https://example.com/2",
            "title": "BLT untuk warga miskin di Tanjung Redeb cair",
            "date": "2026-12-18",
            "source": "Kaltim Post",
            "body": "",
            "kbli_code": "A",
            "kbli_name": "Pertanian",
            "kbli_confidence": 0.4,
            "sentiment": "Positif",
            "sentiment_score": 0.5,
        },
    ]
    cluster_articles(arts)
    enrich_intelligence(arts)
    assert arts[0]["geo_location"] in ("Pulau Derawan", "Derawan")
    assert save_articles(arts, db_path=db) == 2

    save_analyst_review("https://example.com/1", "approved", db_path=db)
    save_analyst_review("https://example.com/2", "corrected", analyst_code="KEMISKINAN", db_path=db)

    df = load_articles_df(db_path=db)
    summary, per_class, cm = compute_classification_metrics(df)
    assert summary["n_reviewed"] == 2
    assert summary["accuracy"] == 0.5
    assert not per_class.empty
    assert not cm.empty

    briefing = generate_weekly_briefing(df)
    assert "Briefing Mingguan Fenomena Ekonomi Kabupaten Berau" in briefing
