from festa.kbli import (category_names, golongan_pokok_divisions,
                        load_categories, load_golongan_pokok,
                        load_thematic_categories)


def test_kbli_22_categories():
    cats = load_categories(include_thematic=False)
    assert len(cats) == 22


def test_thematic_categories_added():
    thematic = load_thematic_categories()
    codes = {c["code"] for c in thematic}
    assert {"KEMISKINAN", "TENAGA_KERJA"}.issubset(codes)
    all_cats = load_categories(include_thematic=True)
    assert len(all_cats) == 24
    names = category_names(include_thematic=True)
    assert "KEMISKINAN" in names
    assert "TENAGA_KERJA" in names


def test_golongan_pokok_complete_87():
    gp = load_golongan_pokok()
    assert gp["needs_verification"] is False
    divisions = golongan_pokok_divisions()
    assert len(divisions) == 87
    assert all(len(d["code"]) == 2 and d["name"] for d in divisions)
